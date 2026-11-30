"""Recon 01: which fluids and binary mixtures CoolProp supports, and which flash
input pairs work for each, with the HEOS and PR backends.

Writes recon/out/01_pairs.csv (binary parameter sources) and
recon/out/01_flashes.csv (flash success / error message per mixture, backend,
input pair and state).
"""
import itertools
import time
from pathlib import Path

import CoolProp
import CoolProp.CoolProp as CP
import pandas as pd

OUT = Path(__file__).parent / "out"
OUT.mkdir(exist_ok=True)

FLUIDS = ["Nitrogen", "Oxygen", "Argon", "CarbonDioxide", "Hydrogen", "Methane", "Helium"]

print("CoolProp", CoolProp.__version__)
for f in FLUIDS + ["Air"]:
    cas = CP.get_fluid_param_string(f, "CAS")
    tc = CP.PropsSI("Tcrit", f)
    pc = CP.PropsSI("pcrit", f)
    tmax = CP.PropsSI("Tmax", f)
    pmax = CP.PropsSI("pmax", f)
    tmin = CP.PropsSI("Tmin", f)
    bib = CP.get_BibTeXKey(f, "EOS")
    print(f"{f:14s} CAS {cas:10s} Tc {tc:8.2f} K  pc {pc/1e5:8.2f} bar  "
          f"Tmin {tmin:7.2f}  Tmax {tmax:7.1f} K  pmax {pmax/1e5:8.0f} bar  EOS {bib}")

# --- binary interaction parameters present in the library -------------------
rows = []
for a, b in itertools.combinations(FLUIDS, 2):
    ca = CP.get_fluid_param_string(a, "CAS")
    cb = CP.get_fluid_param_string(b, "CAS")
    row = {"pair": f"{a}&{b}"}
    for key in ["betaT", "gammaT", "betaV", "gammaV", "F", "function", "BibTeX"]:
        try:
            row[key] = CP.get_mixture_binary_pair_data(ca, cb, key)
        except ValueError as e:
            row[key] = f"ERR: {str(e)[:60]}"
    rows.append(row)
pairs = pd.DataFrame(rows)
pairs.to_csv(OUT / "01_pairs.csv", index=False)
print("\nBinary pair data (HEOS):")
print(pairs[["pair", "betaT", "gammaT", "F", "function", "BibTeX"]].to_string(index=False))

# --- PR kij defaults ----------------------------------------------------------
print("\nPR kij defaults:")
for a, b in [("Nitrogen", "Oxygen"), ("Nitrogen", "CarbonDioxide"), ("Methane", "CarbonDioxide"),
             ("Hydrogen", "Methane")]:
    st = CP.AbstractState("PR", f"{a}&{b}")
    try:
        k = st.get_binary_interaction_double(0, 1, "kij")
    except ValueError as e:
        k = f"ERR {e}"
    print(f"  {a}&{b}: kij = {k}")


# --- flash matrix --------------------------------------------------------------
def try_flash(backend, fluid, x, pair_name, state_ref):
    """Compute a reference state with PT, then try to reproduce it from other input pairs."""
    T, P = state_ref
    rec = {"backend": backend, "fluid": fluid, "x": str(x), "T_ref": T, "P_ref_bar": P / 1e5, "pair": pair_name}
    try:
        st = CP.AbstractState(backend, fluid)
        if x is not None:
            st.set_mole_fractions(x)
        st.update(CP.PT_INPUTS, P, T)
        ref = dict(D=st.rhomolar(), H=st.hmolar(), S=st.smolar(), U=st.umolar(), phase=st.phase())
    except ValueError as e:
        rec.update(ok=False, err="PT ref failed: " + str(e)[:150])
        return rec
    rec["phase_ref"] = ref["phase"]
    inputs = {
        "PT": (CP.PT_INPUTS, P, T),
        "DT": (CP.DmolarT_INPUTS, ref["D"], T),
        "PH": (CP.HmolarP_INPUTS, ref["H"], P),
        "PS": (CP.PSmolar_INPUTS, P, ref["S"]),
        "DU": (CP.DmolarUmolar_INPUTS, ref["D"], ref["U"]),
        "DH": (CP.DmolarHmolar_INPUTS, ref["D"], ref["H"]),
    }
    code, v1, v2 = inputs[pair_name]
    try:
        st2 = CP.AbstractState(backend, fluid)
        if x is not None:
            st2.set_mole_fractions(x)
        t0 = time.perf_counter()
        n = 20
        for _ in range(n):
            st2.update(code, v1, v2)
        dt = (time.perf_counter() - t0) / n
        rec.update(ok=True, T_err=st2.T() - T, P_err_rel=st2.p() / P - 1, us_per_call=dt * 1e6, err="")
    except ValueError as e:
        rec.update(ok=False, err=str(e)[:200])
    return rec


MIXES = [("Air", None)]
MIXES += [(f, None) for f in FLUIDS]
MIXES += [("Nitrogen&Oxygen&Argon", [0.7812, 0.2096, 0.0092])]  # Lemmon 2000 air composition
MIXES += [(f"{a}&{b}", [0.5, 0.5]) for a, b in itertools.combinations(FLUIDS, 2)]
MIXES += [("Nitrogen&Oxygen", [0.79, 0.21]), ("CarbonDioxide&Nitrogen", [0.9, 0.1])]

STATES = [(293.15, 101325.0), (293.15, 241e5), (423.15, 100e5), (250.0, 50e5)]
TIMEOUT_S = 20.0
MAX_PAR = 8


def _worker(args, q):
    q.put(try_flash(*args))


def run_all(cases):
    """Run each flash in its own forked process so a hung C++ solver can be killed."""
    import multiprocessing as mp
    ctx = mp.get_context("fork")
    pending = list(cases)
    running = []  # (proc, queue, args, t_start)
    results = []
    while pending or running:
        while pending and len(running) < MAX_PAR:
            args = pending.pop(0)
            q = ctx.Queue()
            pr = ctx.Process(target=_worker, args=(args, q))
            pr.start()
            running.append((pr, q, args, time.perf_counter()))
        still = []
        for pr, q, args, t0 in running:
            if not q.empty():
                results.append(q.get())
                pr.join()
            elif not pr.is_alive():
                backend, fluid, x, pair_name, (T, P) = args
                results.append(dict(backend=backend, fluid=fluid, x=str(x), T_ref=T, P_ref_bar=P / 1e5,
                                    pair=pair_name, ok=False, err=f"process died (exit {pr.exitcode})"))
            elif time.perf_counter() - t0 > TIMEOUT_S:
                pr.kill()
                pr.join()
                backend, fluid, x, pair_name, (T, P) = args
                results.append(dict(backend=backend, fluid=fluid, x=str(x), T_ref=T, P_ref_bar=P / 1e5,
                                    pair=pair_name, ok=False, err=f"HUNG > {TIMEOUT_S:.0f} s (killed)"))
                print("  hung:", backend, fluid, pair_name, T, P / 1e5, flush=True)
            else:
                still.append((pr, q, args, t0))
        running = still
        time.sleep(0.005)
    return results


cases = []
for backend in ["HEOS", "PR"]:
    for fluid, x in MIXES:
        if backend == "PR" and fluid == "Air":
            continue  # PR has no pseudo-pure air
        for state in STATES:
            for pair_name in ["PT", "DT", "PH", "PS", "DU", "DH"]:
                cases.append((backend, fluid, x, pair_name, state))
print(f"\nRunning {len(cases)} flash cases ...", flush=True)
df = pd.DataFrame(run_all(cases))
df.to_csv(OUT / "01_flashes.csv", index=False)
df["ok"] = df["ok"].fillna(False).astype(bool)

pd.set_option("display.width", 250)
pd.set_option("display.max_rows", 500)
summary = df.pivot_table(index=["backend", "fluid"], columns="pair", values="ok", aggfunc="sum")
print("\nNumber of the 4 test states (of 4) each input pair succeeded:")
print(summary.to_string())

print("\nDistinct error messages:")
for (b, p), g in df[~df.ok].groupby(["backend", "pair"]):
    for msg in g.err.str[:120].unique()[:5]:
        print(f"  [{b} {p}] {msg}")

ok = df[df.ok]
print("\nMedian time per call (us):")
print(ok.groupby(["backend", "pair"]).us_per_call.median().round(1).unstack().to_string())
print("\nMax |T error| (K) of successful round trips:")
print(ok.groupby(["backend", "pair"]).T_err.apply(lambda s: s.abs().max()).unstack().to_string())
