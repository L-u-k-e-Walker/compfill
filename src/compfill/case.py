"""YAML case files -> runnable cases, with the source of every input recorded.

Every dimensional input carries its unit, e.g. ``3500 psig``, ``20 C``, ``50 L``,
``300 SLPM``, ``6 g/s``, ``24 h``. A bare number is accepted only where the unit is
fixed by the key (efficiencies, ratios, fractions, heat transfer coefficients in
W/(m2 K)). Anything missing takes the default listed in DEFAULTS, and the run's
input table says so, with that default's source ("assumed", or the citation).

Sections (all optional except gas, mode, the mode's section, tank and fill):

    name, gas, backend, reference, units, mode (A | B | T | train)
    compressor:  mode A and train
    reservoir:   mode B
    supply:      mode T
    tank, heat_transfer, ambient_temperature, fill, sweep

See examples/*/case.yaml.
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path

import yaml

from . import heat, units
from .fill import CompressorSupply, FillCase, ReservoirSupply, TemperatureSupply
from .props import make_fluid
from .tank import WALL_MATERIALS, Tank, WallLayer
from .train import DEFAULT_SOURCES, TrainSpec

# --------------------------------------------------------------- quantities
_VOLUME = {"m3": 1.0, "L": 1e-3, "l": 1e-3, "ft3": units.FT3, "gal": 3.785411784e-3}
_MASS = {"kg": 1.0, "g": 1e-3, "lb": 0.45359237}
_MASS_FLOW = {"kg/s": 1.0, "g/s": 1e-3, "kg/h": 1 / 3600, "kg/min": 1 / 60, "lb/min": 0.45359237 / 60,
              "lb/h": 0.45359237 / 3600}
_STD_FLOW = {"SLPM", "SCFM", "Nm3/h", "Sm3/h", "L/min", "ft3/min", "m3/h", "m3/s"}
_TIME = {"s": 1.0, "min": 60.0, "h": 3600.0}
_LENGTH = {"m": 1.0, "cm": 1e-2, "mm": 1e-3, "in": 0.0254}
_AREA = {"m2": 1.0, "cm2": 1e-4, "mm2": 1e-6, "in2": 0.0254 ** 2}

_QTY = re.compile(r"^\s*([-+]?\d*\.?\d+(?:[eE][-+]?\d+)?)\s*(\S.*?)\s*$")


class CaseError(ValueError):
    """A case file is incomplete or inconsistent."""


def parse(value, kind, key=""):
    """'3500 psig' -> SI float (kind: pressure, temperature, volume, mass, time, length, area).
    Flow returns ('mass', kg/s) or ('std', value, unit)."""
    if kind == "number":
        return float(value)
    if isinstance(value, (int, float)):
        raise CaseError(f"{key}: give a unit, e.g. '{value} " + {
            "pressure": "bar'", "temperature": "C'", "volume": "L'", "mass": "kg'", "flow": "SLPM' or 'g/s'",
            "time": "s'", "length": "mm'", "area": "m2'"}.get(kind, "...'"))
    m = _QTY.match(str(value))
    if not m:
        raise CaseError(f"{key}: cannot read {value!r} as a number with a unit")
    x, u = float(m.group(1)), m.group(2).replace("°", "")
    try:
        if kind == "pressure":
            return units.pressure_to_SI(x, u)
        if kind == "temperature":
            return units.temperature_to_SI(x, u)
        table = {"volume": _VOLUME, "mass": _MASS, "time": _TIME, "length": _LENGTH, "area": _AREA}.get(kind)
        if table is not None:
            return x * table[u]
        if kind == "flow":
            if u in _MASS_FLOW:
                return ("mass", x * _MASS_FLOW[u])
            if u in _STD_FLOW:
                return ("std", x, u)
            raise KeyError(u)
    except (KeyError, ValueError):
        raise CaseError(f"{key}: unknown unit {u!r} for a {kind}") from None
    raise CaseError(f"{key}: unknown kind {kind}")


# ----------------------------------------------------------------- defaults
GATE0 = "assumed, approved at Gate 0"
DEFAULTS = {
    "backend": ("HEOS", "default (THEORY 2.1)"),
    "reference": (units.DEFAULT_REFERENCE, "Gate 0 decision 2"),
    "units.pressure": ("bar", "default"),
    "units.temperature": ("C", "default"),
    "ambient_temperature": ("20 C", GATE0),
    "compressor.suction_pressure": ("1 atm", "assumed"),
    "compressor.suction_temperature": ("20 C", "assumed"),
    "compressor.stages": ("auto", "default (THEORY 4.4)"),
    "compressor.efficiency": (0.75, DEFAULT_SOURCES["eta"]),
    "compressor.efficiency_type": ("isentropic", "default"),
    "compressor.eta_mech": (0.95, DEFAULT_SOURCES["eta_mech"]),
    "compressor.eta_motor": (0.92, DEFAULT_SOURCES["eta_motor"]),
    "compressor.intercooler_outlet": ("30 C", DEFAULT_SOURCES["T_ic"]),
    "compressor.aftercooler_outlet": ("30 C", DEFAULT_SOURCES["T_ac"]),
    "compressor.cooler_pressure_drop": (0.01, DEFAULT_SOURCES["f_drop"]),
    "compressor.discharge_limit": ("150 C", DEFAULT_SOURCES["T_lim"]),
    "compressor.max_ratio": (4.0, DEFAULT_SOURCES["r_max"]),
    "reservoir.Cd": (0.8, GATE0),
    "tank.L_over_D": (3.0, GATE0),
    "tank.initial_pressure": ("1 atm", "assumed"),
    "heat_transfer.model": ("constant", "default (THEORY 7.4)"),
    "heat_transfer.h_in_fill": (heat.H_IN_FILL, heat.H_SOURCE),
    "heat_transfer.h_in_settle": (heat.H_IN_SETTLE, heat.H_SOURCE),
    "heat_transfer.h_out": (heat.H_OUT, heat.H_SOURCE),
    "fill.target_is": ("end_of_fill", "default"),
    "fill.adiabatic": (False, "default"),
    "fill.settle": (True, "default"),
    "fill.settle_max": ("24 h", "default"),
    "fill.rtol": (1e-7, "default"),
    "fill.n_out": (300, "default"),
}


@dataclass
class Inputs:
    """Reads values from the case dict, falling back to DEFAULTS, and logs every one."""
    cfg: dict
    rows: list = field(default_factory=list)

    def get(self, path, kind=None, required=False):
        node, found = self.cfg, True
        for part in path.split("."):
            if isinstance(node, dict) and part in node and node[part] is not None:
                node = node[part]
            else:
                found = False
                break
        if found:
            raw, source = node, "user"
        elif path in DEFAULTS:
            raw, source = DEFAULTS[path]
        elif required:
            raise CaseError(f"missing required input '{path}'")
        else:
            return None
        val = parse(raw, kind, path) if kind else raw
        self.rows.append(dict(input=path, value=_show(raw), source=source))
        return val

    def note(self, path, value, source):
        self.rows.append(dict(input=path, value=value, source=source))


def _show(raw):
    if isinstance(raw, dict):
        return ", ".join(f"{k} {v}" for k, v in raw.items())
    return str(raw)


# ----------------------------------------------------------------- building
@dataclass
class Case:
    name: str
    mode: str
    fluid: object
    fill_case: FillCase | None
    train_args: dict | None       # mode "train": spec, P_in, T_in, P_out, m_dot, N
    target_is: str                # end_of_fill | settled
    reference: units.Reference
    p_unit: str
    T_unit: str
    sweep: dict | None
    inputs: list                  # provenance rows
    cfg: dict


def load(path) -> dict:
    with open(path) as fh:
        cfg = yaml.safe_load(fh)
    if not isinstance(cfg, dict):
        raise CaseError(f"{path}: a case file must be a YAML mapping")
    return cfg


def build(cfg: dict) -> Case:
    inp = Inputs(cfg)
    name = cfg.get("name", "unnamed case")
    gas = inp.get("gas", required=True)
    backend = inp.get("backend")
    fluid = make_fluid(gas, backend)
    ref_raw = inp.get("reference")
    ref = units.reference(ref_raw if isinstance(ref_raw, str) else
                          (parse(ref_raw["T"], "temperature", "reference.T"),
                           parse(ref_raw["P"], "pressure", "reference.P")))
    p_unit, T_unit = inp.get("units.pressure"), inp.get("units.temperature")
    mode = str(inp.get("mode", required=True))
    if mode not in ("A", "B", "T", "train"):
        raise CaseError("mode must be A (compressor), B (reservoir), T (supply temperature) or train")
    T_amb = inp.get("ambient_temperature", "temperature")

    def flow_to_mass(flow):
        if flow[0] == "mass":
            return flow[1]
        m = units.std_to_mass_flow(flow[1], flow[2], fluid, ref)
        inp.note("(implied mass flow)", f"{m * 1e3:.5g} g/s", f"{flow[1]:g} {flow[2]} at {ref.describe()}")
        return m

    supply, train_args, spec, N = None, None, None, None
    if mode in ("A", "train"):
        c = "compressor."
        etype = inp.get(c + "efficiency_type")
        spec = TrainSpec(
            eta=inp.get(c + "efficiency"), eta_mode=etype, eta_mech=float(inp.get(c + "eta_mech")),
            eta_motor=float(inp.get(c + "eta_motor")), T_ic=inp.get(c + "intercooler_outlet", "temperature"),
            T_ac=inp.get(c + "aftercooler_outlet", "temperature"),
            f_drop=float(inp.get(c + "cooler_pressure_drop")), ratios=inp.get(c + "ratios"),
            T_lim=inp.get(c + "discharge_limit", "temperature"), r_max=float(inp.get(c + "max_ratio")))
        N = inp.get(c + "stages")
        P_in = inp.get(c + "suction_pressure", "pressure")
        T_in = inp.get(c + "suction_temperature", "temperature")
        m_dot = flow_to_mass(inp.get(c + "flow", "flow", required=True))
        if mode == "A":
            supply = CompressorSupply(P_in=P_in, T_in=T_in, m_dot=m_dot, spec=spec, N=N)
        else:
            train_args = dict(spec=spec, P_in=P_in, T_in=T_in, m_dot=m_dot, N=N)
    elif mode == "B":
        r = "reservoir."
        P_r = inp.get(r + "pressure", "pressure", required=True)
        T_r = inp.get(r + "temperature", "temperature", required=True)
        if cfg.get("reservoir", {}).get("flow") is not None:
            supply = ReservoirSupply(P_r=P_r, T_r=T_r, m_dot=flow_to_mass(inp.get(r + "flow", "flow")))
        else:
            d = inp.get(r + "orifice_diameter", "length", required=True)
            supply = ReservoirSupply(P_r=P_r, T_r=T_r, Cd=float(inp.get(r + "Cd")), area=3.141592653589793 * d ** 2 / 4)
    elif mode == "T":
        supply = TemperatureSupply(T_supply=inp.get("supply.temperature", "temperature", required=True),
                                   m_dot=flow_to_mass(inp.get("supply.flow", "flow", required=True)))

    target = inp.get("fill.target_pressure", "pressure", required=True)
    sweep = cfg.get("sweep")
    if mode == "train":
        train_args["P_out"] = target
        return Case(name, mode, fluid, None, train_args, "end_of_fill", ref, p_unit, T_unit, sweep,
                    inp.rows, cfg)

    # tank and wall
    t = "tank."
    layers = []
    for k, w in enumerate(cfg.get("tank", {}).get("wall", []) or []):
        mat = w.get("material")
        layer = WallLayer(mass=parse(w["mass"], "mass", f"tank.wall[{k}].mass"), material=mat,
                          cp=w.get("cp"), thickness=parse(w["thickness"], "length") if w.get("thickness") else None,
                          conductivity=w.get("conductivity"), mass_source=w.get("mass_source", "user"))
        inp.note(f"tank.wall[{k}]", f"{w['mass']} of {mat or 'user material'}, cp {layer.cp:g} J/(kg K)",
                 f"mass: {layer.mass_source}; cp: {layer.cp_source}")
        layers.append(layer)
    if not layers:
        inp.note("tank.wall", "none (zero heat capacity)", "user")
    h = "heat_transfer."
    tank = Tank(V=inp.get(t + "volume", "volume", required=True), layers=layers,
                A_in=inp.get(t + "inner_area", "area"), A_out=inp.get(t + "outer_area", "area"),
                L_over_D=float(inp.get(t + "L_over_D")), h_in_fill=float(inp.get(h + "h_in_fill")),
                h_in_settle=float(inp.get(h + "h_in_settle")), h_out=float(inp.get(h + "h_out")),
                heat_model=inp.get(h + "model"), inlet_diameter=inp.get(h + "inlet_diameter", "length"),
                height=inp.get(h + "height", "length"))
    inp.note("tank.inner_area (used)", f"{tank.A_in:.4g} m2", tank.area_source)
    P0 = inp.get(t + "initial_pressure", "pressure")
    T0_raw = cfg.get("tank", {}).get("initial_temperature")
    T0 = parse(T0_raw, "temperature", "tank.initial_temperature") if T0_raw else T_amb
    inp.note("tank.initial_temperature", _show(T0_raw) if T0_raw else "= ambient", "user" if T0_raw else "default")
    Tw0_raw = cfg.get("tank", {}).get("wall_initial_temperature")
    Tw0 = parse(Tw0_raw, "temperature", "tank.wall_initial_temperature") if Tw0_raw else None
    f = "fill."
    target_is = inp.get(f + "target_is")
    if target_is not in ("end_of_fill", "settled"):
        raise CaseError("fill.target_is must be 'end_of_fill' or 'settled' (overfill)")
    fc = FillCase(fluid=fluid, tank=tank, supply=supply, P_target=target, P0=P0, T0=T0, Tw0=Tw0, T_amb=T_amb,
                  adiabatic=bool(inp.get(f + "adiabatic")), settle=bool(inp.get(f + "settle")),
                  t_settle_max=inp.get(f + "settle_max", "time"), rtol=float(inp.get(f + "rtol")),
                  n_out=int(inp.get(f + "n_out")))
    return Case(name, mode, fluid, fc, None, target_is, ref, p_unit, T_unit, sweep, inp.rows, cfg)


def load_case(path) -> Case:
    return build(load(path))


def available_wall_materials():
    return {k: f"{v[0]:g} J/(kg K) — {v[1]}" for k, v in WALL_MATERIALS.items()}


def example_paths(root=None):
    root = Path(root) if root else Path(__file__).resolve().parents[2] / "examples"
    return sorted(root.glob("*/case.yaml"))
