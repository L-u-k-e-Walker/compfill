# RECON — Phase 0 findings

Date: 2026-11-29. CoolProp **8.0.0** (git 2644461b), Python 3.12.16, env `fill`.
Every claim below comes from a script in `recon/` (raw output in `recon/out/`) or
from a source quoted below. MISSION.md marks three items UNVERIFIED (mixtures,
phase boundaries, failed flashes); sections 1–4 resolve them.

| Script | What it checks | Output |
|---|---|---|
| `recon/01_fluids_and_pairs.py` | fluids, EOS references, flash matrix (6 input pairs x 4 states x 31 fluids/mixtures x HEOS/PR), timings | `out/01_log.txt`, `01_flashes.csv`, `01_pairs.csv` |
| `recon/02_phase_failure_speed.py` | binary parameters, imposing the phase, two-phase detection, silent errors, range limits, PR, air representations | `out/02_log.txt` |
| `recon/03_solver_prototype.py` | the planned property strategy vs CoolProp's own flashes | `out/03_log.txt`, `03_solver.csv` |
| `recon/04_followups.py` | imposed-phase side effects, PR pure fluids, dense CO2 mixtures, N2/H2 envelope | `out/04_log.txt` |
| `recon/05_transport.py` | viscosity and thermal conductivity availability | `out/05_log.txt` |
| `recon/_killable.py` | runs a CoolProp call in a forked process with a timeout (some calls hang) | — |

## 1. Fluids and mixtures (UNVERIFIED item 1: resolved)

**Pure fluids** (HEOS = CoolProp's multiparameter Helmholtz equations of state):

| Gas | CoolProp name | EOS reference (CoolProp BibTeX key) | Tc / K | pc / bar | T range / K | pmax / bar |
|---|---|---|---|---|---|---|
| N2 | Nitrogen | Span-JPCRD-2000 | 126.19 | 33.96 | 63.15–2000 | 22000 |
| O2 | Oxygen | Schmidt-FPE-1985, Stewart-JPCRD-1991 | 154.60 | 50.46 | 54.36–2000 | 800 |
| Ar | Argon | Tegeler-JPCRD-1999 | 150.69 | 48.63 | 83.81–2000 | 10000 |
| CO2 | CarbonDioxide | Span-JPCRD-1996 | 304.13 | 73.77 | 216.59–2000 | 8000 |
| H2 | Hydrogen (normal) | Leachman-JPCRD-2009 | 33.14 | 12.96 | 13.96–1000 | 20000 |
| CH4 | Methane | Setzmann-JPCRD-1991 | 190.56 | 45.99 | 90.69–625 | 10000 |
| He | Helium | OrtizVega-JPCRD-2019 | 5.20 | 2.28 | 2.18–2000 | 10000 |
| air | Air (pseudo-pure) | Lemmon-JPCRD-2000 | 132.53 | 37.86 | 59.75–2000 | 20000 |

**Binary mixtures.** All 21 pairs of the 7 gases have fitted binary interaction
parameters in CoolProp's library. No pair needs estimated parameters.

| Source | Pairs |
|---|---|
| Gernert-Thesis-2013 | N2–O2, N2–Ar, N2–CO2, O2–Ar, O2–CO2, Ar–CO2 |
| Kunz-JCED-2012 (GERG-2008) | N2–H2, N2–CH4, N2–He, O2–H2, O2–CH4, O2–He, Ar–H2, Ar–CH4, CO2–H2, CO2–CH4, CO2–He, H2–CH4, H2–He, CH4–He |
| Tkaczuk-JPCRD-2020 | Ar–He |

Gotcha: `get_mixture_binary_pair_data(CAS1, CAS2, ...)` is order-sensitive and raises
for the "wrong" order. Try both orders.

**Air as pseudo-pure vs N2/O2/Ar mixture** (x = 0.7812/0.2096/0.0092, the Lemmon 2000
composition), from `02_log.txt` section H:

| State | Z pseudo-pure | Z mixture (HEOS) | Z mixture (PR) | h−h0 pseudo / mix / PR (kJ/kg) |
|---|---|---|---|---|
| 20 °C, 1 atm | 0.99962 | 0.99965 | 0.99938 | 0 / 0 / 0 |
| 20 °C, 241 bar | 1.05426 | 1.05556 | 1.02454 | −40.43 / −40.50 / −44.28 |
| 150 °C, 241 bar | 1.10400 | 1.10522 | 1.07973 | 117.36 / 117.27 / 114.16 |
| −40 °C, 241 bar | 0.97891 | 0.97997 | 0.94643 | −126.05 / −126.07 / −129.26 |
| 20 °C, 700 bar | 1.55569 | 1.55647 | 1.42537 | −39.79 / −40.10 / −49.43 |

- Pseudo-pure and HEOS mixture agree within 0.13 % in Z and 0.3 kJ/kg in h up to 700 bar.
- PR is 2.8 % low in Z at 241 bar and 8 % low at 700 bar, so PR stores about 3 % more
  mass at 241 bar. This is the size of the "HEOS vs PR" gap the tool will report.
- The molar masses differ slightly: pseudo-pure 28.9655 g/mol vs mixture 28.9586 g/mol (0.024 %).
  This is noted, not explained; it matters only for standard volume at the 0.02 % level.

## 2. Phase boundaries (UNVERIFIED item 2: resolved)

**Pure fluids:** CoolProp's PT flash reports the phase reliably (`AbstractState.phase()`).
- Pure CO2 at 20 °C reads gas at 57.233 bar, liquid at 57.348 bar (Psat = 57.291 bar) and
  `supercritical_liquid` at 80 bar.
- DT and DU inputs inside the dome return `twophase` with the right quality (Q = 0.201 test).

**Mixtures:** the unimposed PT flash in CoolProp 8 runs a stability test and finds
two-phase states:
- CH4/CO2 50/50 at 220 K, 20 bar: two-phase, Q = 0.742
- CO2/N2 90/10 at 270 K, 40 bar: two-phase, Q = 0.696
- CO2/N2 50/50 at 250 K, 50 bar: two-phase

It is slow, though: 7–180 ms per call (`04_log.txt` e).

Mixture phase labels are density-based. Dense single-phase CO2/N2 at 350 K, 241 bar is
labelled "liquid". Only "twophase" means two phases.

Traps found:
1. **Imposing the phase disables the stability test.** With the gas phase imposed, DT inside the
   CO2/N2 dome returned P = 45.8 bar labelled "gas". The real state is two-phase at 40 bar.
   No error was raised.
2. **Phase envelopes are not trustworthy as a guard.**
   - CO2/N2 90/10 and air traced plausibly (cricondentherm 296.4 K and 132.9 K).
   - CH4/CO2 80/20 failed ("matrix is singular").
   - N2/H2 50/50 gave a cricondentherm of 1024 K. That is impossible: unimposed PT says gas at
     500 K, 50 bar and at 900 K, 300 bar.
3. **CoolProp extrapolates silently above Tmax.** Methane at 1500 K (Tmax 625 K) and H2 at
   1100 K (Tmax 1000 K) return numbers without error, through both `AbstractState` and
   `PropsSI`. Pressures above the melting curve do raise. Range checks must be done in
   compfill.

## 3. Failed flashes (UNVERIFIED item 3: resolved)

1. **Errors are Python `ValueError`s** with a C++ message, from both `AbstractState.update` and
   `PropsSI`. No NaN returns were seen.
2. **Some calls hang** (> 20 s, killed; 26 of 1512 cases): HEOS mixture flashes with CO2, with
   DU, DH, PH, PS and even DT inputs, mostly near or inside the two-phase region.
   - Example: CO2/CH4 DU took 3.7 s at a plain gas state (350 K, 100 bar).
   - They cannot be interrupted from Python (the C++ loop holds the process).
   - The unimposed PT flash never hung in these tests.
3. **Silent wrong answers happen.**
   - HEOS O2/CO2 50/50 PH flash at a two-phase state (250 K, 50 bar) returned T = 235.29 K,
     "gas", with no error. The truth is 250 K, two-phase.
   - Recomputing h at the returned (P, T) gives 8286 J/mol vs the 11394 target, so a
     **residual check catches it.**
4. **PR (Peng-Robinson) quirks.**
   - Pure fluids above Tc at moderate-to-high pressure raise "Cubic has three roots, but phase
     not imposed" unless the gas phase is imposed. With `iphase_gas` (or `supercritical_gas`)
     imposed they work; `iphase_supercritical` is rejected.
   - A PR PH flash, **even a successful one, clears the imposed phase**, so every later PT call
     on that object fails. HEOS mixtures did not show this.
   - PR uses the default kij = 0 for all pairs (no library values).
   - PR h and s use a different reference state from HEOS: s differs by about 20 J/(mol K) at
     1 atm, h by about 1.5 J/mol. Never mix backends inside one calculation.
   - PR has no viscosity or conductivity models.
5. **Imposed phase near dense states.** For CO2/N2 90/10 at 241 bar, the gas-imposed PT works
   at the exact state but fails at nearby temperatures ("molar density ... below the minimum").
   The unimposed call succeeds. Same at 300 K, 200 bar in `05_log.txt`.

## 4. Speed (per call, median; `01_log.txt`, `02_log.txt` B, `03_log.txt`)

| Call | pure HEOS | HEOS mixture, unimposed | HEOS mixture, gas imposed | PR mixture, imposed |
|---|---|---|---|---|
| PT | 3–11 µs | 2–9 ms | 19–37 µs | < 1 µs |
| DT | ~1 µs | 2–6 ms | 1–3 µs | < 1 µs |
| CoolProp PS / PH flash | 30–80 µs | 23–150 ms | 0.7–1.2 ms | 0.15 ms |
| CoolProp DU flash | 8 µs–1.8 ms | 1.7 ms–3.7 s | 1.7–6 ms | 0.17 ms |
| **our bracketed T-solve on PT/DT** | 0.01–0.15 ms | — | 0.2–0.5 ms | 0.02 ms |

Our solver matched CoolProp's answers to |ΔT| < 1e-9 K wherever both succeeded.
`03_log.txt` has the full table.

## 5. Property strategy adopted for THEORY.md (follows from 1–4)

1. Call only the direct inputs PT and DT. Get T from (P,h), (P,s) or (ρ,u) with our own
   bracketed Brent solve. In one phase h(T)|P, s(T)|P and u(T)|ρ are strictly increasing,
   so the root is unique.
2. Mixtures and PR: impose the gas phase for speed, **re-imposed before every call**.
   - If a gas-imposed HEOS call raises, retry that call unimposed (slow but robust).
   - Brackets expand outward from a local guess, not across the whole validity window.
     A full-window bracket hits spurious gas roots at cold, dense states.
3. Residual check after every solve: recompute the target property at the found T.
4. Two-phase guard:
   - Pure fluids: CoolProp's phase.
   - Mixtures above T_guard = max(component Tc) + 10 K: treated as single phase.
   - Mixtures below T_guard: the unimposed HEOS PT flash with its stability test confirms
     every reported state.
   - Two-phase → stop with a message.
   - Phase envelopes are used only for plots.
5. Validity window: stop when T or P leaves [max Tmin_i, min Tmax_i] x (0, min pmax_i].
6. CoolProp's own PH/PS/DU/DH flashes are never used in the simulator (hangs, silent errors,
   PR side effect). They stay available in recon only.

## 6. Standard reference conditions (MISSION 3.4)

Primary sources read in full text:

| Convention | T | P | Source (read) |
|---|---|---|---|
| ISO 1217:2009 (displacement compressors) Annex F "Reference conditions" | 20 °C | 100 kPa (1 bar) | ISO 1217:2009(E) Annex F (informative): "Inlet air pressure 100 kPa [1 bar]; Inlet air temperature 20 °C; Relative water vapour pressure 0; Cooling water temperature 20 °C". Public copy: law.resource.org/pub/us/cfr/ibr/inc/iso/iso.1217.2009.pdf |
| ISO 1217:2009 §3.4.2 / 3.4.3 definitions | — | — | "free air: air at the ambient conditions of the compressor, but unaffected by it"; "standard volume flow rate: actual volume flow rate of compressed gas as delivered at the standard discharge point but referred to standard inlet conditions (for temperature, pressure and inlet gas composition)" |
| CGA S-1.2-1980 §2.10 (relief devices) "Free Air" | 60 °F (15.6 °C) | 14.7 psia | law.resource.org/pub/us/cfr/ibr/003/cga.s-1.2.1980.pdf |

Secondary only (from Wikipedia's "Standard temperature and pressure" and "Standard cubic foot" articles; primary texts not read):

| Convention | T | P | Note |
|---|---|---|---|
| DIN 1343 "normal" (Nm3) | 0 °C | 101.325 kPa | |
| IUPAC STP since 1982 | 0 °C | 100 kPa | old IUPAC: 0 °C, 101.325 kPa |
| NIST "NTP" | 20 °C | 101.325 kPa | |
| ISO 13443 (natural gas) | 15 °C | 101.325 kPa | |
| US industrial gases (CGA *Handbook of Compressed Gases*, 3rd ed., pp. 12–13, as cited by Wikipedia) | 70 °F (21.1 °C) | 14.696 psia | the mission's "21.1 C and 1 atm" |
| US natural gas | 60 °F | 14.73 psia (or 14.696) | |

The conventions differ by up to 8 % in implied mass flow (0 °C vs 21.1 °C alone is 7.7 %).
So the reference T and P must always be input explicitly and printed.

Open question for the user: should the standard volume use the real-gas density at the
reference state, or the ideal-gas molar volume?
- For air the two differ by 0.04 % (Z = 0.9996).
- For CO2 they differ by about 0.6 %.

## 7. Heat transfer and wall defaults

**Woodfield, Monde, Mitsutake (2007)**, *J. Thermal Science and Technology* 2(2) 180–191,
doi:10.1299/jtst.2.180 (free access; read in full).
- Setup: 1.4 L stainless vessel (D = 93.7 mm, H = 212.7 mm, ~30 mm wall), inlet hole
  d = 10 mm at the top, filled with H2, N2 and Ar to about 10 MPa.
- Measured charging h: "values range from less than 100 W/m2K to around 450 W/m2K"
  for the case shown.
- Charging correlation, Eq. (5): **Nu_H = 0.56 Re_d^0.67 + 0.104 Ra_H^0.352**, properties at
  the bulk gas temperature, where
  - Nu_H = hH/λ
  - Re_d = 4 ṁ / (π d μ)
  - Ra_H = g β (T_b − T_ss) c_p ρ² H³ / (μ λ)
- Validity, Eq. (6): 3e5 < Ra_H < 4.2e11 and 270 < Re_d < 1.2e5. Vertical cylinder, top
  inlet, H/D = 2.8, D/d = 7.5.
- Discharging / natural convection, Eq. (7) (Daney 1976): Nu_H = 0.104 Ra_H^0.352.

**Woodfield, Monde, Takano (2008)**, *J. Thermal Science and Technology* 3(2) 241–253,
doi:10.1299/jtst.3.241 (read in full).
- Tanks: Type-3 tanks (Al-alloy liner + CFRP) of 205, 130 and 39 L, filled with H2 to
  35 and 70 MPa in 5–20 min.
- Abstract: "Values of 500 W/(m2K) during filling, 250 W/(m2K) after filling for the inside
  wall and 4.5 W/(m2K) for the outside tank wall are tentatively assumed based on results
  from a previous study on a smaller vessel."
- Table 1 (vessel A): 0.205 m3, inner area 2.33 m2, FRP 17 mm, liner 4.25 mm.
- Table 2: FRP k = 0.55 W/(m K), α = 0.45e-6 m2/s, ρ = 1530 kg/m3; Al alloy k = 180,
  α = 74.4e-6, ρ = 2700.
- Implied cp = k/(ρα): **Al alloy 896 J/(kg K), FRP 799 J/(kg K)** (derived here).
- Measured temperatures are given only as plots, so this is not usable as a numeric validation case.

**NIST cryogenic material properties** (trc.nist.gov/cryogenics/materials), cp fits
log10 cp = Σ a_i (log10 T)^i, data range 4–300 K, fit error 5 %, evaluated here.
- 304 stainless: **cp(300 K) = 469 J/(kg K)** (458 at 250 K).
- 6061-T6 aluminium: **cp(300 K) = 954 J/(kg K)** (895 at 250 K).
- No NIST fit exists for Cr-Mo cylinder steels (4130/4340 are not on the index).
- Above 300 K the fits are extrapolated.

Not found: an open source for typical wall *masses* of commercial cylinders. Any default
mass is therefore labelled "assumed".

## 8. Transport properties (needed only for the optional correlation)

- HEOS gives viscosity and conductivity for all 7 pure gases, air, and the tested mixtures
  (air N2/O2/Ar, CO2/N2, N2/H2, CH4/H2).
- PR gives none. The correlation option will take transport properties from HEOS even when
  PR is the thermodynamic backend, and will say so.
- CoolProp's mixture transport model was not checked against data (not needed for Phase 1).

## 9. Independent published real-gas example (verification test 6)

**Chosen candidate (2026-11-29): Johnson, Bozinoski, Ye, Sartor, Zheng, Yang (2015),
"Thermal model development and validation for rapid filling of high pressure hydrogen
tanks", Int. J. Hydrogen Energy 40, doi:10.1016/j.ijhydene.2015.05.157.**
- Report SAND-2015-2535J. The accepted manuscript is open at osti.gov/servlets/purl/1235303;
  read in full.

Setup (Sandia measurements):
- 36.9 L Type IV tank: 3.8 mm HDPE liner, 23.5 mm CFRP wrap, length 905 mm, diameter 319 mm.
- Room held at 23 °C.
- Linear pressure ramps; mass flow measured with a Coriolis meter.

Table 1 (fill conditions) and Table 2 (results):

| Case | P0 MPa | P_final MPa | fill time s | T0 °C | avg inlet T °C | initial mass g | filled mass g | total mass g | max gas T °C |
|---|---|---|---|---|---|---|---|---|---|
| 1 | 0.14 | 13.79 | 45 | 23.5 | 23.4 | 5.5 | 307.2 | 312.7 | 87 |
| 2 | 0.17 | 13.79 | 90 | 23.2 | 24.9 | 5.3 | 324.7 | 330.0 | 72 |
| 3 | 0.14 | 13.79 | 90 (three steps) | 24.8 | 28.8 | 5.2 | 323.5 | 328.7 | 77 |
| 4 | 2.02 | 13.79 | 90 | 24.9 | 20.5 | 59.8 | 276.1 | 335.9 | 65 |
| 5 | 4.99 | 13.79 | 90 | 27.9 | 20.3 | 143.0 | 196.8 | 339.8 | 60 |

- Their 1-D model fitted the convection constants: Nu_forced = 0.6 Re^0.632, Nu_free = 0.3 Ra^(1/3),
  combined as (h_f^4 + h_n^4)^(1/4).
- **Wall material properties are not given.** A lumped-wall run therefore needs an assumed
  liner/CFRP heat capacity; the test will bracket the measurement between the adiabatic result
  and the lumped-wall result.

How it maps to compfill:
- Inlet gas at measured T and tank pressure is exactly mode A's
  $h_{in} = h(P, T_{ac})$, with $T_{ac}$ = avg inlet T and mass flow = filled mass / fill time.
- Checks planned:
  - (a) the initial masses vs EOS. A hand ideal-gas estimate matches Cases 4–5 within about 1 %;
    Case 1 does not (4.2 g estimated vs 5.5 g reported), to be examined;
  - (b) end-of-fill T from EOS at (total mass / V, 13.79 MPa) vs measured max gas T;
  - (c) a full fill run, adiabatic and with a lumped wall, compared with the measured max T.

Other leads:
- An open-access real-gas adiabatic H2 fill paper (Advances in Mechanical Engineering 2020,
  doi:10.1177/1687814020971920) returned HTTP 403 to automated fetches. The user may fetch it.
- Monde, Mitsutake, Woodfield, Maruyama (2007), "Characteristics of heat transfer and
  temperature rise of hydrogen during rapid hydrogen filling at high pressure", Heat Transfer –
  Asian Research 36, 13–27 (cited as ref. 5 in Woodfield 2007). It uses a stainless vessel with a
  simple thermodynamic model, which suits a lumped wall. Not read; DOI not found.
- Woodfield 2008 has measured gas temperatures only as plots.
- Lugo-Méndez, Lopez-Arenas, Torres-Aldaco, Torres-González, Sales-Cruz, Lugo-Leyte (2021),
  "Interstage Pressures of a Multistage Compressor with Intercooling", Entropy 23(3) 351,
  doi:10.3390/e23030351 (PMC7999236, CC BY). Read via PMC; equations were partly garbled in
  extraction.
  - Ideal gas with constant c_p; stage efficiencies may differ.
  - Its Eq. (7), with equal efficiencies, equal suction temperatures and equal fractional
    intercooler drops, gives equal stage ratios. This supports THEORY 4.1.
  - Its no-loss result (Eq. 11) is the geometric mean of the pressures.
  - Its field case (two-stage natural-gas compressor vs Aspen-Hysys PR) lacks efficiencies and
    pressure-drop values, so it cannot serve as a check.
