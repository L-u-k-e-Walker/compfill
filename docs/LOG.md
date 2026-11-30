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

## 2026-11-29 — Gate 1 approved; Phase 2 (tank fill, settle, overfill, tests 3/5/6)
- User approved Gate 1 and confirmed 21.11 °C. `phase-1` merged to `main`; branch `phase-2`.
- New modules:
  - `heat.py`: constant h (Woodfield 2008); Woodfield 2007 Eq. 5 correlation; Daney Eq. 7;
  - `tank.py`: geometry, wall layers with cited c_p presets, Biot check;
  - `orifice.py`: real-gas isentropic nozzle, choked P* by bounded search;
  - `fill.py`:
    - supplies: CompressorSupply (A), ReservoirSupply (B), TemperatureSupply (new);
    - ODE with 15 variables;
    - stop on pressure or mass, settle phase, overfill;
  - `balance.py`: closure, Sankey flows;
  - `report.py`: tables, history, stages, T–s and Sankey figures;
  - `data_johnson2015.py`.
- Changes vs THEORY, all marked in THEORY:
  - **Density polish after PT calls.** CoolProp's PR density was off by up to 1.6e-5 in
    pressure near the one/three-root boundary of the cubic (N2 at 47 bar, 356 K). That gave
    2e-3 K of noise in s and tripped the residual check. Two Newton steps with the direct DT
    call fix it. A first attempt did nothing, because CoolProp reports the input P after a PT
    call; P(ρ,T) is now re-evaluated first.
  - **Residual limit 1e-3 K (was 1e-6 K).** PR round-off is up to about 2e-5 K-equivalent even
    after the polish (measured); the smallest silent error is 15 K.
  - **Saturation-line PT error → PhaseError** with a clear message (CO2 supply at exactly Psat).
  - **TemperatureSupply mode** (gas at given T and tank pressure) for test 6.
  - **Mode-B residual scale** gets the flow work m_in P/ρ; the planned scale is zero for an
    adiabatic mode-B fill.
  - **Isentropic-work accumulator** for the fill-averaged train isentropic efficiency.
- Tests: 60 pass in 20 s.
  - Test 3: T_end matches the exact mass/energy formula to 1e-7 and reaches kT_in within 1e-5
    at m0/m = 1e-6.
  - Test 3b: ideal choked orifice to 1e-9.
  - Test 5: closure ~1e-15 in every run, overfill settles to target. HEOS vs PR fill: PR
    stores 2.7 % (air) / 3.2 % (N2) more mass.
  - Test 6 (Johnson 2015):
    - (a) EOS initial mass within 0.2 % / 0.7 % for cases 4 / 5. Cases 1 and 3 are 19–23 %
      off; reported only (a few grams at 0.14 MPa).
    - (b) EOS end temperature from measured mass at 13.79 MPa is −0.7 to +8.3 K from the
      measured max.
    - (c) adiabatic 96–154 °C, wall at 23 °C with h = 500 gives 31–45 °C, measured 60–87 °C.
      An effective h of 73–103 W/m²K fits each case.
    - The case-4 bracket assertion was written after seeing these results; it is a regression
      check, stated as such in the test.
- Gate 2 study `studies/gate2_air_fill/`: air, 50 L steel cylinder, 300 SLPM, 7 stages.
  - 33.1 min to 242.33 bar, gas peaks at 53.9 °C, settles to 207.7 bar.
  - Overfill: 288.9 bar end-of-fill.
  - 0.181 kWh/kg.
  - **Stopped at GATE 2.**

## 2026-11-29 — Gate 2 approved; Phase 3 (CLI, YAML cases, Streamlit app)
- `phase-2` merged to `main`; branch `phase-3`.
- New modules:
  - `case.py`: YAML → Case. Every dimensional input needs a unit; a bare number for a pressure
    is an error, not a guess. DEFAULTS carry their sources and every input is logged with its
    source.
  - `runner.py`: run, summary, Markdown report, write outputs.
  - `cli.py`: `compfill run | validate | sweep | examples | app`. Console entry point added
    to pyproject.
  - `plots.py`: plotly figures, including a three-level Sankey built on the identity
    E_shaft = Q_ic + Q_ac − Q_aw + ΔU_wall + S.
  - `report.py`: output units (psig, °F, ...); stage and T–s plots now take a train result,
    so steady-state runs get them too.
- App `app/streamlit_app.py`:
  - widget keys include example and unit, so switching either gives correctly converted
    defaults;
  - runs cached by case JSON (cache_resource; results hold CoolProp objects that cannot be
    pickled);
  - YAML download of the current case.
  - Tested headlessly with streamlit AppTest (all examples; unit switch gives the same
    result; the CO2 stop is shown as a message). The real server started and answered
    health 200.
- Examples, each in its own folder with outputs:
  - `air_3500psig` (overfill, psig);
  - `air_train_sweep`;
  - `n2_cascade` (mode B orifice);
  - `nitrox32_scuba` (N2/O2 mixture);
  - `co2_gas_fill`;
  - `co2_condenses` (expected stop);
  - `h2_350bar` (Type 3, wall masses derived from Woodfield 2008 vessel A).
- Surprise: my first `co2_condenses` (65 bar end-of-fill) did NOT condense. Its density is
  174 kg/m³ against 194 kg/m³ for saturated vapour at 20 °C, so it settles to 55.2 bar as gas.
  The code was right and my expectation wrong. Retargeted to 75 bar, which stops in the settle
  phase at 61.4 bar / 23 °C. The example comment explains the density criterion.
- Fixed: the isothermal-reference warning no longer says "stops here" (nothing stops); phase
  stops name the phase (fill/settle).
- Mistake: an inline `pkill -f` whose pattern was in the same shell command killed its own
  shell, breaking the CLAUDE.md rule. The server was stopped afterwards by PID.
- Tests: 77 pass (~30 s): case parsing, every example builds, CLI outputs and clean error
  exit, sweep, YAML reproduces the Gate 2 overfill (288.86 bar), app tests.
- **Stopped at GATE 3.**
