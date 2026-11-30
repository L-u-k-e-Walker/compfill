"""Recon 03: prototype of the planned property strategy, checked against CoolProp.

Planned strategy (see docs/RECON.md):
  * Only call the direct CoolProp inputs: PT (pressure, temperature) and DT
    (density, temperature). For mixtures and for PR impose the gas phase so
    CoolProp skips its slow stability test.
  * Get T from (P, h), (P, s) or (rho, u) with our own bracketed 1-D solve
    (scipy brentq) over T. This works because, in one phase, h and s rise
    with T at fixed P (cp > 0), and u rises with T at fixed rho (cv > 0).
  * Afterwards verify the residual, and guard against two-phase states with
    the cricondentherm (the highest T at which two phases can coexist):
    above it the state is single-phase; below it run CoolProp's full,
    unimposed PT flash, which has a stability test.

This script compares the prototype with CoolProp's own flashes on a grid and
times both. Output: recon/out/03_log.txt (stdout) and recon/out/03_solver.csv.
"""
import sys
import time
from pathlib import Path

import CoolProp.CoolProp as CP
import numpy as np
import pandas as pd
from scipy.optimize import brentq

sys.path.insert(0, str(Path(__file__).parent))
from _killable import run  # noqa: E402

OUT = Path(__file__).parent / "out"
AIR3, XAIR = "Nitrogen&Oxygen&Argon", [0.7812, 0.2096, 0.0092]


def new_state(backend, fluid, x):
    st = CP.AbstractState(backend, fluid)
    if x is not None:
        st.set_mole_fractions(x)
    if x is not None or backend == "PR":
        st.specify_phase(CP.iphase_gas)
    return st


def T_window(fluid):
    comps = fluid.split("&")
    tmin = max(CP.PropsSI("Tmin", c) for c in comps)
    tmax = min(CP.PropsSI("Tmax", c) for c in comps)
    return max(tmin + 1.0, 100.0), min(tmax, 1000.0)


def solve_T(st, fixed, target, kind, window):
    """Find T with prop(fixed, T) == target. kind: 'PH', 'PS' (fixed = P) or 'DU' (fixed = rho)."""
    def f(T):
        if kind == "DU":
            st.update(CP.DmolarT_INPUTS, fixed, T)
            return st.umolar() - target
        st.update(CP.PT_INPUTS, fixed, T)
        return (st.hmolar() if kind == "PH" else st.smolar()) - target

    lo, hi = window
    # move the low end up until PT/DT evaluates (gas-imposed calls can fail at cold, dense states)
    for _ in range(40):
        try:
            flo = f(lo)
            break
        except ValueError:
            lo += 0.05 * (hi - lo)
    fhi = f(hi)
    if flo * fhi > 0:
        raise ValueError(f"no root for {kind}={target} in T window [{lo:.1f}, {hi:.1f}]")
    T = brentq(f, lo, hi, xtol=1e-9, rtol=1e-12, maxiter=200)
    f(T)  # leave the state at the solution
    return T


def cricondentherm(fluid, x):
    if x is None:
        return CP.PropsSI("Tcrit", fluid)
    st = CP.AbstractState("HEOS", fluid)
    st.set_mole_fractions(x)
    st.build_phase_envelope("")
    return max(st.get_phase_envelope_data().T)


CASES = [("HEOS", "Air", None), ("HEOS", "Nitrogen", None), ("HEOS", "Hydrogen", None),
         ("HEOS", "Helium", None), ("HEOS", "Methane", None), ("HEOS", "CarbonDioxide", None),
         ("HEOS", AIR3, XAIR), ("HEOS", "Nitrogen&Oxygen", [0.79, 0.21]),
         ("HEOS", "CarbonDioxide&Nitrogen", [0.9, 0.1]), ("HEOS", "Methane&CarbonDioxide", [0.8, 0.2]),
         ("HEOS", "Nitrogen&Hydrogen", [0.5, 0.5]), ("PR", AIR3, XAIR), ("PR", "Nitrogen", None),
         ("PR", "Hydrogen", None)]
TS = [250.0, 293.15, 350.0, 450.0, 600.0]
PS = [1.01325e5, 10e5, 50e5, 241e5, 450e5]


def one_case(backend, fluid, x):
    rows = []
    st = new_state(backend, fluid, x)
    ref = CP.AbstractState(backend, fluid)  # unimposed, for the reference phase
    if x is not None:
        ref.set_mole_fractions(x)
    win = T_window(fluid)
    for T in TS:
        if T > win[1]:
            continue
        for P in PS:
            try:
                st.update(CP.PT_INPUTS, P, T)
            except ValueError as e:
                rows.append(dict(T=T, P_bar=P / 1e5, kind="PT", ok=False, err=str(e)[:80]))
                continue
            D, H, S, U = st.rhomolar(), st.hmolar(), st.smolar(), st.umolar()
            try:
                if x is None and backend == "HEOS":
                    ref.update(CP.PT_INPUTS, P, T)
                    ph = ref.phase()
                else:
                    ph = None
            except ValueError:
                ph = None
            if x is None and backend == "HEOS" and ph in (CP.iphase_liquid, CP.iphase_twophase):
                continue  # pure-fluid liquid states are out of scope for the gas solvers
            for kind, fixed, target in [("PH", P, H), ("PS", P, S), ("DU", D, U)]:
                t0 = time.perf_counter()
                try:
                    Tf = solve_T(st, fixed, target, kind, win)
                    dt = time.perf_counter() - t0
                    rows.append(dict(T=T, P_bar=P / 1e5, kind=kind, ok=True, T_err=Tf - T,
                                     P_err_rel=st.p() / P - 1, ms_ours=dt * 1e3))
                except ValueError as e:
                    rows.append(dict(T=T, P_bar=P / 1e5, kind=kind, ok=False, err=str(e)[:80]))
                # CoolProp's own flash with the same state object (phase imposed where we impose it)
                code = {"PH": (CP.HmolarP_INPUTS, H, P), "PS": (CP.PSmolar_INPUTS, P, S),
                        "DU": (CP.DmolarUmolar_INPUTS, D, U)}[kind]
                t0 = time.perf_counter()
                try:
                    st.update(*code)
                    rows[-1]["ms_coolprop"] = (time.perf_counter() - t0) * 1e3
                    rows[-1]["T_err_coolprop"] = st.T() - T
                except ValueError as e:
                    rows[-1]["ms_coolprop"] = np.nan
                    rows[-1]["coolprop_err"] = str(e)[:60]
    return rows


all_rows = []
for backend, fluid, x in CASES:
    res = run(one_case, backend, fluid, x, timeout=300)
    if res[0] != "ok":
        print(f"{backend} {fluid}: {res}")
        continue
    for r in res[1]:
        r.update(backend=backend, fluid=fluid)
    all_rows += res[1]

df = pd.DataFrame(all_rows)
df.to_csv(OUT / "03_solver.csv", index=False)
pd.set_option("display.width", 220)
g = df.groupby(["backend", "fluid", "kind"])
summ = pd.DataFrame({
    "n": g.size(), "ok": g.ok.sum(),
    "max|dT| ours": g.T_err.apply(lambda s: s.abs().max()),
    "max|dT| CoolProp": g.T_err_coolprop.apply(lambda s: s.abs().max()),
    "ms ours (median)": g.ms_ours.median().round(3),
    "ms CoolProp (median)": g.ms_coolprop.median().round(3),
})
print(summ.to_string())
bad = df[~df.ok.astype(bool)]
if len(bad):
    print("\nFailures of our solver:")
    print(bad[["backend", "fluid", "T", "P_bar", "kind", "err"]].to_string())

print("\nCricondentherm guard values:")
for fluid, x in [("CarbonDioxide&Nitrogen", [0.9, 0.1]), (AIR3, XAIR), ("Methane&CarbonDioxide", [0.8, 0.2]),
                 ("Nitrogen&Hydrogen", [0.5, 0.5]), ("CarbonDioxide", None)]:
    print(f"  {fluid} {x}: ", run(cricondentherm, fluid, x, timeout=60))

print("\nIdeal-gas cp0 at 293.15 K (J/kg/K) and k = cp0/(cp0 - R):")
for backend, fluid, x in [("HEOS", "Air", None), ("HEOS", AIR3, XAIR), ("HEOS", "Hydrogen", None),
                          ("HEOS", "CarbonDioxide", None), ("PR", AIR3, XAIR)]:
    st = new_state(backend, fluid, x)
    st.update(CP.PT_INPUTS, 101325.0, 293.15)
    R = 8.314462618 / st.molar_mass()
    print(f"  {backend} {fluid}: cp0={st.cp0mass():.2f}  R={R:.3f}  k={st.cp0mass()/(st.cp0mass()-R):.4f}")
