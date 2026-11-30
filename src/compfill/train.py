"""Multistage compressor train, steady state (THEORY.md section 4).

Gas walks through the chain

    suction -> stage 1 -> intercooler 1 -> stage 2 -> ... -> stage N -> aftercooler -> delivered

and at every point the real-gas state comes from the property model
(props.Fluid or props.IdealGas). Equations and their functions:

    stage pressures (4.1)          stage_pressures
    one stage, isentropic eff.     stage
    one stage, polytropic eff.     stage_polytropic
    cooler (4.3)                   cooler
    whole train, power, limits     run_train
    isothermal reference (4.5)     isothermal_work
    efficiencies (4.5)             TrainResult fields, computed in run_train
    auto stage count (4.4)         auto_stages
    optimal ratios                 optimise_ratios
    stage-count sweep              stage_sweep
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field, asdict

import numpy as np
from scipy.integrate import solve_ivp
from scipy.optimize import minimize

from .props import PhaseError, PropertyError, State


@dataclass
class TrainSpec:
    """Compressor train settings. Defaults are labelled in DEFAULT_SOURCES."""
    N: int = 3                      # number of stages
    eta: float | list = 0.75        # stage efficiency (isentropic or polytropic, see eta_mode)
    eta_mode: str = "isentropic"    # "isentropic" or "polytropic"
    eta_mech: float = 0.95          # mechanical efficiency
    eta_motor: float = 0.92         # motor efficiency
    T_ic: float = 303.15            # K, intercooler gas outlet temperature
    T_ac: float = 303.15            # K, aftercooler gas outlet temperature
    f_drop: float = 0.01            # cooler pressure drop, fraction of cooler inlet pressure
    ratios: list | None = None      # manual ratios r_1..r_{N-1}; the last stage closes the chain
    T_lim: float = 423.15           # K, discharge temperature limit (flag only)
    r_max: float = 4.0              # max ratio per stage (auto mode)

    def eta_of(self, i: int) -> float:
        e = self.eta[i] if isinstance(self.eta, (list, tuple)) else self.eta
        if not 0.0 < e <= 1.0:
            raise ValueError(f"stage {i + 1} efficiency must be in (0, 1], got {e}")
        return float(e)


DEFAULT_SOURCES = {
    "eta": "assumed (typical-order value, no source)",
    "eta_mech": "assumed",
    "eta_motor": "assumed",
    "T_ic": "assumed (30 °C)",
    "T_ac": "assumed (30 °C)",
    "f_drop": "assumed, approved at Gate 0 (1 % per cooler)",
    "T_lim": "assumed, approved at Gate 0 (150 °C)",
    "r_max": "assumed, approved at Gate 0 (4.0)",
}


@dataclass
class StageResult:
    i: int                  # stage number, 1-based
    r: float                # pressure ratio P_d / P_s
    suction: State
    discharge: State
    isentropic_out: State   # state at P_d with the suction entropy
    w_s: float              # J/kg, isentropic work  h_2s - h_1
    w: float                # J/kg, actual work      h_2 - h_1
    W: float                # W, shaft power          m_dot (h_2 - h_1)
    eta_s: float            # isentropic efficiency (equivalent value in polytropic mode)
    cooler_out: State       # after the intercooler (aftercooler for the last stage)
    Q_cooler: float         # W, heat removed by that cooler
    over_limit: bool        # discharge temperature above T_lim

    def row(self) -> dict:
        return dict(stage=self.i, ratio=self.r, P_suction_bar=self.suction.P / 1e5,
                    T_suction_C=self.suction.T - 273.15, P_discharge_bar=self.discharge.P / 1e5,
                    T_discharge_C=self.discharge.T - 273.15, T_isentropic_C=self.isentropic_out.T - 273.15,
                    w_s_kJ_kg=self.w_s / 1e3, w_kJ_kg=self.w / 1e3, W_kW=self.W / 1e3,
                    eta_s=self.eta_s, cooler_T_out_C=self.cooler_out.T - 273.15,
                    cooler_P_out_bar=self.cooler_out.P / 1e5, Q_cooler_kW=self.Q_cooler / 1e3,
                    over_limit=self.over_limit)


@dataclass
class TrainResult:
    fluid_label: str
    backend: str
    m_dot: float            # kg/s
    P_in: float
    T_in: float
    P_out: float            # delivered pressure (after the aftercooler)
    N: int
    idle: bool              # overall ratio <= 1: no compression needed
    stages: list
    W_shaft: float          # W
    W_elec: float           # W
    Q_loss: float           # W, mechanical + motor losses (leave as heat to surroundings)
    Q_ic: float             # W, all intercoolers
    Q_ac: float             # W, aftercooler
    W_iso: float | None     # W, isothermal reversible reference (None if undefined)
    eta_s_train: float      # work-weighted stage average (Gate 0 decision 3)
    eta_iso_shaft: float | None
    eta_iso_elec: float | None
    T_d_max: float          # K, highest discharge temperature
    delivered: State        # state after the aftercooler
    h_suction: float        # J/kg at the train inlet
    warnings: list = field(default_factory=list)

    def stage_table(self):
        import pandas as pd
        return pd.DataFrame([s.row() for s in self.stages])

    def summary(self) -> dict:
        return dict(N=self.N, ratio=self.stages[0].r if self.stages else 1.0,
                    W_shaft_kW=self.W_shaft / 1e3, W_elec_kW=self.W_elec / 1e3,
                    Q_ic_kW=self.Q_ic / 1e3, Q_ac_kW=self.Q_ac / 1e3, Q_loss_kW=self.Q_loss / 1e3,
                    W_iso_kW=None if self.W_iso is None else self.W_iso / 1e3,
                    eta_s_train=self.eta_s_train, eta_iso_shaft=self.eta_iso_shaft,
                    eta_iso_elec=self.eta_iso_elec, T_d_max_C=self.T_d_max - 273.15,
                    spec_shaft_kWh_kg=self.W_shaft / self.m_dot / 3.6e6,
                    spec_elec_kWh_kg=self.W_elec / self.m_dot / 3.6e6, idle=self.idle)


# ------------------------------------------------------------------ 4.1
def stage_pressures(P_in, P_out, N, f_drop=0.0, ratios=None):
    """Stage ratios for a train delivering P_out (THEORY 4.1).

    P_out = P_in (1 - f)^N prod(r_i). Equal ratios by default:
        r = (P_out / (P_in (1 - f)^N))^(1/N)
    With manual ratios r_1..r_{N-1}, the last ratio closes the chain.
    Returns (ratios, idle). idle=True when the overall ratio is <= 1, in which
    case every ratio is 1 and no work is done.
    """
    if N < 1:
        raise ValueError("N must be >= 1")
    if not 0.0 <= f_drop < 1.0:
        raise ValueError("cooler pressure drop fraction must be in [0, 1)")
    overall = P_out / (P_in * (1.0 - f_drop) ** N)
    if overall <= 1.0:
        return [1.0] * N, True
    if ratios is None:
        return [overall ** (1.0 / N)] * N, False
    ratios = [float(r) for r in ratios]
    if len(ratios) == N:
        prod = math.prod(ratios)
        if abs(prod / overall - 1) > 1e-9:
            raise ValueError(f"the {N} manual ratios multiply to {prod:.6g}, but the train needs "
                             f"{overall:.6g}; give N-1 ratios and let the last stage close the chain")
        return ratios, False
    if len(ratios) != N - 1:
        raise ValueError(f"give N-1 = {N - 1} manual ratios (the last stage closes the chain)")
    last = overall / math.prod(ratios)
    if last < 1.0:
        raise ValueError(f"manual ratios multiply to {math.prod(ratios):.4g}, more than the overall "
                         f"ratio {overall:.4g}; the last stage would have to expand the gas")
    return ratios + [last], False


def scale_ratios(ratios_design, P_in, P_out_design, P_out, f_drop=0.0):
    """Design ratios -> ratios at another delivered pressure (THEORY 6.2).

    The logarithms keep their proportions:
        ln r_i = ln r_i,design * ln(P_out/(P_in(1-f)^N)) / ln(P_out,design/(P_in(1-f)^N)).
    Equal ratios stay equal.
    """
    N = len(ratios_design)
    base = P_in * (1.0 - f_drop) ** N
    total_design = math.log(P_out_design / base)
    total = math.log(P_out / base)
    if total <= 0.0:
        return [1.0] * N
    return [math.exp(math.log(r) * total / total_design) for r in ratios_design]


# ------------------------------------------------------------------ 4.2
def stage(fluid, suction: State, P_d, eta_s):
    """One stage with isentropic efficiency (THEORY 4.2).

    h_2s = h(P_d, s_1);  h_2 = h_1 + (h_2s - h_1)/eta_s;  T_d = T(P_d, h_2).
    Returns (discharge state, isentropic outlet state).
    """
    r = P_d / suction.P
    T_guess = suction.T * r ** 0.25
    iso = fluid.T_from_Ps(P_d, suction.s, T_guess, where="isentropic outlet")
    h2 = suction.h + (iso.h - suction.h) / eta_s
    out = fluid.T_from_Ph(P_d, h2, iso.T, where="stage discharge")
    return out, iso


def stage_polytropic(fluid, suction: State, P_d, eta_p, rtol=1e-10):
    """One stage with polytropic efficiency (THEORY 4.2).

    Polytropic efficiency is the efficiency of every infinitesimal step:
        eta_p = v dP / dh  along the path.
    The path is integrated exactly as an ODE in x = ln P:
        dh/dx = P v / eta_p = P / (rho(P, h) eta_p).
    Ideal gas: T_d/T_s = r^((k-1)/(k eta_p)) (verified in tests).
    Returns (discharge state, isentropic outlet state).
    """
    T_last = [suction.T]

    def rhs(x, y):
        P = math.exp(x)
        st = fluid.T_from_Ph(P, y[0], T_last[0], where="polytropic path")
        T_last[0] = st.T
        return [P / (st.rho * eta_p)]

    sol = solve_ivp(rhs, (math.log(suction.P), math.log(P_d)), [suction.h], method="RK45",
                    rtol=rtol, atol=1e-6)
    if not sol.success:
        raise PropertyError(f"polytropic path integration failed: {sol.message}")
    h2 = float(sol.y[0, -1])
    iso = fluid.T_from_Ps(P_d, suction.s, T_last[0], where="isentropic outlet")
    out = fluid.T_from_Ph(P_d, h2, T_last[0], where="stage discharge (polytropic)")
    return out, iso


# ------------------------------------------------------------------ 4.3
def cooler(fluid, inlet: State, T_set, f_drop):
    """Cooler to T_set with a fractional pressure drop (THEORY 4.3).

    Outlet P = (1 - f) P_in, T = T_set; heat removed per kg = h_in - h_out.
    If the gas is already at or below T_set the cooler does nothing: the
    outlet has the inlet enthalpy at the lower pressure and q = 0.
    Returns (outlet state, heat removed per kg).
    """
    P_out = (1.0 - f_drop) * inlet.P
    if inlet.T > T_set:
        out = fluid.state_PT(P_out, T_set, "cooler outlet")
        return out, inlet.h - out.h
    out = fluid.T_from_Ph(P_out, inlet.h, inlet.T, where="cooler outlet (no cooling)")
    return out, 0.0


# ------------------------------------------------------------------ 4.5
def isothermal_work(fluid, P_in, T_in, P_out, check_phase=True):
    """Isothermal reversible work per kg at T_in (THEORY 4.5):
        w_iso = (h(P_out, T_in) - h(P_in, T_in)) - T_in (s(P_out, T_in) - s(P_in, T_in)).
    Returns None (with the reason) if the end state at T_in is not a gas.
    """
    a = fluid.state_PT(P_in, T_in, "isothermal reference (inlet)")
    b = fluid.state_PT(P_out, T_in, "isothermal reference (outlet)")
    if check_phase:
        try:
            fluid.check_phase(b, "isothermal reference outlet")
        except PhaseError:
            return None, (f"isothermal reference work not defined: at the suction temperature "
                          f"{T_in - 273.15:.1f} °C, {P_out / 1e5:.4g} bar is not a gas state for {fluid.label} "
                          "(it would be liquid or two-phase), so isothermal efficiencies are not reported")
    return (b.h - a.h) - T_in * (b.s - a.s), None


# ------------------------------------------------------------- 4.4 / train
def run_train(fluid, spec: TrainSpec, P_in, T_in, P_out, m_dot, check_phases=True,
              ratios=None) -> TrainResult:
    """Steady-state train from (P_in, T_in) to delivered pressure P_out (THEORY 4).

    `ratios` (optional, length N) overrides spec.ratios, e.g. scaled design
    ratios during a fill.
    """
    N = spec.N
    warnings = []
    if ratios is None:
        ratios, idle = stage_pressures(P_in, P_out, N, spec.f_drop, spec.ratios)
    else:
        idle = all(abs(r - 1.0) < 1e-15 for r in ratios)

    def checked(st, where, role=""):
        if not check_phases:
            return st
        st, w = fluid.check_phase(st, where, role)
        warnings.extend(w)
        return st

    inlet = checked(fluid.state_PT(P_in, T_in, "train inlet"), "train inlet", "suction")
    suction = inlet
    stages = []
    for i in range(N):
        r = ratios[i]
        T_cool = spec.T_ac if i == N - 1 else spec.T_ic
        name = "aftercooler" if i == N - 1 else f"intercooler {i + 1}"
        if i > 0:
            suction = checked(suction, f"stage {i + 1} suction", "suction")
        P_d = suction.P * r
        eta = spec.eta_of(i)
        if r == 1.0:
            out, iso = suction, suction
        elif spec.eta_mode == "isentropic":
            out, iso = stage(fluid, suction, P_d, eta)
        elif spec.eta_mode == "polytropic":
            out, iso = stage_polytropic(fluid, suction, P_d, eta)
        else:
            raise ValueError(f"eta_mode must be 'isentropic' or 'polytropic', got {spec.eta_mode!r}")
        out = checked(out, f"stage {i + 1} discharge")
        w_s, w = iso.h - suction.h, out.h - suction.h
        eta_s = w_s / w if w > 0 else 1.0
        c_out, q = cooler(fluid, out, T_cool, spec.f_drop)
        c_out = checked(c_out, f"{name} outlet")
        stages.append(StageResult(i=i + 1, r=r, suction=suction, discharge=out, isentropic_out=iso,
                                  w_s=w_s, w=w, W=m_dot * w, eta_s=eta_s, cooler_out=c_out,
                                  Q_cooler=m_dot * q, over_limit=out.T > spec.T_lim))
        suction = c_out
    delivered = stages[-1].cooler_out
    W_shaft = sum(s.W for s in stages)
    eta_mm = spec.eta_mech * spec.eta_motor
    W_elec = W_shaft / eta_mm
    # Idle train (tank below suction pressure): nothing has to be compressed, so the
    # isothermal reference work is zero, not the negative work of an expansion.
    w_iso, reason = (0.0, None) if idle else isothermal_work(fluid, P_in, T_in, delivered.P, check_phases)
    if reason:
        warnings.append(reason)
    W_iso = None if w_iso is None else m_dot * w_iso
    sum_ws = sum(m_dot * s.w_s for s in stages)
    T_d_max = max(s.discharge.T for s in stages)
    for s in stages:
        if s.over_limit:
            warnings.append(f"stage {s.i} discharge {s.discharge.T - 273.15:.1f} °C exceeds the "
                            f"limit {spec.T_lim - 273.15:.1f} °C")
    return TrainResult(
        fluid_label=fluid.label, backend=fluid.backend, m_dot=m_dot, P_in=P_in, T_in=T_in,
        P_out=delivered.P, N=N, idle=idle, stages=stages, W_shaft=W_shaft, W_elec=W_elec,
        Q_loss=W_elec - W_shaft, Q_ic=sum(s.Q_cooler for s in stages[:-1]), Q_ac=stages[-1].Q_cooler,
        W_iso=W_iso, eta_s_train=sum_ws / W_shaft if W_shaft > 0 else 1.0,
        eta_iso_shaft=None if W_iso is None or W_shaft <= 0 else W_iso / W_shaft,
        eta_iso_elec=None if W_iso is None or W_shaft <= 0 else W_iso / W_elec,
        T_d_max=T_d_max, delivered=delivered, h_suction=inlet.h, warnings=warnings)


def auto_stages(fluid, spec: TrainSpec, P_in, T_in, P_out, m_dot, N_max=10):
    """Smallest N whose equal-ratio train keeps every discharge T <= T_lim and
    every ratio <= r_max at the design point (THEORY 4.4).

    Returns (N, TrainResult, list of (N, ratio, T_d_max) tried). Raises
    ValueError naming the failed limit if no N up to N_max works.
    """
    tried = []
    for N in range(1, N_max + 1):
        s = TrainSpec(**{**asdict(spec), "N": N, "ratios": None})
        res = run_train(fluid, s, P_in, T_in, P_out, m_dot)
        r = res.stages[0].r
        tried.append((N, r, res.T_d_max))
        if res.T_d_max <= spec.T_lim and r <= spec.r_max:
            return N, res, tried
    N, r, Td = tried[-1]
    raise ValueError(f"no stage count up to {N_max} meets the limits: at N = {N} the ratio is "
                     f"{r:.3f} (limit {spec.r_max}) and the hottest discharge is {Td - 273.15:.1f} °C "
                     f"(limit {spec.T_lim - 273.15:.1f} °C)")


def optimise_ratios(fluid, spec: TrainSpec, P_in, T_in, P_out, m_dot):
    """Stage ratios that minimise total shaft work for a fixed overall ratio.

    Variables x_i = ln r_i for the first N-1 stages; the last stage closes
    the chain (so prod r_i is fixed). SLSQP with x_i >= 0.
    Returns (ratios, TrainResult).
    """
    N = spec.N
    overall = P_out / (P_in * (1 - spec.f_drop) ** N)
    L = math.log(overall)

    def ratios_of(x):
        return [math.exp(v) for v in x] + [math.exp(L - sum(x))]

    def work(x):
        if sum(x) > L:
            return 1e30
        res = run_train(fluid, spec, P_in, T_in, P_out, m_dot, check_phases=False, ratios=ratios_of(x))
        return res.W_shaft / (m_dot * 1e3)  # kJ/kg, a well-scaled objective

    x0 = np.full(N - 1, L / N)
    if N == 1:
        rs = [overall]
    else:
        opt = minimize(work, x0, method="SLSQP", bounds=[(0.0, L)] * (N - 1),
                       constraints=[{"type": "ineq", "fun": lambda x: L - sum(x)}],
                       options={"ftol": 1e-12, "maxiter": 500})
        if not opt.success:
            raise RuntimeError(f"ratio optimisation failed: {opt.message}")
        rs = ratios_of(opt.x)
    return rs, run_train(fluid, spec, P_in, T_in, P_out, m_dot, ratios=rs)


def stage_sweep(fluid, spec: TrainSpec, P_in, T_in, P_out, m_dot, Ns=range(1, 9)):
    """Equal-ratio trains for each N; one row per N (pandas DataFrame)."""
    import pandas as pd
    rows = []
    for N in Ns:
        s = TrainSpec(**{**asdict(spec), "N": N, "ratios": None})
        res = run_train(fluid, s, P_in, T_in, P_out, m_dot)
        row = res.summary()
        row["meets_T_lim"] = res.T_d_max <= spec.T_lim
        row["meets_r_max"] = row["ratio"] <= spec.r_max
        row["n_warnings"] = len(res.warnings)
        rows.append(row)
    return pd.DataFrame(rows)
