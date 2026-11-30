# MISSION: compfill — multistage compression and high-pressure tank fill simulator

## 0. How to work
- This file is the source of truth; re-read it each session. Keep docs/LOG.md (dated notes) and docs/STATUS.md (current phase, next step).
- I will not write the code, but I must understand it. Explain every modeling choice in plain language, map every equation to the function that implements it, and prefer readable code over clever code.
- Items marked UNVERIFIED must be checked before you build on them; record findings in docs/RECON.md.
- Stop at every GATE and wait for my approval. If blocked, ask; never change the physics to get unblocked.

## 1. Goal
A general, reusable tool that answers: "To get gas of composition X from inlet conditions to pressure P in a tank of volume V at flow F, how many compressor stages do I need, how much work and cooling does it take, how hot does everything get, how long does it take, and how much gas do I actually end up with after it cools?"
Interfaces: a Python package, a CLI driven by YAML case files, and a Streamlit app with knobs and plots.

## 2. Environment
- WSL2 Ubuntu 24.04, home PC. Create conda env `fill` (python 3.12) with coolprop, numpy, scipy, pandas, matplotlib, plotly, streamlit, pyyaml, pytest. Export environment.yml AND requirements.txt (so it also runs with a plain pip venv on Windows).
- Git: branch-based work, small commits. Remote git@github.com:L-u-k-e-Walker/compfill.git (private). Push only when I say.
- Write only inside ~/projects/compfill. Public property data and generic physics only; no proprietary equipment data.

## 3. Physics scope (write THEORY.md for all of this first)
### 3.1 Properties
- Real-gas properties from CoolProp. Default backend HEOS; option for Peng-Robinson ("PR") for mixtures where HEOS fails. Gases: pure N2, O2, Ar, CO2, H2, CH4, He, air (as pseudo-pure and as N2/O2/Ar mixture), and user mixtures by mole fraction.
- UNVERIFIED: which binary mixtures HEOS supports, how it behaves near phase boundaries (CO2!), and how CoolProp handles failed flashes. Detect two-phase or failed states and stop with a clear message; never silently continue.
- Ideal-gas mode (constant cp, k) as a switch, used for verification and to show the size of real-gas effects.

### 3.2 Compressor train (steady state at given suction and discharge pressure)
- N stages. Default: equal pressure ratio per stage, r = (P_out/P_in)^(1/N). Option to specify ratios manually.
- Per stage: real-gas isentropic step h2s = h(P2, s1); actual h2 = h1 + (h2s - h1)/eta_s. Option for polytropic efficiency instead (document the conversion).
- Shaft power per stage = m_dot (h2 - h1); electric power = shaft / (eta_mech x eta_motor).
- Intercooler after each stage (and an aftercooler) to a set outlet temperature with a set pressure drop; report heat duty.
- Discharge temperature limit (knob, e.g. 150 C): flag violations and offer an auto mode that picks the minimum number of stages that respects the limit and a max ratio per stage.
- Reference: isothermal reversible work at suction temperature (real-gas) -> overall isothermal efficiency = W_isothermal / W_actual. Also report the isentropic efficiency of the whole train.

### 3.3 Tank fill (transient)
- Rigid tank, volume V, initial P and T. Control-volume mass and energy balances:
  dm/dt = m_dot_in;  d(m u)/dt = m_dot_in h_in + Q_wall.
- Lumped wall: mass, cp, inner and outer heat transfer coefficients (knobs; give defaults with a cited source or state they are assumed). Ambient temperature knob. Adiabatic switch.
- Mode A, compressor fill: constant inlet flow (mass or standard volumetric). Discharge pressure tracks tank pressure, so stage ratios, discharge temperatures and power change during the fill; recompute the train every timestep. Gas enters at aftercooler outlet conditions.
- Mode B, cascade/source fill: from a large reservoir at fixed P and T through a valve (isenthalpic), with a flow set by a simple orifice equation or a fixed flow. This shows classic hot-fill heating with no compressor.
- Stop at target pressure. Then a settle phase at constant mass: gas cools toward ambient through the wall; report settled pressure.
- Overfill solver: what end-of-fill pressure gives the target pressure after settling?

### 3.4 Standard flow units
- SLPM / SCFM are ambiguous. Make the standard reference conditions an explicit input (default stated in output, e.g. 0 C and 1 atm vs 21.1 C and 1 atm) and show the mass flow they imply.

## 4. Key outputs (every run)
- Fill time; final mass (kg and standard volume); end-of-fill and settled pressure and temperature; compressibility Z at end.
- Per stage: ratio, suction/discharge T and P, isentropic and actual work, power, intercooler duty; max discharge T vs limit.
- Totals: compressor shaft and electric energy (kWh), specific energy (kWh/kg and kWh per standard m3), total heat rejected in coolers, heat into tank wall and to ambient.
- Efficiencies: per-stage isentropic, train isentropic, overall isothermal, mechanical/motor.
- Energy balance closure: electric in = enthalpy rise of stored gas + heats out + losses, to < 0.5%; report the residual.
- Plots: P, T, m and power vs time; per-stage bars (work, duty, discharge T); a P-h or T-s diagram of the train; a Sankey diagram of work and heat flows; stage-count sweep (energy and max discharge T vs N).

## 5. Knobs (YAML and app)
Gas composition, inlet P and T, flow (mass or standard volumetric with reference conditions), target pressure, number of stages or auto, stage ratios, eta_s or eta_poly, eta_mech, eta_motor, intercooler outlet T and pressure drop, discharge T limit, tank volume, initial P and T, wall mass/cp/h_in/h_out, ambient T, fill mode, property backend (HEOS / PR / ideal), timestep or solver tolerance, units (SI, bar, psig, C, F).

## 6. Verification (all automated tests, with plots in reports/verification/)
- Ideal-gas single-stage isentropic: T2 = T1 r^((k-1)/k) and analytic work.
- Ideal gas, N stages with perfect intercooling: equal ratios minimize total work (check numerically with an optimizer).
- Adiabatic fill of an evacuated tank from a constant-enthalpy ideal-gas source: T_final = k T_in.
- Real gas reduces to ideal gas at low pressure.
- Energy and mass conservation in every run; HEOS vs PR agreement reported for air and N2 up to the target pressure.
- Compare one real-gas case against an independent published or textbook example if you can find one (cite it).

## 7. Phases and gates
- Phase 0: recon (CoolProp mixture and failure behavior, standard-condition conventions, heat transfer defaults with sources). Write THEORY.md: every equation, symbol with units, assumption and limitation, and how each maps to a planned module. GATE 0: I read and approve THEORY.md before any code.
- Phase 1: properties + compressor train (steady state) + verification tests 1, 2, 4. GATE 1: show the stage-count sweep for air from 1 atm, 20 C to 241 bar (3,500 psig) at a nominal flow.
- Phase 2: tank fill modes A and B, settle phase, overfill solver, tests 3 and 5. GATE 2: show one full fill with all key outputs.
- Phase 3: CLI + YAML case files (include examples: air, N2, a N2/O2 mixture, CO2 below its critical issues, H2) and the Streamlit app with knobs, plots and Sankey. GATE 3.
- Phase 4: docs. README (install, usage, examples), a "how it works" walkthrough mapping equations to code, and a "what changes when" table: for each knob, predicted direction of change in work, temperatures and fill time, each confirmed by a test or sweep.
- Phase 5 (optional, ask first): reciprocating-compressor flow model (volumetric efficiency from clearance volume, so flow falls as ratio rises) and a motor/inverter part-load efficiency curve.

## 8. Rules
- No invented property data, correlations or citations. Defaults without a source are labeled "assumed".
- Tests pass before every gate; never weaken a test to pass.
- State limits prominently: lumped tank and wall (no temperature gradients), quasi-steady compressor, no valve or line dynamics. This is an estimation and learning tool, not for pressure-vessel or safety-critical design.