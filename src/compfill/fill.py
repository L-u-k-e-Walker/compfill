"""Transient tank fill, settle phase and overfill solver (THEORY.md sections 5 and 6).

State of the tank: gas mass m, gas internal energy U, wall temperature T_w.

    dm/dt      = m_dot_in
    dU/dt      = m_dot_in h_in + Q_gw              Q_gw = h_in A_in (T_w - T_g)   (wall -> gas)
    m_w c_w dT_w/dt = -Q_gw + Q_aw                 Q_aw = h_out A_out (T_amb - T_w) (ambient -> wall)

Gas state: rho = m/V, u = U/m -> T_g = T(rho, u) (props inverse solve), P = P(rho, T_g).

Where the incoming gas comes from (the "supply"):

    CompressorSupply   mode A: compressor train, delivered pressure = tank pressure,
                       gas enters at aftercooler outlet: h_in = h(P_tank, T_ac)
    ReservoirSupply    mode B: large reservoir at fixed (P_r, T_r) through a valve:
                       h_in = h(P_r, T_r); flow fixed or from a real-gas orifice
    TemperatureSupply  gas arriving at a given temperature at tank pressure with a fixed
                       flow and no compressor: h_in = h(P_tank, T_supply). Used to compare
                       with fill measurements that report the inlet temperature (test 6).

Energy totals (shaft, electric, cooler heat, wall heat, ...) are integrated as extra ODE
variables so they are as accurate as the state itself (THEORY 6.1).
"""
from __future__ import annotations

import math
from dataclasses import asdict, dataclass, field

import numpy as np
import pandas as pd
from scipy.integrate import solve_ivp

from . import heat
from .orifice import Orifice
from .props import PropertyError, State
from .tank import Tank
from .train import TrainSpec, auto_stages, run_train, scale_ratios, stage_pressures

# Indices of the ODE vector
M, U, TW, E_SHAFT, E_ELEC, Q_IC, Q_AC, Q_LOSS, Q_GW, Q_AW, M_IN, H_IN, H_SUC, W_ISO, W_S = range(15)
N_Y = 15


# ------------------------------------------------------------------ supplies
@dataclass
class CompressorSupply:
    """Mode A: compressor fill at constant mass flow (THEORY 6.2)."""
    P_in: float              # Pa, suction pressure
    T_in: float              # K, suction temperature
    m_dot: float             # kg/s
    spec: TrainSpec = field(default_factory=TrainSpec)
    N: int | str = "auto"    # number of stages, or "auto" (picked at the end-of-fill pressure)

    mode = "A"

    def bind(self, fluid, P_design):
        """Fix the hardware for this run: stage count and design ratios."""
        if self.N == "auto":
            N, _, _ = auto_stages(fluid, self.spec, self.P_in, self.T_in, P_design, self.m_dot)
            self.N_source = f"auto at design pressure {P_design / 1e5:.4g} bar"
        else:
            N = int(self.N)
            self.N_source = "user"
        self.spec_run = TrainSpec(**{**asdict(self.spec), "N": N})
        self.N_used = N
        self.P_design = P_design
        self.design_ratios = None
        if self.spec.ratios is not None:
            self.design_ratios, _ = stage_pressures(self.P_in, P_design, N, self.spec.f_drop, self.spec.ratios)
        self.fluid = fluid

    def train(self, P_tank, check_phases=False):
        ratios = None
        if self.design_ratios is not None:
            ratios = scale_ratios(self.design_ratios, self.P_in, self.P_design, P_tank, self.spec.f_drop)
        return run_train(self.fluid, self.spec_run, self.P_in, self.T_in, P_tank, self.m_dot,
                         check_phases=check_phases, ratios=ratios)

    def __call__(self, P_tank, t):
        tr = self.train(P_tank)
        return dict(m_dot=self.m_dot, h_in=tr.delivered.h, W_shaft=tr.W_shaft, W_elec=tr.W_elec,
                    Q_ic=tr.Q_ic, Q_ac=tr.Q_ac, Q_loss=tr.Q_loss, W_iso=tr.W_iso or 0.0,
                    h_suction=tr.h_suction, W_s=sum(self.m_dot * st.w_s for st in tr.stages))


@dataclass
class ReservoirSupply:
    """Mode B: cascade / source fill through a valve (THEORY 6.3)."""
    P_r: float                  # Pa, reservoir pressure (constant)
    T_r: float                  # K, reservoir temperature (constant)
    m_dot: float | None = None  # kg/s, fixed flow; or give Cd and area for an orifice
    Cd: float | None = None
    area: float | None = None   # m2

    mode = "B"

    def bind(self, fluid, P_design):
        self.fluid = fluid
        self.h_r = fluid.state_PT(self.P_r, self.T_r, "reservoir").h
        if self.m_dot is None:
            if self.Cd is None or self.area is None:
                raise ValueError("mode B needs a fixed m_dot, or Cd and area for the orifice")
            self.orifice = Orifice(fluid, self.P_r, self.T_r, self.Cd, self.area)
        else:
            self.orifice = None

    def flow(self, P_tank):
        return self.m_dot if self.orifice is None else self.orifice.mass_flow(P_tank)

    def __call__(self, P_tank, t):
        return dict(m_dot=self.flow(P_tank), h_in=self.h_r, W_shaft=0.0, W_elec=0.0, Q_ic=0.0,
                    Q_ac=0.0, Q_loss=0.0, W_iso=0.0, h_suction=self.h_r, W_s=0.0)


@dataclass
class TemperatureSupply:
    """Gas at a given temperature and the tank pressure, fixed flow, no compressor."""
    T_supply: float   # K
    m_dot: float      # kg/s

    mode = "T"

    def bind(self, fluid, P_design):
        self.fluid = fluid

    def __call__(self, P_tank, t):
        h = self.fluid.state_PT(P_tank, self.T_supply, "supply").h
        return dict(m_dot=self.m_dot, h_in=h, W_shaft=0.0, W_elec=0.0, Q_ic=0.0, Q_ac=0.0,
                    Q_loss=0.0, W_iso=0.0, h_suction=h, W_s=0.0)


_ZERO_INFLOW = dict(m_dot=0.0, h_in=0.0, W_shaft=0.0, W_elec=0.0, Q_ic=0.0, Q_ac=0.0, Q_loss=0.0,
                    W_iso=0.0, h_suction=0.0, W_s=0.0)


# ---------------------------------------------------------------------- case
@dataclass
class FillCase:
    fluid: object                 # props.Fluid or props.IdealGas
    tank: Tank
    supply: object                # CompressorSupply | ReservoirSupply | TemperatureSupply
    P_target: float               # Pa: end-of-fill pressure (run_fill) or settled target (overfill)
    P0: float                     # Pa, initial tank pressure
    T0: float                     # K, initial gas temperature
    Tw0: float | None = None      # K, initial wall temperature (default T0)
    T_amb: float = 293.15         # K, assumed, approved at Gate 0
    adiabatic: bool = False       # no gas-wall heat transfer during the fill
    settle: bool = True
    t_settle_max: float = 24 * 3600.0
    settle_tol: float = 0.1       # K: settle ends when |T_g - T_amb| < settle_tol
    rtol: float = 1e-7
    n_out: int = 300              # saved points per phase


@dataclass
class FillResult:
    case: FillCase
    stop: str                     # "pressure" or "mass"
    t_fill: float                 # s
    series: pd.DataFrame          # time history (fill and settle)
    end_fill: State
    end_settle: State | None
    P_settled_inf: float          # Pa, P(rho_end, T_amb): the fully cooled pressure
    totals_fill: dict             # energy totals (J, kg) at the end of the fill
    totals: dict                  # energy totals at the end of the settle (or fill)
    m0: float
    U0: float
    Tw0: float
    train_end: object | None      # TrainResult at the end of the fill (mode A)
    T_d_max: float | None         # K, hottest discharge over the whole fill (mode A)
    warnings: list
    balance: dict = field(default_factory=dict)

    @property
    def m_end(self):
        return self.end_fill.rho * self.case.tank.V


# ------------------------------------------------------------------- engine
class _Gas:
    """T(rho, u) for the tank gas, remembering the last answer as the next guess."""

    def __init__(self, fluid, V, T0):
        self.fluid, self.V, self.T_last, self.cache = fluid, V, T0, {}

    def __call__(self, m, U) -> State:
        key = (m, U)
        st = self.cache.get(key)
        if st is None:
            st = self.fluid.T_from_rhou(m / self.V, U / m, self.T_last, where="tank gas")
            self.T_last = st.T
            if len(self.cache) > 256:
                self.cache.clear()
            self.cache[key] = st
        return st


def _h_in(case, gas, Tw, m_dot, phase):
    """Inner heat transfer coefficient (THEORY 7.4)."""
    tank = case.tank
    if phase == "fill" and case.adiabatic:
        return 0.0
    if tank.heat_model == "constant":
        return tank.h_in_fill if phase == "fill" else tank.h_in_settle
    if phase == "fill" and m_dot > 0:
        h, _ = heat.woodfield2007(case.fluid, gas, Tw, m_dot, tank.inlet_diameter, tank.height)
    else:
        h, _ = heat.daney1976(case.fluid, gas, Tw, tank.height)
    return h


def _rhs_factory(case, gas_of, inflow, phase):
    tank = case.tank
    C_w = tank.heat_capacity

    def rhs(t, y):
        g = gas_of(y[M], y[U])
        fl = inflow(g.P, t) if inflow is not None else _ZERO_INFLOW
        h_coef = _h_in(case, g, y[TW], fl["m_dot"], phase)
        Q_gw = h_coef * tank.A_in * (y[TW] - g.T)
        Q_aw = tank.h_out * tank.A_out * (case.T_amb - y[TW])
        dy = np.zeros(N_Y)
        dy[M] = fl["m_dot"]
        dy[U] = fl["m_dot"] * fl["h_in"] + Q_gw
        dy[TW] = (-Q_gw + Q_aw) / C_w if C_w > 0 else 0.0
        dy[E_SHAFT], dy[E_ELEC] = fl["W_shaft"], fl["W_elec"]
        dy[Q_IC], dy[Q_AC], dy[Q_LOSS] = fl["Q_ic"], fl["Q_ac"], fl["Q_loss"]
        dy[Q_GW], dy[Q_AW] = Q_gw, Q_aw
        dy[M_IN] = fl["m_dot"]
        dy[H_IN] = fl["m_dot"] * fl["h_in"]
        dy[H_SUC] = fl["m_dot"] * fl["h_suction"]
        dy[W_ISO] = fl["W_iso"]
        dy[W_S] = fl["W_s"]
        return dy

    return rhs


def _totals(y) -> dict:
    keys = ["m", "U", "Tw", "E_shaft", "E_elec", "Q_ic", "Q_ac", "Q_loss", "Q_gw", "Q_aw", "m_in",
            "H_in", "H_suction", "W_iso", "W_s"]
    return {k: float(v) for k, v in zip(keys, y)}


def run_fill(case: FillCase, stop: str = "pressure", target=None) -> FillResult:
    """Fill to the end-of-fill pressure case.P_target (stop="pressure") or to a gas mass
    `target` (stop="mass", used by overfill), then settle at constant mass."""
    fluid, tank, sup = case.fluid, case.tank, case.supply
    warnings = list(tank.biot_warnings())
    if stop == "pressure":
        target = case.P_target if target is None else target
        if target <= case.P0:
            raise ValueError("target pressure must be above the initial tank pressure")
    if isinstance(sup, ReservoirSupply) and stop == "pressure" and target >= sup.P_r:
        raise ValueError(f"mode B: target {target / 1e5:.4g} bar must be below the reservoir pressure "
                         f"{sup.P_r / 1e5:.4g} bar, or the fill can never finish")

    # Initial state
    st0 = fluid.state_PT(case.P0, case.T0, "initial tank state")
    st0, w = fluid.check_phase(st0, "initial tank state")
    warnings += w
    m0, U0 = st0.rho * tank.V, st0.rho * tank.V * st0.u
    Tw0 = case.Tw0 if case.Tw0 is not None else case.T0

    # Design pressure for the hardware (stage count): the end-of-fill pressure
    if stop == "pressure":
        P_design = target
    else:
        P_design = getattr(case, "_P_design", case.P_target)
    sup.bind(fluid, P_design)

    gas_of = _Gas(fluid, tank.V, case.T0)
    rhs = _rhs_factory(case, gas_of, sup, "fill")

    # Time scale estimate for limits and step size
    m_end_est = target if stop == "mass" else fluid.state_PT(target, case.T_amb, "estimate").rho * tank.V
    m_dot0 = sup(case.P0, 0.0)["m_dot"]
    if m_dot0 <= 0:
        raise ValueError("the supply gives no flow at the initial tank pressure")
    t_est = max((m_end_est - m0) / m_dot0, 1e-6)
    t_max = 200.0 * t_est

    if stop == "pressure":
        def ev_stop(t, y):
            return gas_of(y[M], y[U]).P - target
    else:
        def ev_stop(t, y):
            return y[M] - target
    ev_stop.terminal, ev_stop.direction = True, 1

    def ev_noflow(t, y):  # orifice flow has died away (mode B approaching P_r)
        return sup(gas_of(y[M], y[U]).P, t)["m_dot"] - 1e-6 * m_dot0
    ev_noflow.terminal, ev_noflow.direction = True, -1

    y0 = np.zeros(N_Y)
    y0[M], y0[U], y0[TW] = m0, U0, Tw0
    events = [ev_stop]
    if isinstance(sup, ReservoirSupply) and sup.orifice is not None:
        events.append(ev_noflow)
    sol = solve_ivp(rhs, (0.0, t_max), y0, method="LSODA", rtol=case.rtol, atol=_atol(y0, m_end_est),
                    max_step=t_est / 100.0, events=events, dense_output=True)
    if sol.status != 1 or len(sol.t_events[0]) == 0:
        why = "flow died away before the target" if len(events) > 1 and len(sol.t_events[1]) else sol.message
        raise RuntimeError(f"fill did not reach its target: {why}")
    t_fill = float(sol.t_events[0][0])
    y_end = sol.y_events[0][0]

    # Sample the fill for output, with phase checks and full train results
    series, T_d_max, train_end, w = _sample(case, sol, 0.0, t_fill, "fill", gas_of, sup)
    warnings += w
    if T_d_max is not None and T_d_max > sup.spec_run.T_lim:
        warnings.append(f"hottest stage discharge during the fill, {T_d_max - 273.15:.1f} °C, exceeds the "
                        f"limit {sup.spec_run.T_lim - 273.15:.1f} °C")
    end_fill = gas_of(y_end[M], y_end[U])
    end_fill, w = fluid.check_phase(end_fill, "tank at end of fill")
    warnings += w
    totals_fill = _totals(y_end)

    # Settle at constant mass
    end_settle, totals = None, totals_fill
    rho_end = y_end[M] / tank.V
    P_inf = fluid.state_DT(rho_end, case.T_amb, "settled state").P
    if case.settle:
        rhs_s = _rhs_factory(case, gas_of, None, "settle")

        def ev_settled(t, y):
            return abs(gas_of(y[M], y[U]).T - case.T_amb) - case.settle_tol
        ev_settled.terminal, ev_settled.direction = True, -1

        sol_s = solve_ivp(rhs_s, (t_fill, t_fill + case.t_settle_max), y_end, method="LSODA",
                          rtol=case.rtol, atol=_atol(y0, m_end_est), events=[ev_settled],
                          dense_output=True, max_step=case.t_settle_max / 200.0)
        t_end = float(sol_s.t_events[0][0]) if len(sol_s.t_events[0]) else float(sol_s.t[-1])
        if not len(sol_s.t_events[0]):
            warnings.append(f"settle phase stopped at t_settle_max = {case.t_settle_max / 3600:.3g} h "
                            f"before reaching ±{case.settle_tol} K of ambient")
        y_s = sol_s.sol(t_end)
        s2, _, _, w = _sample(case, sol_s, t_fill, t_end, "settle", gas_of, None)
        warnings += w
        series = pd.concat([series, s2], ignore_index=True)
        end_settle = gas_of(y_s[M], y_s[U])
        end_settle, w = fluid.check_phase(end_settle, "tank at end of settle")
        warnings += w
        totals = _totals(y_s)
    settled_inf = fluid.state_DT(rho_end, case.T_amb, "settled state")
    _, w = fluid.check_phase(settled_inf, "fully settled tank state")
    warnings += w

    res = FillResult(case=case, stop=stop, t_fill=t_fill, series=series, end_fill=end_fill,
                     end_settle=end_settle, P_settled_inf=P_inf, totals_fill=totals_fill,
                     totals=totals, m0=m0, U0=U0, Tw0=Tw0, train_end=train_end, T_d_max=T_d_max,
                     warnings=_dedupe(warnings))
    from .balance import close
    res.balance = close(res)
    return res


def overfill(case: FillCase) -> FillResult:
    """What end-of-fill pressure gives case.P_target after cooling to T_amb? (THEORY 6.5)

    After cooling the tank holds a fixed mass at T_amb, so fill until
    m = rho(P_target, T_amb) V and read the pressure at that moment. In mode A
    with auto stages the hardware is sized at the resulting end-of-fill
    pressure (one re-run if the stage count changes).
    """
    m_target = case.fluid.state_PT(case.P_target, case.T_amb, "overfill target").rho * case.tank.V
    case._P_design = case.P_target
    res = run_fill(case, stop="mass", target=m_target)
    sup = case.supply
    if isinstance(sup, CompressorSupply) and sup.N == "auto":
        N_first = sup.N_used
        case._P_design = res.end_fill.P
        res2 = run_fill(case, stop="mass", target=m_target)
        if sup.N_used != N_first:
            res2.warnings.append(f"overfill: stage count re-sized from {N_first} to {sup.N_used} at the "
                                 f"end-of-fill pressure {res.end_fill.P / 1e5:.4g} bar")
        res = res2
    return res


def _dedupe(warnings):
    """Keep the first of each kind of warning (messages differing only in numbers)."""
    import re
    seen, out = set(), []
    for w in warnings:
        key = re.sub(r"[-+]?\d[\d.,e+-]*", "#", w)
        if key not in seen:
            seen.add(key)
            out.append(w)
    return out


def _atol(y0, m_scale):
    """Absolute tolerances per variable, scaled to typical magnitudes."""
    a = np.full(N_Y, 1e-3)
    a[M] = a[M_IN] = 1e-9 * max(m_scale, 1e-6)
    a[TW] = 1e-6
    return a


def _sample(case, sol, t0, t1, phase, gas_of, sup):
    """Evaluate the solution on a uniform grid; run full phase checks there (THEORY 2.4)."""
    fluid, tank = case.fluid, case.tank
    rows, warnings, T_d_max, train_end = [], [], None, None
    ts = np.linspace(t0, t1, case.n_out)
    for k, t in enumerate(ts):
        y = sol.sol(t)
        g = gas_of(y[M], y[U])
        g, w = fluid.check_phase(g, f"tank gas during the {phase} phase, t = {t:.1f} s ({t / 60:.1f} min)")
        warnings += w
        row = dict(t_s=t, phase=phase, P_bar=g.P / 1e5, T_C=g.T - 273.15, Tw_C=y[TW] - 273.15,
                   m_kg=y[M], rho=g.rho, Z=g.Z)
        if sup is not None:
            fl = sup(g.P, t)
            row.update(m_dot_g_s=fl["m_dot"] * 1e3, h_in=fl["h_in"])
            if isinstance(sup, CompressorSupply):
                tr = sup.train(g.P, check_phases=True)
                warnings += [w for w in tr.warnings if "exceeds the limit" not in w]  # summarised once
                row.update(W_shaft_kW=tr.W_shaft / 1e3, W_elec_kW=tr.W_elec / 1e3, Q_ic_kW=tr.Q_ic / 1e3,
                           Q_ac_kW=tr.Q_ac / 1e3, ratio=tr.stages[0].r, T_d_max_C=tr.T_d_max - 273.15)
                for s in tr.stages:
                    row[f"T_d{s.i}_C"] = s.discharge.T - 273.15
                T_d_max = tr.T_d_max if T_d_max is None else max(T_d_max, tr.T_d_max)
                if k == len(ts) - 1:
                    train_end = tr
        else:
            row.update(m_dot_g_s=0.0)
        h_coef = _h_in(case, g, y[TW], row["m_dot_g_s"] / 1e3, phase)
        row.update(h_in_coef=h_coef, Q_gw_W=h_coef * tank.A_in * (y[TW] - g.T),
                   Q_aw_W=tank.h_out * tank.A_out * (case.T_amb - y[TW]), E_elec_kWh=y[E_ELEC] / 3.6e6)
        rows.append(row)
    return pd.DataFrame(rows), T_d_max, train_end, warnings
