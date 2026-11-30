# LOG

## 2026-11-29 — Phase 0 (recon + THEORY.md)
- Repo initialised (`main`: mission + .gitignore), working on branch `phase-0`.
- Env `fill` created with mamba from conda-forge: python 3.12.16, coolprop 8.0.0, numpy 2.5.5,
  scipy 1.18.1, pandas 3.1.1, matplotlib 3.11.2, plotly 7.2.0, streamlit 1.67.0, pyyaml 6.0.3,
  pytest 9.2.0.
  - `environment.yml` is hand-pinned to these versions (the full `conda env export` has 260
    platform-specific lines, so it is not portable).
  - `requirements.txt` has the same pins for pip. A CoolProp 8.0.0 win_amd64 cp312 wheel
    exists on PyPI (checked with `pip download --platform win_amd64`).
- Recon scripts `recon/01`–`05`; findings in `docs/RECON.md`. Main surprises:
  - HEOS mixture flashes other than PT can hang (26/1512 cases > 20 s) or return silently
    wrong results (O2/CO2 PH, 15 K off, no error).
  - Imposing the gas phase disables the stability test.
  - CoolProp extrapolates silently above Tmax.
  - A PR PH flash clears the imposed phase.
  - Phase envelopes are unreliable (N2/H2 cricondentherm 1024 K; CH4/CO2 fails).
- Strategy adopted: PT/DT calls only, own bracketed inverse solves with residual checks,
  Tc-based two-phase guard plus an unimposed stability check below it. Prototype
  (`recon/03`) matches CoolProp to 1e-9 K and is faster.
- First run of recon/01 hung inside a CoolProp call (unkillable from Python). Rewrote it to
  run each flash in a forked process with a 20 s timeout (`recon/_killable.py`).
- Literature (full texts read via a pypdf install in the session scratchpad, not in the env):
  - Woodfield 2007 (charging correlation Eq. 5) and Woodfield 2008 (h = 500/250/4.5 W/m2K,
    wall properties);
  - ISO 1217:2009 Annex F (20 °C, 100 kPa, 0 RH);
  - CGA S-1.2-1980 §2.10 (free air 14.7 psia, 60 °F);
  - NIST cryogenic cp fits (304 SS 469, 6061-T6 954 J/kgK at 300 K).
  - Could not read: the CGA handbook (70 °F basis, secondary only) and AME 2020 H2-fill paper
    (HTTP 403).
- THEORY.md drafted; six decisions listed in its section 12. **Stopped at GATE 0.**

## 2026-11-29 — Gate 0 approved; Phase 1 (properties + steady-state train)
- Gate 0 decisions (user):
  1. real-gas standard volume;
  2. default reference 21 °C / 1 atm, implemented as the CGA 70 °F = 21.11 °C preset
     (user wrote "21C"; flagged as an interpretation);
  3. work-weighted stage average for train isentropic efficiency;
  4. 3,500 psig = 242.33 bar a;
  5. assumed defaults accepted;
  6. equal ratios during a fill.
- Test 6 candidate found and read: Johnson et al. 2015 (Sandia, IJHE 40), accepted manuscript on
  OSTI. Five measured H2 fills to 13.79 MPa in a 36.9 L Type IV tank (RECON §9). Lugo-Méndez
  2021 read via PMC; it supports equal ratios with equal fractional cooler drops.
- `phase-0` merged to `main`; branch `phase-1`.
- New code:
  - `src/compfill/props.py`: Fluid, IdealGas, solve_T, phase checks;
  - `units.py`;
  - `train.py`;
  - `plotstyle.py`;
  - installed editable in env `fill` (`pip install -e . --no-deps`).
- Refinements vs THEORY draft (THEORY updated, marked "Changed in Phase 1"):
  - Polytropic stage: integrate dh/dlnP = P/(ρ η_p) with solve_ivp instead of the stepwise
    method. Same definition, exact to tolerance.
  - Residual check in kelvin-equivalent (|Δh|/cp etc. < 1e-6 K) instead of a relative residual,
    which depends on the arbitrary zero of h.
  - R and Z from the EOS's own gas constant, not CODATA. N2's EOS uses 8.31451, so CODATA made
    Z − 1 wrong by +6e-6 at 1 kPa; this was caught by test 4's Z ∝ P check.
  - States keep their exact inputs (CoolProp returned P off by 2.6e-9 after its density
    iteration; caught by the train bookkeeping test).
  - The bracket search tolerates invalid trial states (a gas-imposed DT at a dense CO2/N2
    density returned P = 1.2e6 bar). Trial points step back toward valid T; an invalid guess
    is replaced by the nearest valid T.
- Test fixes that were my errors, not weakened tests:
  - O2 Tc is 154.599 K (I had typed 154.581);
  - two unit tests still used CODATA R;
  - my CO2 condensation case never reached Psat (12 bar interstage), now ratio 60 → 60.2 bar
    at 20 °C;
  - the (ρ,u) round trip now starts from a DT state (the PT state carried CoolProp's own
    2.6e-7 K density-iteration error).
- Tests: 46 pass (`python -m pytest -q`, 2.7 s), including MISSION verification 1 (a, b, c),
  2 (N = 2..6) and 4. Plots in `reports/verification/`.
- Gate 1 study `studies/gate1_air_sweep/`:
  - auto mode picks N = 7 (150 °C limit binds; r ≤ 4 alone would allow 4);
  - 0.231 kWh/kg electric at η_s 0.75;
  - optimal ratios save only 0.07 %;
  - η_s sensitivity: N = 6 for η_s ≥ 0.80.
  - **Stopped at GATE 1.**
