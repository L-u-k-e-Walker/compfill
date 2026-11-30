"""Recon 02: phase handling, failure modes, range limits, PR behaviour and speed.

Sections (printed to stdout; run with  python -u recon/02_phase_failure_speed.py):
  A  binary interaction parameters, trying both component orders
  B  imposing the gas phase: speed and agreement with the unimposed flash
  C  two-phase detection for mixtures (PT flash, phase envelope, DT inside the dome)
  D  silent PH/PS errors and a residual check that catches them
  E  pure CO2 near saturation: what phase() and Q report
  F  states outside the EOS validity range: error or silent extrapolation?
  G  Peng-Robinson for pure fluids and its reference state vs HEOS
  H  air: pseudo-pure (Lemmon 2000) vs N2/O2/Ar mixture (HEOS) vs PR mixture
"""
import itertools
import sys
import time
from pathlib import Path

import CoolProp.CoolProp as CP

sys.path.insert(0, str(Path(__file__).parent))
from _killable import run  # noqa: E402

AIR3 = "Nitrogen&Oxygen&Argon"
XAIR = [0.7812, 0.2096, 0.0092]
FLUIDS = ["Nitrogen", "Oxygen", "Argon", "CarbonDioxide", "Hydrogen", "Methane", "Helium"]


def state(backend, fluid, x=None, phase=None):
    st = CP.AbstractState(backend, fluid)
    if x is not None:
        st.set_mole_fractions(x)
    if phase is not None:
        st.specify_phase(phase)
    return st


def timeit(st, code, a, b, n=30):
    t0 = time.perf_counter()
    for _ in range(n):
        st.update(code, a, b)
    return (time.perf_counter() - t0) / n * 1e6


PHASE_NAME = {getattr(CP, k): k.replace("iphase_", "") for k in dir(CP) if k.startswith("iphase_")}

# ---------------------------------------------------------------- A
print("=== A. binary interaction parameters (both orders) ===")
for a, b in itertools.combinations(FLUIDS, 2):
    ca, cb = (CP.get_fluid_param_string(f, "CAS") for f in (a, b))
    found = None
    for c1, c2 in [(ca, cb), (cb, ca)]:
        try:
            bib = CP.get_mixture_binary_pair_data(c1, c2, "BibTeX")
            bt = CP.get_mixture_binary_pair_data(c1, c2, "betaT")
            gt = CP.get_mixture_binary_pair_data(c1, c2, "gammaT")
            F = CP.get_mixture_binary_pair_data(c1, c2, "F")
            found = f"betaT={float(bt):.4f} gammaT={float(gt):.4f} F={F} source={bib}"
            break
        except ValueError:
            continue
    print(f"  {a+'&'+b:26s} {found or 'NO PARAMETERS'}")

# ---------------------------------------------------------------- B
print("\n=== B. imposing the gas phase: speed (us/call) and agreement ===")
cases = [("HEOS", "Air", None), ("HEOS", "Nitrogen", None), ("HEOS", "Hydrogen", None),
         ("HEOS", AIR3, XAIR), ("HEOS", "Methane&CarbonDioxide", [0.5, 0.5]),
         ("HEOS", "Nitrogen&Hydrogen", [0.5, 0.5]), ("PR", AIR3, XAIR)]
T, P = 350.0, 100e5


def speed_case(backend, fluid, x):
    out = []
    ref = state(backend, fluid, x)
    ref.update(CP.PT_INPUTS, P, T)
    D, H, S, U = ref.rhomolar(), ref.hmolar(), ref.smolar(), ref.umolar()
    for label, ph in [("free", None), ("gas", CP.iphase_gas)]:
        st = state(backend, fluid, x, ph)
        row = [label]
        for code, a, b in [(CP.PT_INPUTS, P, T), (CP.DmolarT_INPUTS, D, T), (CP.PSmolar_INPUTS, P, S),
                           (CP.HmolarP_INPUTS, H, P), (CP.DmolarUmolar_INPUTS, D, U)]:
            try:
                us = timeit(st, code, a, b, n=10)
                row.append(f"{us:8.0f}  dT={st.T()-T:+.1e}")
            except ValueError as e:
                row.append(f"ERR {str(e)[:30]}")
        out.append(row)
    return out


print(f"  state T={T} K, P={P/1e5} bar;  columns PT | DT | PS | PH | DU")
for backend, fluid, x in cases:
    res = run(speed_case, backend, fluid, x, timeout=120)
    if res[0] != "ok":
        print(f"  {backend} {fluid}: {res}")
        continue
    for row in res[1]:
        print(f"  {backend:4s} {fluid:22s} {row[0]:4s} | " + " | ".join(row[1:]))

# ---------------------------------------------------------------- C
print("\n=== C. two-phase detection for mixtures ===")


def pt_unimposed(fluid, x, T, P):
    st = state("HEOS", fluid, x)
    st.update(CP.PT_INPUTS, P, T)
    return (PHASE_NAME.get(st.phase(), st.phase()), round(st.Q(), 4), round(st.rhomolar(), 2))


for fluid, x, T, P in [("Methane&CarbonDioxide", [0.5, 0.5], 220.0, 20e5),
                       ("CarbonDioxide&Nitrogen", [0.9, 0.1], 270.0, 40e5),
                       ("CarbonDioxide&Nitrogen", [0.9, 0.1], 293.15, 60e5),
                       ("CarbonDioxide&Nitrogen", [0.5, 0.5], 250.0, 50e5),
                       ("CarbonDioxide&Nitrogen", [0.9, 0.1], 330.0, 60e5),
                       (AIR3, XAIR, 100.0, 10e5)]:
    print(f"  PT {fluid} x={x} T={T} P={P/1e5} bar ->", run(pt_unimposed, fluid, x, T, P, timeout=60))


def envelope(fluid, x):
    st = state("HEOS", fluid, x)
    st.build_phase_envelope("")
    pe = st.get_phase_envelope_data()
    Ts, Ps = list(pe.T), list(pe.p)
    i = max(range(len(Ps)), key=Ps.__getitem__)
    j = max(range(len(Ts)), key=Ts.__getitem__)
    return dict(n=len(Ts), cricondenbar=(round(Ts[i], 2), round(Ps[i] / 1e5, 2)),
                cricondentherm=(round(Ts[j], 2), round(Ps[j] / 1e5, 2)))


for fluid, x in [("CarbonDioxide&Nitrogen", [0.9, 0.1]), (AIR3, XAIR), ("Methane&CarbonDioxide", [0.5, 0.5])]:
    print(f"  phase envelope {fluid} {x}:", run(envelope, fluid, x, timeout=60))


def dt_inside(fluid, x, T, P):
    """Density at a two-phase PT point, then ask for that (rho, T) with the gas phase imposed."""
    st = state("HEOS", fluid, x)
    st.update(CP.PT_INPUTS, P, T)
    rho, ph = st.rhomolar(), PHASE_NAME.get(st.phase())
    g = state("HEOS", fluid, x, CP.iphase_gas)
    g.update(CP.DmolarT_INPUTS, rho, T)
    return dict(PT_phase=ph, rho=round(rho, 2), DT_gas_imposed_P_bar=round(g.p() / 1e5, 3),
                DT_phase=PHASE_NAME.get(g.phase()))


print("  DT with gas imposed at a two-phase density (CO2/N2 90/10, 270 K, 40 bar):",
      run(dt_inside, "CarbonDioxide&Nitrogen", [0.9, 0.1], 270.0, 40e5, timeout=60))

# ---------------------------------------------------------------- D
print("\n=== D. silent PH errors and a residual check ===")


def ph_check(fluid, x, T, P):
    ref = state("HEOS", fluid, x)
    ref.update(CP.PT_INPUTS, P, T)
    H = ref.hmolar()
    st = state("HEOS", fluid, x)
    st.update(CP.HmolarP_INPUTS, H, P)
    T_found = st.T()
    chk = state("HEOS", fluid, x)
    chk.update(CP.PT_INPUTS, P, T_found)
    return dict(T_true=T, T_found=round(T_found, 4), h_target=round(H, 2), h_at_T_found=round(chk.hmolar(), 2),
                phase_ref=PHASE_NAME.get(ref.phase()), phase_found=PHASE_NAME.get(st.phase()))


for T, P in [(293.15, 101325.0), (293.15, 241e5), (423.15, 100e5), (250.0, 50e5)]:
    print(f"  O2/CO2 50/50 PH at T={T} P={P/1e5}:", run(ph_check, "Oxygen&CarbonDioxide", [0.5, 0.5], T, P, timeout=60))

# ---------------------------------------------------------------- E
print("\n=== E. pure CO2 near saturation ===")
psat20 = CP.PropsSI("P", "T", 293.15, "Q", 1, "CO2")
print(f"  Psat(20 C) = {psat20/1e5:.3f} bar")
for P in [50e5, psat20 * 0.999, psat20 * 1.001, 60e5, 80e5]:
    st = state("HEOS", "CarbonDioxide")
    st.update(CP.PT_INPUTS, P, 293.15)
    print(f"  PT 20 C, {P/1e5:7.3f} bar: phase={PHASE_NAME.get(st.phase())}, Q={st.Q():.3f}, rho={st.rhomass():.1f} kg/m3")
st = state("HEOS", "CarbonDioxide")
rho_mid = 0.5 * (CP.PropsSI("Dmolar", "T", 293.15, "Q", 0, "CO2") + CP.PropsSI("Dmolar", "T", 293.15, "Q", 1, "CO2"))
st.update(CP.DmolarT_INPUTS, rho_mid, 293.15)
print(f"  DT at mid-dome density: phase={PHASE_NAME.get(st.phase())}, Q={st.Q():.3f}, P={st.p()/1e5:.3f} bar")
U = st.umolar()
st.update(CP.DmolarUmolar_INPUTS, rho_mid, U)
print(f"  DU at same state: phase={PHASE_NAME.get(st.phase())}, Q={st.Q():.3f}, T={st.T():.3f} K")
try:
    print("  PropsSI('Phase') liquid:", CP.PropsSI("Phase", "T", 293.15, "P", 60e5, "CO2"),
          " PhaseSI:", CP.PhaseSI("T", 293.15, "P", 60e5, "CO2"))
except ValueError as e:
    print("  PropsSI Phase error", e)

# ---------------------------------------------------------------- F
print("\n=== F. outside the EOS validity range ===")


def out_of_range(fluid, T, P):
    st = state("HEOS", fluid)
    st.update(CP.PT_INPUTS, P, T)
    return dict(rho=round(st.rhomass(), 3), h=round(st.hmass(), 1), Tmax=st.Tmax(), pmax_bar=st.pmax() / 1e5)


for fluid, T, P in [("Methane", 700.0, 100e5), ("Methane", 1500.0, 100e5), ("Oxygen", 300.0, 1000e5),
                    ("Hydrogen", 1100.0, 100e5), ("Nitrogen", 2500.0, 100e5), ("Nitrogen", 300.0, 30000e5)]:
    print(f"  {fluid} T={T} P={P/1e5} bar:", run(out_of_range, fluid, T, P, timeout=30))
try:
    print("  PropsSI Methane 1500 K:", CP.PropsSI("H", "T", 1500, "P", 1e7, "Methane"))
except ValueError as e:
    print("  PropsSI raises ValueError:", str(e)[:120])

# ---------------------------------------------------------------- G
print("\n=== G. Peng-Robinson for pure fluids ===")


def pr_pure(fluid, T, P, phase):
    st = state("PR", fluid, None, phase)
    st.update(CP.PT_INPUTS, P, T)
    h = state("HEOS", fluid)
    h.update(CP.PT_INPUTS, P, T)
    return dict(Z_PR=round(st.compressibility_factor(), 5), Z_HEOS=round(h.compressibility_factor(), 5),
                h_PR=round(st.hmolar(), 2), h_HEOS=round(h.hmolar(), 2), s_PR=round(st.smolar(), 4),
                s_HEOS=round(h.smolar(), 4))


for fluid in ["Nitrogen", "Hydrogen", "Helium", "Argon"]:
    for ph in [None, CP.iphase_gas]:
        print(f"  {fluid} 293 K 1 atm phase={PHASE_NAME.get(ph, 'free')}:",
              run(pr_pure, fluid, 293.15, 101325.0, ph, timeout=30))
print("  N2 293 K 241 bar gas imposed:", run(pr_pure, "Nitrogen", 293.15, 241e5, CP.iphase_gas, timeout=30))

# ---------------------------------------------------------------- H
print("\n=== H. air representations (states rel. to 293.15 K, 1 atm) ===")


def air_rows():
    reps = [("HEOS pseudo-pure Air", "HEOS", "Air", None, None),
            ("HEOS N2/O2/Ar", "HEOS", AIR3, XAIR, CP.iphase_gas),
            ("PR N2/O2/Ar", "PR", AIR3, XAIR, CP.iphase_gas)]
    out = []
    for name, be, fl, x, ph in reps:
        st = state(be, fl, x, ph)
        st.update(CP.PT_INPUTS, 101325.0, 293.15)
        h0, s0 = st.hmass(), st.smass()
        M = st.molar_mass()
        for T, P in [(293.15, 101325.0), (293.15, 241e5), (423.15, 241e5), (233.15, 241e5), (293.15, 700e5)]:
            st.update(CP.PT_INPUTS, P, T)
            out.append(f"  {name:22s} T={T:6.2f} P={P/1e5:6.1f}  Z={st.compressibility_factor():.5f}  "
                       f"cp={st.cpmass():7.2f}  h-h0={(st.hmass()-h0)/1e3:8.3f} kJ/kg  "
                       f"s-s0={(st.smass()-s0):8.3f} J/kgK  M={M*1e3:.4f} g/mol")
    return out


res = run(air_rows, timeout=120)
print("\n".join(res[1]) if res[0] == "ok" else res)
