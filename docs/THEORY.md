# THEORY — compfill

Status: **approved at GATE 0** (2026-11-29; decisions in section 12). Every equation here gets a
planned function name (section 11), and the tests in section 10 check them.
Evidence for the property choices is in `docs/RECON.md`.

---

## 0. What this tool is, and its limits (read first)

compfill estimates what it takes to compress a gas and fill a rigid tank:
- stages, work, cooling and temperatures,
- fill time,
- how much gas is left once it cools.

It is an **estimation and learning tool. It is not for pressure-vessel or safety-critical design.**

The model's built-in simplifications:

| Simplification | What it means in practice |
|---|---|
| **Lumped tank gas** | One temperature and one pressure for all the gas in the tank: no hot and cold zones, no stratification, no inlet jet. Real peak local temperatures are higher than the mean the tool reports. |
| **Lumped wall** | The wall is one temperature node: no gradient through the thickness. Thick or low-conductivity walls (composite) heat faster at the inner surface than the tool predicts. |
| **Quasi-steady compressor** | At each instant the compressor is in steady state at the current tank pressure. No cylinder dynamics, pulsation or start-up. |
| **No valve or line dynamics** | Pipes, valves and coolers hold no gas and take no time. A cooler pressure drop is a fixed fraction. Kinetic and potential energy of the gas are neglected. |
| **Dry, single-phase gas** | No water vapour, no condensate knock-out. If any state becomes two-phase (e.g. CO2), the run **stops** with a message. |
| **Constant heat transfer coefficients by default** | Values are cited (section 7.4), but they were measured for hydrogen in particular vessels. |

---

## 1. Symbols and units

SI internally: Pa, K, kg, s, J, W. Conversion to and from the user's units happens only at the
input/output edge (section 3).

| Symbol | Meaning | Unit |
|---|---|---|
| $P, T$ | pressure (absolute), temperature | Pa, K |
| $\rho$ | mass density | kg/m³ |
| $h, u, s$ | specific enthalpy, internal energy, entropy (per kg) | J/kg, J/kg, J/(kg K) |
| $c_p, c_v, k$ | specific heats and their ratio $k = c_p/c_v$ | J/(kg K), –, – |
| $Z$ | compressibility factor $Z = P/(\rho R T)$ | – |
| $R$ | specific gas constant $R_u/M$ | J/(kg K) |
| $R_u$ | universal gas constant, 8.314462618 | J/(mol K) |
| $M$ | molar mass of the gas or mixture | kg/mol |
| $\dot m$ | mass flow | kg/s |
| $N$ | number of compressor stages | – |
| $r_i$ | pressure ratio of stage $i$, discharge / suction | – |
| $\eta_s, \eta_p$ | isentropic, polytropic stage efficiency | – |
| $\eta_m, \eta_{mot}$ | mechanical, motor efficiency | – |
| $f_{ic}$ | cooler pressure drop as a fraction of cooler inlet pressure | – |
| $T_{ic}, T_{ac}$ | intercooler, aftercooler gas outlet temperature | K |
| $\dot W_i$ | shaft power of stage $i$ | W |
| $\dot Q_{ic,i}, \dot Q_{ac}$ | heat removed by intercooler $i$, aftercooler | W |
| $V$ | tank internal volume | m³ |
| $m, U$ | gas mass and total internal energy in the tank | kg, J |
| $m_w, c_w, T_w$ | wall mass, wall specific heat, wall temperature | kg, J/(kg K), K |
| $A_{in}, A_{out}$ | inner and outer wall area | m² |
| $h_{in}, h_{out}$ | inner (gas–wall), outer (wall–ambient) heat transfer coefficients | W/(m² K) |
| $T_{amb}$ | ambient temperature | K |
| $\dot Q_{gw}$ | heat flow wall → gas (positive heats the gas) | W |
| $\dot Q_{aw}$ | heat flow ambient → wall | W |
| $C_d, A_o$ | orifice discharge coefficient and area (mode B) | –, m² |

Subscripts: $s$ = suction (stage inlet), $d$ = discharge (stage outlet), $2s$ = isentropic
outlet, $0$ = initial, $in$ = entering the tank, $ref$ = standard reference conditions.

---

## 2. Gas properties

### 2.1 What a "property model" must provide

The rest of the code asks the property layer four questions. Nothing else.

1. **State from (P, T)**: ρ, h, s, u, Z, c_p, phase. Used for the suction, cooler outlets and the inlet stream.
2. **State from (ρ, T)**: P, h, s, u. Used for the tank, and for the settled pressure after cooling.
3. **Inverse solves**: T from (P, h), T from (P, s), T from (ρ, u). See 2.3.
4. **Transport** μ, λ: viscosity and conductivity, only for the optional heat transfer correlation (7.4).

Three backends answer these questions:

| Backend | What it is | When to use |
|---|---|---|
| `HEOS` (default) | CoolProp's reference multiparameter equations of state; mixtures via fitted binary interaction parameters (all 21 pairs of N2, O2, Ar, CO2, H2, CH4, He are covered: RECON §1) | normal use |
| `PR` | Peng–Robinson cubic equation in CoolProp, binary interaction kij = 0 (CoolProp has no library values: RECON §3.4) | comparison; fallback if HEOS fails for some user mixture |
| `ideal` | ideal gas with constant c_p (2.5) | verification, and to show how big real-gas effects are |

Gas input:
- a single name (`N2`, `air`, ...), or
- a composition as mole fractions, e.g. `{N2: 0.7812, O2: 0.2096, Ar: 0.0092}`.

`air` means CoolProp's pseudo-pure air (Lemmon et al. 2000). `air_mix` means the N2/O2/Ar
mixture above. They agree within 0.13 % in Z to 700 bar (RECON §1).

### 2.2 Which CoolProp calls are used, and why

Plain-language summary: CoolProp has many ways to ask for a state. The recon found that the
"indirect" ones (give me T from P and h, etc.) can **hang for minutes** or **return a wrong
answer without an error** for mixtures. The direct ones, PT and DT, behave well. So compfill
uses only PT and DT and does the inverting itself, with checks.

Rules (each from RECON §2–5):

1. **Only PT and DT inputs** are sent to CoolProp.
2. **Mixtures and PR: impose the gas phase** before every call (`specify_phase(iphase_gas)`).
   - This skips CoolProp's slow stability test, making calls about 200x faster.
   - It is re-imposed every time, because a PR flash can silently clear it.
   - If a gas-imposed HEOS call raises (this happens at cold, dense CO2-rich states), that one
     call is retried without the phase imposed.
3. **Validity window**: if T or P leaves $[\max_i T_{min,i},\ \min_i T_{max,i}] \times (0,\ \min_i p_{max,i}]$,
   stop with a message naming the limit. CoolProp would extrapolate silently (RECON §2, trap 3).
4. **Gas constant**: $R$ and $Z$ come from the equation of state itself
   (`gas_constant()/M`, `compressibility_factor()`), not from CODATA.
   - Reference EOSs were fitted with the gas constant of their day (e.g. 8.31451 J/(mol K)
     for N2), so CODATA would make $Z - 1$ wrong by about 6e-6 at low pressure.
   - The ideal-gas mode uses the same $R$, so the low-pressure limits agree (test 4).
   - A PT state keeps the input P and T exactly, and a DT state keeps ρ and T exactly.
5. **Density polish** (*added in Phase 2*): after every PT call, two Newton steps on
   $P(\rho, T) = P$ refine the density using the direct DT call:
   $\rho \leftarrow \rho - (P(\rho, T) - P)/(\partial P/\partial \rho)_T$.
   - Near the boundary where the PR cubic changes between one and three real roots,
     CoolProp's PR density was off by up to 1.6e-5 in pressure, which put about 2e-3 K of
     noise into h and s.
   - HEOS densities are already exact, so nothing changes there.
   - A pure-fluid state exactly on its saturation line (CoolProp refuses PT there) becomes a
     phase error.
6. **Errors**: every CoolProp `ValueError` is re-raised as compfill's `PropertyError`, with
   - the gas,
   - the backend,
   - the inputs, and
   - where in the calculation it happened (e.g. "stage 3 discharge, t = 412 s").

   Nothing continues after a failed property call.

### 2.3 Inverse solves (T from P and h, P and s, ρ and u)

**Why it works.** At fixed pressure, enthalpy and entropy rise steadily with temperature in
one phase ($\partial h/\partial T|_P = c_p > 0$, $\partial s/\partial T|_P = c_p/T > 0$).
At fixed density, internal energy rises with temperature ($\partial u/\partial T|_\rho = c_v > 0$).
So for a given target there is exactly one T, and a bracketing root finder will find it.

**Method** (`props.solve_T`):
1. Start from a guess $T_g$: the previous value in a time loop, otherwise $T_g$ from the
   ideal-gas relation.
2. Bracket: $[T_g/1.05,\ T_g \cdot 1.05]$, widened only on the side where the root must be
   (the property rises with T), by a growing factor (1.05 → at most 2), clipped to the
   validity window.
   - A trial temperature that gives an invalid state (a spurious gas-imposed root, or a
     pressure outside the validity range) is not fatal: the trial steps back toward the last
     valid temperature.
   - An invalid guess is replaced by the nearest valid temperature (search ×1.1 up and down).
3. Solve: Brent's method (`scipy.optimize.brentq`), tolerance 1e-9 K.
4. **Residual check**: recompute the target property at the found T, and require a
   **temperature-equivalent residual** below 1e-3 K: $|\Delta h|/c_p$, $T|\Delta s|/c_p$ or
   $|\Delta u|/c_v$. If not, stop with `PropertyError`.
   - *Changed in Phase 1* from "relative residual < 1e-8": a relative residual depends on
     the arbitrary zero of h, s and u, while a residual in kelvin does not.
   - *Changed in Phase 2*: limit 1e-3 K (was 1e-6 K). Peng–Robinson h and s carry round-off
     noise up to about 2e-5 K-equivalent, which tripped the tighter limit. The smallest silent
     error found in recon was 15 K, so 1e-3 K still catches it with four orders of margin.

   This catches the silent errors seen in RECON §3.3. Prototype accuracy was better than
   1e-9 K against CoolProp's own flashes, at 0.01–0.5 ms per solve (RECON §4).

Equations solved, with planned functions:

| Question | Equation solved for T | Function |
|---|---|---|
| T from (P, h) | $h(P, T) - h_{target} = 0$ | `Fluid.T_from_Ph` |
| T from (P, s) | $s(P, T) - s_{target} = 0$ | `Fluid.T_from_Ps` |
| T from (ρ, u) | $u(\rho, T) - u_{target} = 0$, then $P = P(\rho, T)$ | `Fluid.T_from_rhou` |

### 2.4 Two-phase and liquid detection

Plain language: compfill models gas only. If any state is two-phase, the numbers would be
meaningless, so the run stops.

The check (`Fluid.check_phase`) runs on every state the tool **reports**: stage suctions and
discharges, cooler outlets, the inlet stream and the tank at each saved time.

During a fill it runs at the saved output times (a uniform grid, knob) and at the end of the
fill, not at every internal solver step, because the unimposed check costs up to 180 ms.
States change smoothly in time, so a state that turns two-phase is caught at the next saved
time; the output grid sets how late that can be.

| Case | How the phase is decided |
|---|---|
| pure fluid (HEOS) | CoolProp's own phase from the PT/DT call; reliable for pure fluids (RECON §2) |
| mixture, $T > T_{guard}$ | single phase, no extra check (see below) |
| mixture, $T \le T_{guard}$ | full unimposed HEOS PT flash, which runs CoolProp's phase-stability test (7–180 ms per call, RECON §2) |
| PR backend | the same HEOS check is used, since PR's own phase logic is unreliable |
| ideal | never two-phase (but see the warning below) |

**Guard temperature**: $T_{guard} = \max_i T_{c,i} + 10\ \text{K}$.

Assumptions and limits behind it:
- **Assumption**: above the critical temperature of its least volatile component (the one with
  the highest Tc), a mixture of these gases cannot split into two phases. Mixture critical points and the
  cricondentherm (the highest temperature at which two phases can coexist) lie below this
  for the usual mixture types. The 10 K margin is a judgement call, labelled assumed.
- **Known exception, out of scope**: gas–gas immiscibility of some helium mixtures at very
  high pressure (thousands of bar).
- For air the guard is 164.6 K, so it never triggers. CO2 mixtures (guard 314 K) are checked
  near room temperature.
- Phase envelopes are not used as the guard: RECON found one spurious envelope (N2/H2 at
  1024 K) and one failure.

Results:
- **Two-phase** → stop: "stage 2 suction would be two-phase (CO2, 20 °C, 60 bar): ...".
- **Liquid-like** (CoolProp phase `liquid`, or ρ above the critical density at a compressor
  suction) → warning: compressing a dense fluid is pumping, which the stage model was not meant for.
- The ideal backend also warns if the same state would be two-phase in HEOS, so ideal mode
  cannot quietly hide condensation.

### 2.5 Ideal-gas mode (constant c_p)

Used for verification and for "how big is the real-gas effect".

- $c_p$: CoolProp's ideal-gas heat capacity $c_{p}^0$ of the composition at a reference
  temperature (default: inlet suction temperature), or a user-given value.
- $R$ = the gas constant of the real-gas EOS for this composition (≈ $R_u/M$, see 2.2 rule 4), $c_v = c_p - R$, $k = c_p/c_v$.
- Air at 20 °C: $c_p$ = 1004.5 J/(kg K), $k$ = 1.4001 (RECON `03_log.txt`).

$$P = \rho R T,\qquad h = c_p T,\qquad u = c_v T,\qquad s = c_p \ln\frac{T}{T_0} - R\ln\frac{P}{P_0}$$

Reference values (h = 0 at T = 0, $T_0$ = 298.15 K, $P_0$ = 101325 Pa) cancel in every
difference, which is all the tool uses. Function: `IdealGas` (same interface as `Fluid`).

### 2.6 Consistency rule

All states of one run use **one** backend. PR and HEOS place the zero of h and s
differently: s differs by about 20 J/(mol K) (RECON §3.4). Differences are consistent within
a backend but must never be mixed across backends.

---

## 3. Units and standard flow

### 3.1 Pressure and temperature units

- Input and output in SI, bar (absolute), bar(g), MPa, kPa, psia, psig; K, °C, °F.
- Gauge units need atmospheric pressure: a knob, default 101.325 kPa. Gauge is converted
  with $P = P_g + P_{atm}$.
- Functions: `units.pressure_to_SI`, `units.pressure_from_SI`, `units.temperature_to_SI`, `units.temperature_from_SI`.

**Note for Gate 1**: "241 bar (3,500 psig)" is ambiguous.
- 3,500 psig = 3,514.7 psia = 242.33 bar(a) = 241.32 bar(g).
- **Decided**: 3,500 psig = 242.33 bar absolute.

### 3.2 Standard volumetric flow (SLPM, SCFM, Nm³/h)

Plain language: a "standard litre" is not a volume, it is an amount of gas: the amount that
would fill one litre at some agreed reference temperature and pressure. Different industries
agree on different references, so the same "100 SLPM" can mean mass flows up to about 8 %
apart (RECON §6). compfill therefore **requires** the reference to be stated, and prints the
mass flow it implies.

$$\dot m = \rho_{ref}\,\dot V_{std},\qquad \rho_{ref} = \rho(P_{ref}, T_{ref})$$

Two possible choices for $\rho_{ref}$ (**decided: (a) real-gas**):
- **(a) real-gas** density from the chosen backend at $(P_{ref}, T_{ref})$.
- **(b) ideal-gas** $\rho_{ref} = P_{ref} M/(R_u T_{ref})$.

They differ by $1/Z_{ref}$: 0.04 % for air, about 0.6 % for CO2.

Presets (RECON §6 for sources):

| Preset | T_ref | P_ref | Source status |
|---|---|---|---|
| `ISO1217` | 20 °C | 100 kPa | read (ISO 1217:2009 Annex F) |
| `normal_DIN1343` | 0 °C | 101.325 kPa | secondary |
| `IUPAC_STP` | 0 °C | 100 kPa | secondary |
| `NIST_NTP` | 20 °C | 101.325 kPa | secondary |
| `CGA_US` | 21.1 °C (70 °F) | 101.325 kPa | secondary (CGA handbook as cited by Wikipedia) |
| `US_60F` | 15.56 °C (60 °F) | 101.325 kPa | CGA S-1.2-1980 §2.10 "free air" read (14.7 psia, 60 °F) |
| custom | any | any | user |

**Default (decided): `CGA_US` (21.11 °C = 70 °F, 101.325 kPa)**, printed with every result. The same
conversion gives the final stored amount as a standard volume (section 9).

Function: `units.std_to_mass_flow`, `units.mass_to_std_volume`.

---

## 4. Compressor train (steady state)

Plain language: gas is squeezed in N steps. Each step heats the gas; a cooler between steps
takes the heat out so the next step starts cool. Splitting the job saves work, because work
grows with temperature, and keeps discharge temperatures down. The model walks the gas through
the chain stage by stage, using real-gas properties at every point.

### 4.1 Stage pressures

The train is defined by:
- suction pressure $P_{in}$ and temperature $T_{in}$ at the inlet,
- delivered pressure $P_{out}$ after the aftercooler,
- the stage ratios $r_i$, and
- the cooler pressure drop fraction $f_{ic}$ (default 0.01 per cooler, **assumed**).

$$P_{s,1} = P_{in},\qquad P_{d,i} = r_i\,P_{s,i},\qquad P_{s,i+1} = (1-f_{ic})\,P_{d,i},\qquad P_{out} = (1-f_{ic})\,P_{d,N}$$

So $P_{out} = P_{in}\,(1-f_{ic})^N \prod_i r_i$.

**Equal ratios** (default):

$$r = \left(\frac{P_{out}}{P_{in}\,(1-f_{ic})^N}\right)^{1/N}$$

This is the textbook choice: for an ideal gas with perfect intercooling, equal efficiencies and
equal suction temperatures it minimises total work (test 2 checks this numerically).
- With real gas and pressure drops the true optimum shifts slightly.
- The stage-count sweep and the optional ratio optimiser (`train.optimise_ratios`, minimises
  total shaft work subject to $\prod r_i$ fixed) show by how much.

**Manual ratios**: the user gives $r_1 \dots r_{N-1}$ and the last ratio closes the chain to
$P_{out}$. Or the user gives all N at a design pressure; see 6.2 for how they scale during a fill.

If the required overall ratio is below 1 (tank pressure below suction, early in a fill):
- all $r_i = 1$ and no work is done;
- gas passes through the coolers;
- this is reported as "compressor idle; flow driven by suction pressure".

Function: `train.stage_pressures`.

### 4.2 One stage

Plain language: an ideal (reversible, adiabatic) compressor would keep entropy constant. A real
one needs more work, and the extra ends up as extra heat in the gas. The isentropic efficiency
is the ratio ideal work / actual work.

Given suction state $(P_s, T_s)$ and discharge pressure $P_d$:

$$h_1 = h(P_s, T_s),\quad s_1 = s(P_s, T_s)$$
$$h_{2s} = h(P_d, T_{2s}) \text{ with } T_{2s} = T(P_d, s_1)\quad\text{(isentropic outlet)}$$
$$h_2 = h_1 + \frac{h_{2s} - h_1}{\eta_s},\qquad T_d = T(P_d, h_2)$$
$$w_s = h_{2s} - h_1 \text{ (isentropic work per kg)},\qquad w = h_2 - h_1 \text{ (actual work per kg)}$$
$$\dot W_i = \dot m\,(h_2 - h_1)$$

Function: `train.stage`.

**Polytropic efficiency option.** Polytropic efficiency is the efficiency of an infinitely small
compression step, held constant along the whole path:

$$\eta_p = \frac{v\,dP}{dh}\quad\text{along the path}$$

Why use it: the isentropic efficiency of a stage depends on its pressure ratio, even for the
same machine quality. Polytropic efficiency does not, so it compares stages of different ratio
fairly.

Real-gas implementation: integrate the definition itself as an ordinary differential
equation along the compression path, in the variable $x = \ln P$:

$$\frac{dh}{dx} = \frac{P\,v}{\eta_p} = \frac{P}{\rho(P, h)\,\eta_p},\qquad h(x_s) = h_1,\quad x \text{ from } \ln P_s \text{ to } \ln P_d$$

- Solved with `scipy.integrate.solve_ivp` (RK45, relative tolerance 1e-10).
- Each step needs $\rho(P, h)$, which comes from the inverse solve T(P, h) of 2.3.
- *Changed in Phase 1* from the planned "stepwise" method (many small isentropic steps):
  the stepwise method converges to this same path only slowly (error about 1/n), while the
  ODE is exact to solver tolerance with far fewer property calls. Same definition, better
  numerics.

The stage's equivalent isentropic efficiency $(h_{2s}-h_1)/(h_2-h_1)$ is reported too.
Function: `train.stage_polytropic`.

Ideal-gas conversion (documented, and used in test 1b):

$$\frac{T_d}{T_s} = r^{\frac{k-1}{k\,\eta_p}},\qquad \eta_s = \frac{r^{(k-1)/k} - 1}{r^{(k-1)/(k\eta_p)} - 1}$$

Derivation in one line: with $dh = c_p dT$ and $v dP = R T dP/P$, the path condition
$\eta_p\,c_p\,dT = R T\,dP/P$ integrates to $\ln(T_d/T_s) = \frac{R}{\eta_p c_p}\ln r$,
and $R/c_p = (k-1)/k$.

### 4.3 Coolers

After each stage an intercooler, and after the last stage an aftercooler, brings the gas to a
set outlet temperature with a pressure drop:

$$P_{c,out} = (1-f_{ic})\,P_{d},\qquad T_{c,out} = T_{ic}\ (\text{or } T_{ac}),\qquad \dot Q_{c} = \dot m\,\big(h(P_d, T_d) - h(P_{c,out}, T_{c,out})\big)$$

The heat duty is the enthalpy the cooler removes.

If $T_d \le T_{ic}$ (only possible at ratios near 1):
- the cooler does nothing: outlet $h = h_d$, at the lower pressure (an isenthalpic pressure drop);
- $\dot Q_c = 0$.

A cooler is not allowed to heat the gas. Function: `train.cooler`.

### 4.4 Power, losses, limits

$$\dot W_{shaft} = \sum_i \dot W_i,\qquad \dot W_{elec} = \frac{\dot W_{shaft}}{\eta_m\,\eta_{mot}},\qquad \dot Q_{loss} = \dot W_{elec} - \dot W_{shaft}$$

Assumption: mechanical and motor losses leave as heat to the surroundings and do not heat the gas.

**Discharge temperature limit** $T_{lim}$ (knob, default 150 °C, **assumed**): every stage with
$T_{d,i} > T_{lim}$ is flagged, together with the margin.

**Auto stage count** (`train.auto_stages`):
- for $N = 1, 2, \dots, N_{max}$ (default 10), build the equal-ratio train at the **design point**;
- pick the smallest N with $\max_i T_{d,i} \le T_{lim}$ and $r \le r_{max}$ (knob, default 4.0, **assumed**);
- the design point is the highest delivered pressure the run will reach, which in a fill is
  the end-of-fill pressure: ratios and discharge temperatures are highest there;
- if no N up to $N_{max}$ works, stop and say which limit failed.

### 4.5 Reference work and efficiencies

**Isothermal reversible work** (plain language: the least work any compressor could possibly use
if it compressed the gas while keeping it at inlet temperature, with all heat rejected at that
temperature; the benchmark for "how good is the whole train"):

$$\dot W_{iso} = \dot m\left[\,\big(h(P_{out},T_{in}) - h(P_{in},T_{in})\big) - T_{in}\big(s(P_{out},T_{in}) - s(P_{in},T_{in})\big)\right]$$

Real-gas, from the steady-flow energy and entropy balances with heat exchanged only at
$T_{in}$. Ideal-gas check: $\dot W_{iso} = \dot m R T_{in}\ln(P_{out}/P_{in})$ (test 1).

*Changed in Phase 4*: when the train idles (tank below suction pressure, 4.1), $\dot W_{iso} = 0$.
Before, the formula was applied from $P_{in}$ down to the slightly lower delivered pressure and
gave a small negative "work". Nothing has to be compressed, so the reference is zero
(`train.run_train`; test `test_idle_train_passes_gas_through`).

Efficiencies reported:

| Name | Definition | Function |
|---|---|---|
| stage isentropic | $\eta_{s,i} = (h_{2s}-h_1)/(h_2-h_1)$ (equals the input, or the equivalent value in polytropic mode) | `train.stage` |
| train isentropic | $\eta_{s,train} = \sum_i \dot m\,w_{s,i} / \sum_i \dot m\,w_i$ | `train.run_train` |
| overall isothermal (shaft) | $\eta_{iso} = \dot W_{iso}/\dot W_{shaft}$ | `train.run_train` |
| overall isothermal (electric) | $\dot W_{iso}/\dot W_{elec}$ | `train.run_train` |
| mechanical × motor | $\eta_m\,\eta_{mot}$ | input |

Note on "train isentropic efficiency":
- The definition above is the work-weighted average of the stages. It lies between the
  stage values.
- The other common reading, a single isentropic compression from $P_{in}$ to $P_{out}$
  divided by the actual work, is not used: with intercooling it can exceed 1, because
  intercooling beats a single adiabatic compression. **Decided**: the work-weighted stage average.

---

## 5. Tank model (control volume)

Plain language:
- The tank is a fixed box. Gas flows in and brings its enthalpy, which is internal energy plus
  the "push work" of shoving it in. That push work is why filling heats the gas even with no
  compressor.
- The gas exchanges heat with the wall, and the wall exchanges heat with the room.

**State variables**: gas mass $m$, gas internal energy $U$, wall temperature $T_w$.

$$\frac{dm}{dt} = \dot m_{in}$$
$$\frac{dU}{dt} = \dot m_{in}\,h_{in} + \dot Q_{gw},\qquad \dot Q_{gw} = h_{in}A_{in}\,(T_w - T_g)$$
$$m_w c_w\,\frac{dT_w}{dt} = -\dot Q_{gw} + \dot Q_{aw},\qquad \dot Q_{aw} = h_{out}A_{out}\,(T_{amb} - T_w)$$

Gas state at any time, from mass and energy:
- $\rho = m/V$ and $u = U/m$;
- $T_g = T(\rho, u)$ by the inverse solve (2.3);
- $P = P(\rho, T_g)$.

Initial state:
- $m_0 = \rho(P_0, T_0)\,V$ and $U_0 = m_0\,u(P_0, T_0)$;
- $T_{w,0}$ = knob, default $T_0$.

**Adiabatic switch**: $\dot Q_{gw} = 0$ during the fill, so the wall is irrelevant then.

Kinetic energy of the incoming jet is neglected (it is part of $h_{in}$ only through the
stagnation state). Wall heat capacity is constant (assumed, see 7.4).

Functions: `tank.Tank` (geometry, wall), `fill._rhs_factory` (the three equations), `fill._Gas` (T and P from m and U).

---

## 6. Fill modes

### 6.1 Integration (both modes)

- `scipy.integrate.solve_ivp`, method LSODA, relative tolerance knob default 1e-7, maximum
  step = (estimated fill time)/100; outputs saved on a uniform time grid (knob, default 300
  points per phase).
- **Stop event**: tank pressure reaches the target end-of-fill pressure, or tank mass reaches
  a target mass (overfill, 6.5).
- **Bookkeeping**: running energy totals are integrated as extra ODE variables, so energy is
  counted at the same accuracy as the state:
  $E_{elec}$, $E_{shaft}$, $Q_{ic}$, $Q_{ac}$, $Q_{loss}$, $Q_{gw}$, $Q_{aw}$, $m_{in}$, and $H_{in} = \int \dot m_{in} h_{in} dt$,
  plus $\int \dot W_{iso} dt$ and the isentropic work $\int \sum_i \dot m\,w_{s,i}\,dt$ (*added in Phase 2*,
  for the fill-averaged isothermal and train isentropic efficiencies).

### 6.2 Mode A: compressor fill

- **Flow**: constant mass flow, or constant standard volumetric flow converted by 3.2.
- **Delivered pressure follows the tank**: $P_{out}(t) = P(t)$ (no line or valve loss between
  aftercooler and tank).
- **Train recomputed at every right-hand-side evaluation** with $P_{out}(t)$, so ratios,
  discharge temperatures and power evolve during the fill.
- **Entering gas**: at aftercooler outlet conditions, $h_{in} = h(P(t), T_{ac})$.
- **Number of stages** is fixed for the run: hardware does not change mid-fill. It is either
  given, or picked by auto mode at the end-of-fill design point.

How the ratios change during the fill:
- **Equal ratios** (default): $r(t)$ from 4.1 with $P_{out}(t)$.
- **Manual ratios** given at the design point: their logarithms keep the same proportions,
  $\ln r_i(t) = \ln r_{i,design}\cdot \ln\frac{P_{out}(t)}{P_{in}(1-f)^N} \big/ \ln\frac{P_{out,design}}{P_{in}(1-f)^N}$.
  Equal ratios are the special case.

**Limitation, stated**: a real multistage piston compressor with fixed cylinder sizes does not
spread a falling ratio equally.
- Mass continuity through fixed displacements tends to hold the interstage pressures roughly
  fixed, so the last stage takes most of the change.
- Modelling that needs volumetric efficiency, which is the optional Phase 5 and asked first.
- Equal-ratio-at-every-instant is the minimum-work idealisation.

### 6.3 Mode B: cascade / source fill (no compressor)

- **Source**: a large reservoir at fixed $P_r$, $T_r$; it does not deplete (assumption).
- **Valve**: throttling, which conserves enthalpy, so the entering gas carries $h_{in} = h(P_r, T_r)$.
- **Classic hot fill**: the temperature rise comes from the push work in $h_{in}$, not from friction.

**Flow**, two options:
1. **Fixed mass flow** (knob).
2. **Orifice** with discharge coefficient $C_d$ (knob, default 0.8, **assumed**) and area $A_o$.
   This is a real-gas isentropic nozzle from the reservoir state:

$$s_0 = s(P_r, T_r),\quad h_0 = h(P_r,T_r),\qquad G(P_t) = \rho(P_t, s_0)\,\sqrt{2\,\big(h_0 - h(P_t, s_0)\big)}$$

- $G$ is the mass flux through a throat at pressure $P_t$.
- The flow chokes at the throat pressure $P^*$ that maximises $G$.
- So $\dot m = C_d A_o\,G\big(\max(P, P^*)\big)$: choked while the tank pressure is below $P^*$,
  subsonic after.

Ideal-gas check (test, part of test 3 suite), the textbook choked flux:

$$G^* = P_r\sqrt{\frac{k}{R T_r}}\left(\frac{2}{k+1}\right)^{\frac{k+1}{2(k-1)}}$$

- The target pressure must be below $P_r$, otherwise the fill can never finish; checked at input.
- The run also stops if the flow falls below a small fraction (1e-6) of its initial value.

Functions: `orifice.Orifice` (`mass_flux`, `choked_pressure`, `mass_flow`), `fill.ReservoirSupply`.

### 6.3b Supply at a given temperature (*added in Phase 2*)

Gas arrives at a given temperature $T_{sup}$ at the tank pressure, with a fixed mass flow and
no compressor: $h_{in} = h(P(t), T_{sup})$.
- This is mode A's tank side without the train.
- It matches what fill experiments report: inlet temperature measured just upstream of the
  tank.
- It is used for verification test 6 (Johnson et al. 2015).
- Function: `fill.TemperatureSupply`.

### 6.4 Settle phase

After the stop event the inflow is zero. The gas cools through the wall toward ambient at
constant mass.
- Integration stops when $|T_g - T_{amb}| < 0.1$ K or after $t_{settle,max}$ (knob, default 24 h).
- Always reported, from the constant-density end state: the **settled pressure**
  $P_{settled} = P(\rho_{end}, T_{amb})$, from one DT call (where the gas ends up after
  infinite time, exact for the lumped model), and the pressure actually reached at the end of
  the settle time.
- The settle phase uses the "after filling" inner coefficient (7.4), even if the fill was
  adiabatic. The adiabatic switch applies to the fill only.

Function: `fill.run_fill` (the settle is its second integration).

### 6.5 Overfill solver

Question: what end-of-fill pressure gives the target pressure after cooling?

Plain language: after cooling, the tank holds a fixed mass at ambient temperature. So the
answer is simply "keep filling until the tank holds the mass that gives the target pressure
at ambient temperature", and then read off the pressure at that moment. No trial and error.

$$m_{target} = \rho(P_{target}, T_{amb})\,V$$

Fill with the stop event $m = m_{target}$, then report $P_{end}$ (the overfill pressure) and
check that the settle phase gives $P_{target}$. The design point for auto stages becomes
$P_{end}$, which is found by:
1. a first pass with the stage count at $P_{target}$;
2. a re-run if the stage count would change.

Function: `fill.overfill`.

---

## 7. Heat transfer and wall data

### 7.1 Geometry

- Inner area: given directly, or from V and L/D for a cylinder with flat ends,
  $V = \pi D^2 L/4$, $A_{in} = \pi D L + \pi D^2/2$. Default L/D = 3, **assumed**.
- Outer area: given, default $A_{out} = A_{in}$ (thin wall, **assumed**).

### 7.2 Wall heat capacity

$m_w$ is a user input; there is no open source for typical cylinder masses (RECON §7).

Presets for $c_w$:

| Preset | $c_w$ J/(kg K) | Source |
|---|---|---|
| `stainless_304` | 469 | NIST cryogenic fit, 300 K (fit range 4–300 K, ±5 %) |
| `steel_CrMo` | 469 | **assumed** equal to 304 stainless (no open source found) |
| `aluminium_6061` | 954 | NIST cryogenic fit, 300 K |
| `Woodfield2008_Al_liner` | 896 | derived from Woodfield et al. 2008 Table 2 (k/(ρα)) |
| `Woodfield2008_CFRP` | 799 | same |

Two-material walls (liner + composite) are lumped as $m_w c_w = \sum m_j c_{w,j}$.

### 7.3 Lumped-wall check

The tool computes the wall Biot number $Bi = h_{in}\,t_w/k_w$ (if wall thickness and
conductivity are given) and the conduction time $t_w^2/\alpha_w$, and warns when the lumped
assumption is poor. Example: 17 mm CFRP has $t_w^2/\alpha$ ≈ 640 s, comparable to a 10-minute fill.

### 7.4 Heat transfer coefficients

| Knob | Default | Source |
|---|---|---|
| $h_{in}$ during fill | 500 W/(m² K) | Woodfield, Monde, Takano 2008: "tentatively assumed", H2 into Type-3 tanks |
| $h_{in}$ after fill (settle) | 250 W/(m² K) | same |
| $h_{out}$ | 4.5 W/(m² K) | same |
| $T_{amb}$ | 20 °C | **assumed** |

These were inferred for hydrogen in 39–205 L tanks. For other gases and sizes they are a
starting point, labelled "assumed transferable" in the output.

**Finding from test 6 (Phase 2)**: for the plastic-lined (HDPE) Type IV tank of Johnson et al.
2015, 500 W/(m² K) with the wall held at room temperature over-cools the gas by 30–40 K.
- The effective value that reproduces each measured temperature is 73–103 W/(m² K)
  (`studies/test6_johnson2015`).
- The low-conductivity liner adds a thermal resistance that a lumped wall cannot represent,
  so for plastic-lined tanks use a much lower $h_{in}$ (or the measured value, if known).

**Optional correlation** (`heat.woodfield2007`), giving a gas- and flow-specific $h_{in}$:
- Correlation, Woodfield, Monde, Mitsutake 2007, Eq. (5):
  $$Nu_H = 0.56\,Re_d^{0.67} + 0.104\,Ra_H^{0.352},\quad Nu_H = \frac{h_{in}H}{\lambda},\quad Re_d = \frac{4\dot m}{\pi d \mu},\quad Ra_H = \frac{g\beta\,|T_g - T_w|\,c_p\,\rho^2 H^3}{\mu\lambda}$$
- Settle phase: natural convection only, Eq. (7) (Daney 1976): $Nu_H = 0.104\,Ra_H^{0.352}$.
- Needs inlet diameter $d$ and tank height $H$ (knobs).
- Properties at bulk gas temperature; $\beta$ from the EOS ($\beta = -\frac{1}{\rho}\partial\rho/\partial T|_P$).
- Transport from HEOS, also when PR is the backend (PR has none: RECON §8).
- Warns outside the validity range: $3\times10^5 < Ra_H < 4.2\times10^{11}$, $270 < Re_d < 1.2\times10^5$,
  vertical cylinder, top inlet, H/D = 2.8, D/d = 7.5.

---

## 8. Energy and mass balance

Plain language: all energy must be accounted for. This check finds bookkeeping bugs, not model
error.
- The coolers and compressor are a chain of steady-flow energy balances that add up exactly.
- The tank is integrated with the same numbers.
- So closure confirms that the code does what these equations say. It does not prove the
  equations describe a real machine; that is what the verification tests are for.

**System boundary**: compressor + coolers + tank gas + tank wall, from the suction flange.
Over the whole run (fill + settle):

$$E_{elec} + H_{suction} = \Delta U_{gas} + \Delta U_{wall} + Q_{ic} + Q_{ac} + Q_{loss} - Q_{aw}$$

where:
- $H_{suction} = \int \dot m\,h(P_{in},T_{in})\,dt$;
- $\Delta U_{gas} = U_{end} - U_0$;
- $\Delta U_{wall} = m_w c_w (T_{w,end} - T_{w,0})$;
- $Q_{aw}$ is the heat into the wall from ambient (negative when the wall loses heat).

Mode B replaces $E_{elec} + H_{suction}$ by $H_{in} = \int \dot m\,h(P_r,T_r)\,dt$ and drops the
compressor and cooler terms.

The combination **"stored energy" = $\Delta U_{gas} - m_{in}\,h_{suction}$** is independent of the
arbitrary zero of h and u: shifting both by a constant c changes it by $(m_{end} - m_0 - m_{in})c = 0$.
That is why the Sankey diagram and the report use it.

Reported, with the requirement |residual| < 0.5 % (MISSION §4) and an expected value near
solver tolerance:

$$\text{residual}_A = \frac{\text{LHS} - \text{RHS}}{E_{elec}},\qquad \text{residual}_B = \frac{\text{LHS} - \text{RHS}}{|\Delta U_{gas} - H_{in}| + |\Delta U_{wall}| + |Q_{aw}| + m_{in} P_{end}/\rho_{end}}$$

Mode B has no electric input, so it is normalised by the sizes of its reference-independent
terms instead.
- *Changed in Phase 2*: the flow work $m_{in} P_{end}/\rho_{end}$ was added to the scale.
- Without it, an adiabatic mode-B fill has $\Delta U_{gas} = H_{in}$ and $Q_{aw} \approx 0$, so the
  planned scale is zero.

Two further checks:
- **Mass**: $m_{end} - m_0 = m_{in}$.
- **Property consistency**: $U_{end}$ from integration vs $m_{end}\,u(\rho_{end}, T_{end})$ from the EOS.

Function: `balance.close`.

**Sankey flows** (`balance.sankey_flows`; the app's three-level version is `plots.fig_sankey`):
- electric → {shaft, motor/mech losses};
- shaft → {intercooler heat, aftercooler heat, energy carried into the tank};
- energy into tank → {stored in gas, into wall, to ambient}.

---

## 9. Outputs (every run) and where they come from

| Output | Equation / source |
|---|---|
| fill time | stop event, 6.1 |
| final mass (kg, and standard volume at the stated reference) | $m_{end}$; $m_{end}/\rho_{ref}$ (3.2) |
| end-of-fill and settled P, T; Z at end | 5, 6.4 |
| per stage: ratio, suction/discharge P and T, isentropic and actual work, power, intercooler duty | 4.1–4.3, time history and at the end of fill |
| max discharge T vs limit (over the whole fill) | 4.4 |
| compressor shaft and electric energy (kWh) | integrated totals, 6.1 |
| specific energy (kWh/kg, kWh per standard m³) | $E_{elec}/m_{in}$, $E_{elec}/(m_{in}/\rho_{ref})$ |
| heat rejected in coolers, into wall, to ambient | integrated totals |
| efficiencies | 4.5 (instantaneous, and energy-averaged over the fill: $\int\dot W_{iso}dt / E_{shaft}$) |
| energy balance residual | 8 |
| plots | P, T, m, power vs time; per-stage bars; P–h or T–s diagram of the train states (with saturation dome for pure fluids); Sankey; stage-count sweep (specific energy and max $T_d$ vs N) |

---

## 10. Verification (all automated, plots to `reports/verification/`)

| # | Test | Expected result | Tolerance |
|---|---|---|---|
| 1a | ideal gas, one isentropic stage | $T_2 = T_1 r^{(k-1)/k}$; $w_s = c_p T_1(r^{(k-1)/k}-1)$; actual $T_2 = T_1 + (T_{2s}-T_1)/\eta_s$ | 1e-9 relative |
| 1b | ideal gas, polytropic stage | $T_2/T_1 = r^{(k-1)/(k\eta_p)}$ and the $\eta_s$–$\eta_p$ conversion | 1e-8 relative (ODE tolerance) |
| 1c | ideal gas, isothermal reference | $W_{iso} = \dot m R T \ln(P_2/P_1)$ | 1e-9 relative |
| 2 | ideal gas, N stages with perfect intercooling, no pressure drop | SLSQP minimisation of total work over the ratios (product fixed) returns equal ratios; equal-ratio work ≤ optimiser's within tolerance; N = 2..6 | ratios equal within 1e-4 |
| 3 | adiabatic fill of an (almost) evacuated tank from a constant-enthalpy ideal-gas source | $T_{final} = k\,T_{in}$; start from $m_0/m_{end}$ = 1e-6 and show convergence as $m_0 \to 0$ | 1e-3 relative |
| 3b | ideal-gas choked orifice | real-gas nozzle code in ideal mode gives $G^*$ of 6.3 | 1e-6 relative |
| 4 | real gas → ideal gas at low pressure | HEOS $Z \to 1$; stage and fill results vs ideal mode at 0.01–1 bar with small temperature changes (so $c_p(T)$ variation is small) | stated per check, e.g. 0.5 % |
| 5a | mass and energy conservation, every run | residual of section 8 | < 0.5 % (expected ≈ solver tolerance) |
| 5b | HEOS vs PR, air and N2, up to target pressure | **reported**, not pass/fail: Z, stored mass, work, final T; RECON §1 already shows about 3 % in Z at 241 bar | report |
| 6 | independent published real-gas example: Johnson et al. 2015 Sandia H2 fills (36.9 L Type IV, 5 cases to 13.79 MPa) | (a) EOS initial mass vs reported, cases 4–5; (b) EOS end temperature from measured mass and pressure vs measured max T (reported); (c) model bracket adiabatic / wall at room T with h = 500 (regression on case 4) and the effective h per case (reported) | (a) 2 %; (b), (c) reported, see `studies/test6_johnson2015` |

Also tested (unit tests):
- inverse solves round-trip;
- the residual check catches a deliberately wrong state;
- two-phase detection stops on CO2 at 20 °C, 60 bar, and on CO2/N2 90/10 at 270 K, 40 bar;
- validity window stops methane at 700 K;
- unit conversions, including psig.

---

## 11. Modules and equation map

*Changed in Phase 4*: this was the plan written at Gate 0; the names now match the built code
(checked by a script against the package). A narrative tour that follows one run through these
functions is in [HOW_IT_WORKS.md](HOW_IT_WORKS.md).

Package `src/compfill/`:

| Module | Contents | Sections |
|---|---|---|
| `props.py` | `Fluid` (HEOS/PR wrapper: `state_PT`, `state_DT`, `T_from_Ph`, `T_from_Ps`, `T_from_rhou`, `check_phase`, `transport`), `IdealGas`, `PropertyError`, `make_fluid(spec, backend)` | 2 |
| `units.py` | `pressure_to_SI`, `pressure_from_SI`, `temperature_to_SI`, `temperature_from_SI`, `REFERENCES` (standard-condition presets), `reference_density`, `std_to_mass_flow`, `mass_to_std_volume` | 3 |
| `train.py` | `stage_pressures`, `stage`, `stage_polytropic`, `cooler`, `run_train`, `isothermal_work`, `TrainResult`, `auto_stages`, `optimise_ratios`, `stage_sweep` | 4 |
| `orifice.py` | `Orifice` (`mass_flux`, `choked_pressure`, `mass_flow`) | 6.3 |
| `heat.py` | `H_IN_FILL`, `H_IN_SETTLE`, `H_OUT` (constants with source), `expansion_coefficient`, `rayleigh`, `woodfield2007`, `daney1976` | 7 |
| `tank.py` | `WALL_MATERIALS` (cp with source), `WallLayer`, `Tank` (V, areas, wall heat capacity, h values, `biot_warnings`) | 5, 7 |
| `fill.py` | `CompressorSupply` (mode A), `ReservoirSupply` (mode B), `TemperatureSupply`, `FillCase`, `FillResult`, `_Gas`, `_h_in`, `_rhs_factory`, `run_fill` (fill + settle), `overfill` | 5, 6 |
| `balance.py` | `close`, `sankey_flows` | 8 |
| `case.py` | YAML case files: quantities with units (`3500 psig`, `20 C`, `300 SLPM`), DEFAULTS with their sources, every input logged as user / cited / assumed (*Phase 3*) | 5 knobs |
| `plots.py` | matplotlib (reports) and plotly (app) figures | 9 |
| `report.py` | key-output tables (Markdown), history / stage / T–s / Sankey figures (*Phase 2*) | 9 |
| `data_johnson2015.py` | published measurements for test 6 (*Phase 2*) | 10 |
| `plotstyle.py` | shared matplotlib style (dataviz reference palette, light mode) | — |
| `cli.py` | `compfill run | validate | sweep | examples | app` (*Phase 3*) | — |
| `runner.py` | runs a Case, summary, Markdown report, writes all outputs; shared by CLI and app (*Phase 3*) | 9 |
| `app/streamlit_app.py` | Streamlit app: knobs in the sidebar in the chosen units, builds the same case dict as a YAML file, results in tabs with plotly figures (history, stages, T–s, Sankey, sweep) (*Phase 3*) | — |

Every default value in `case.py` carries a provenance tag, so the output can say where each
number came from ("cited: Woodfield 2008", "assumed", "user").

---

## 12. Decisions taken at GATE 0 (2026-11-29)

| # | Question | Decision |
|---|---|---|
| 1 | standard volume basis | real-gas density at the reference state |
| 2 | default reference conditions | 21.11 °C (70 °F), 101.325 kPa (`CGA_US`) |
| 3 | train isentropic efficiency | work-weighted average of the stages |
| 4 | Gate 1 target | 3,500 psig = 242.33 bar absolute |
| 5 | assumed defaults | accepted: cooler drop 1 %, $T_{lim}$ 150 °C, $r_{max}$ 4, $C_d$ 0.8, L/D 3, guard margin 10 K, ambient 20 °C |
| 6 | ratio schedule in mode A | equal ratios at every instant; fixed-displacement behaviour deferred to Phase 5 |
