"""Recon 04: follow-ups from recon 03.

  a  Does a CoolProp flash (PH/PS) clear a phase imposed with specify_phase()?
  b  PR pure fluids: fresh state, imposed 'gas' vs 'supercritical_gas' vs none.
  c  Dense CO2-rich mixture: gas-imposed vs unimposed PT, and a local
     (expanding) bracket for the T solve instead of the full window.
  d  Is the N2/H2 cricondentherm of 1024 K real? Unimposed PT at warm states.
  e  Unimposed PT stability check cost and phase labels for single-phase
     CO2/N2 states below Tc(CO2).
"""
import sys
import time
from pathlib import Path

import CoolProp.CoolProp as CP
from scipy.optimize import brentq

sys.path.insert(0, str(Path(__file__).parent))
from _killable import run  # noqa: E402

PH_NAME = {getattr(CP, k): k.replace("iphase_", "") for k in dir(CP) if k.startswith("iphase_")}


def mk(backend, fluid, x=None, phase=None):
    st = CP.AbstractState(backend, fluid)
    if x is not None:
        st.set_mole_fractions(x)
    if phase is not None:
        st.specify_phase(phase)
    return st


# ---------------------------------------------------------------- a
print("=== a. does a failed / successful flash clear the imposed phase? ===")


def flash_clears(backend, fluid, x):
    st = mk(backend, fluid, x, CP.iphase_gas)
    st.update(CP.PT_INPUTS, 50e5, 300.0)
    h = st.hmolar()
    msgs = []
    try:
        st.update(CP.HmolarP_INPUTS, h, 50e5)
        msgs.append(f"PH ok T={st.T():.3f}")
    except ValueError as e:
        msgs.append(f"PH error: {str(e)[:50]}")
    t0 = time.perf_counter()
    try:
        st.update(CP.PT_INPUTS, 50e5, 300.0)
        msgs.append(f"PT after: ok, {1e6*(time.perf_counter()-t0):.0f} us")
    except ValueError as e:
        msgs.append(f"PT after: error: {str(e)[:60]}")
    return msgs


for case in [("PR", "Nitrogen", None), ("HEOS", "Nitrogen&Oxygen&Argon", [0.7812, 0.2096, 0.0092])]:
    print(" ", case[:2], run(flash_clears, *case))

# ---------------------------------------------------------------- b
print("\n=== b. PR pure fluids, fresh state per call ===")


def pr_pt(fluid, T, P, phase):
    st = mk("PR", fluid, None, phase)
    st.update(CP.PT_INPUTS, P, T)
    return round(st.compressibility_factor(), 5)


for fluid in ["Nitrogen", "Hydrogen", "Helium", "CarbonDioxide"]:
    for T, P in [(350.0, 1.01325e5), (293.15, 241e5), (450.0, 450e5), (250.0, 50e5)]:
        res = {}
        for name, ph in [("none", None), ("gas", CP.iphase_gas), ("sc_gas", CP.iphase_supercritical_gas),
                         ("sc", CP.iphase_supercritical)]:
            r = run(pr_pt, fluid, T, P, ph, timeout=20)
            res[name] = r[1] if r[0] == "ok" else ("ERR " + str(r[1])[:40])
        h = mk("HEOS", fluid)
        h.update(CP.PT_INPUTS, P, T)
        print(f"  {fluid:13s} T={T:6.1f} P={P/1e5:6.1f}  Z_HEOS={h.compressibility_factor():.5f}  PR: {res}")

# ---------------------------------------------------------------- c
print("\n=== c. dense CO2/N2 90/10 ===")
F, X = "CarbonDioxide&Nitrogen", [0.9, 0.1]


def dense(T, P):
    out = {}
    free = mk("HEOS", F, X)
    t0 = time.perf_counter()
    free.update(CP.PT_INPUTS, P, T)
    out["free"] = (PH_NAME[free.phase()], round(free.rhomolar(), 2), round(free.hmolar(), 2),
                   f"{1e3*(time.perf_counter()-t0):.1f} ms")
    for name, ph in [("gas", CP.iphase_gas), ("sc_gas", CP.iphase_supercritical_gas),
                     ("liquid", CP.iphase_liquid), ("sc_liq", CP.iphase_supercritical_liquid)]:
        try:
            s = mk("HEOS", F, X, ph)
            s.update(CP.PT_INPUTS, P, T)
            out[name] = (round(s.rhomolar(), 2), round(s.hmolar(), 2))
        except ValueError as e:
            out[name] = "ERR " + str(e)[:40]
    return out


for T, P in [(350.0, 241e5), (293.15, 241e5), (250.0, 241e5), (450.0, 241e5), (350.0, 450e5), (320.0, 100e5)]:
    print(f"  T={T} P={P/1e5}:", run(dense, T, P, timeout=60))


def local_bracket_PH(T_true, P, phase):
    """Expanding bracket around a guess (here T_true*1.3 to mimic an imperfect guess)."""
    ref = mk("HEOS", F, X)
    ref.update(CP.PT_INPUTS, P, T_true)
    target = ref.hmolar()
    st = mk("HEOS", F, X, phase)

    def f(T):
        st.update(CP.PT_INPUTS, P, T)
        return st.hmolar() - target

    g = 1.3 * T_true
    lo, hi = g / 1.05, g * 1.05
    n = 0
    while f(lo) * f(hi) > 0 and n < 60:
        lo, hi = lo / 1.05, hi * 1.05
        n += 1
    T = brentq(f, lo, hi, xtol=1e-9)
    return dict(T_found=round(T, 6), err=T - T_true, expansions=n)


for T, P in [(350.0, 241e5), (293.15, 241e5), (450.0, 241e5)]:
    for name, ph in [("free", None), ("gas", CP.iphase_gas)]:
        print(f"  local-bracket PH T={T} P={P/1e5} phase={name}:", run(local_bracket_PH, T, P, ph, timeout=120))

# ---------------------------------------------------------------- d
print("\n=== d. N2/H2 50/50 warm states, unimposed PT ===")


def nh(T, P):
    s = mk("HEOS", "Nitrogen&Hydrogen", [0.5, 0.5])
    s.update(CP.PT_INPUTS, P, T)
    return PH_NAME[s.phase()], round(s.Q(), 3)


for T, P in [(300.0, 50e5), (500.0, 50e5), (900.0, 300e5), (80.0, 50e5)]:
    print(f"  T={T} P={P/1e5}:", run(nh, T, P, timeout=30))

# ---------------------------------------------------------------- e
print("\n=== e. unimposed PT on CO2/N2 90/10 below Tc(CO2) ===")


def chk(T, P):
    s = mk("HEOS", F, X)
    t0 = time.perf_counter()
    s.update(CP.PT_INPUTS, P, T)
    return PH_NAME[s.phase()], round(s.Q(), 3), f"{1e3*(time.perf_counter()-t0):.1f} ms"


for T, P in [(300.0, 10e5), (290.0, 30e5), (280.0, 45e5), (293.15, 70e5), (293.15, 100e5), (293.15, 50e5)]:
    print(f"  T={T} P={P/1e5}:", run(chk, T, P, timeout=30))
