# How it works: one run, start to finish

This walkthrough follows one real run through the code: `examples/air_3500psig`.
- **Fill:** air, compressed from 1 atm and 20 °C at 300 SLPM into a 50 L steel cylinder.
- **Target:** 3,500 psig *after it cools down*.

At each step it says in plain words what happens, gives the equation, and names the function
that does it.

- **Equations in full:** [THEORY.md](THEORY.md), with every symbol, assumption and source. This
  page is the tour; THEORY is the reference. Section numbers like "THEORY 4.2" point there.
- **Function names:** all of them are real and link to their file.

```
case.yaml
   │  case.load / case.build          read inputs, units → SI, defaults with sources
   ▼
Case ──► runner.run
           │  fill.overfill            target is "settled": find the end-of-fill mass
           ▼
         fill.run_fill ──► scipy solve_ivp (LSODA), many small time steps
           │                  │ each step calls the right-hand side:
           │                  ▼
           │               fill._rhs_factory.rhs(t, [m, U, T_w, ...])
           │                  ├─ fill._Gas: T and P of the tank gas from m and U   ──► props
           │                  ├─ CompressorSupply(P_tank): the whole train, now    ──► train ──► props
           │                  └─ heat flows gas↔wall↔air                            ──► tank, heat
           │  stop event at the target, then a second integration: the settle
           ▼
         balance.close                 does the energy add up?
           ▼
runner.write_outputs ──► report.md, summary.json, history.csv, figures   (report.py)
app/streamlit_app.py ──► the same runner, with plotly figures             (plots.py)
```

---

## 1. Reading the case file

**Plain words.** The YAML file is read into a dictionary. Every value is turned into SI units
(Pa, K, m³, kg/s), and anything missing is filled in from a table of defaults. Every value used
is logged with where it came from, so the report can show it.

- `3500 psig` → `case.parse` → `units.pressure_to_SI` → 242.33 × 10⁵ Pa. Gauge pressure adds
  101 325 Pa. A bare `3500` is rejected: the file must say which unit it means.
- `300 SLPM` is a *standard* volume flow. It means nothing until you say at which temperature
  and pressure a "standard litre" is measured. Here `reference: CGA_US` = 70 °F and 1 atm.
  - `units.std_to_mass_flow` converts it with the real-gas density at those conditions:
    $\dot m = \dot V_{std}\,\rho(T_{ref}, P_{ref})$ → 6.0001 g/s.
  - That implied mass flow is listed in the report.
- Defaults live in `case.DEFAULTS`, each with its source, e.g. the 500 W/(m² K) inner heat
  transfer coefficient "Woodfield, Monde, Takano 2008", or "assumed, approved at Gate 0".
  - `case.Inputs.get` looks a key up, falls back to the default, and records a row
    (input, value, source).
  - That table is the first section of every report; `compfill validate` prints it alone.
- `case.build` assembles the objects the physics needs:
  - a gas (`props.make_fluid`);
  - a `tank.Tank` with its wall layers;
  - a supply (`fill.CompressorSupply` for mode A);
  - a `fill.FillCase` holding the initial state, ambient temperature, target and tolerances.

Files: [case.py](../src/compfill/case.py), [units.py](../src/compfill/units.py).

## 2. Gas properties: asking CoolProp, carefully

**Plain words.** Every number about the gas (its density, energy, entropy at some pressure and
temperature) comes from CoolProp's reference equations of state (`HEOS`), or optionally from
Peng-Robinson (`PR`) or an ideal gas. Phase 0 found that CoolProp sometimes hangs or quietly
returns wrong answers for the "inverse" questions (e.g. "what temperature has this pressure and
enthalpy?"), especially for mixtures. So compfill asks CoolProp only the two safe questions and
answers the rest itself (THEORY 2.2–2.3, RECON §3).

- **The two safe questions:**
  - `props.Fluid.state_PT(P, T)`: everything at a pressure and temperature;
  - `props.Fluid.state_DT(ρ, T)`: everything at a density and temperature.

  Each returns a `props.State` with P, T, ρ, h, s, u, cp, cv and Z.
- **The inverse questions** are answered by searching over temperature:
  - `Fluid.T_from_Ph` is used for "the gas after a stage" and "after a cooler";
  - `Fluid.T_from_Ps` for "the ideal (isentropic) stage outlet";
  - `Fluid.T_from_rhou` for "the tank gas, from its mass and energy".

  All three call `props.solve_T`. Enthalpy, entropy and internal energy all rise with
  temperature, so there is exactly one answer in the gas phase. Brent's method brackets it and
  closes in. A final check converts the leftover error into kelvin and refuses anything worse
  than 0.001 K.
- **Density polish.** Near certain pressures CoolProp's Peng-Robinson density is off by up to
  1.6 × 10⁻⁵ in pressure. After every PT call, `Fluid._polish_density` re-evaluates the pressure
  at the returned density and corrects it with up to three Newton steps.
- **Phase guard.** `Fluid.check_phase` makes sure a state is a gas. It runs on every state the
  tool reports: stage suctions and discharges, cooler outlets, and the tank at every saved time
  and at the end of the fill and the settle.
  - It does not run at every internal solver step, because the full check costs up to 180 ms;
    a state turning two-phase is caught at the next saved time (THEORY 2.4).
  - If a state would be two-phase the run stops with a `props.PhaseError` that says where it
    happened (e.g. "tank gas during the settle phase, t = ..."). It never continues silently.
  - This is what stops `examples/co2_condenses`.
- **Ideal-gas mode.** `props.IdealGas` has the same interface with constant cp and k. It is used
  for verification against textbook formulas and to show how big real-gas effects are.
- **Gas constant.** R and Z come from each equation of state's own gas constant, not the CODATA
  value. Mixing the two made Z − 1 the wrong sign at low pressure (LOG, Phase 1).

File: [props.py](../src/compfill/props.py).

## 3. The compressor train at one instant

**Plain words.** Given the suction state, the flow and the pressure the gas must be delivered at
(in a fill, the current tank pressure), work out every stage: how much it compresses, how hot
the gas leaves, how much work it takes, and how much heat the cooler after it removes. The
function is `train.run_train`. During a fill it is called at every solver step with the current
tank pressure, so stage ratios, temperatures and power all change as the tank fills.

### 3.1 Stage pressures: `train.stage_pressures`

With N stages and a fractional pressure drop f in each cooler, the stages must multiply up to:

$$P_{out} = P_{in}\,(1-f)^N \prod_i r_i \qquad\Rightarrow\qquad r = \left(\frac{P_{out}}{P_{in}(1-f)^N}\right)^{1/N}\ \text{(equal ratios, the default)}$$

At the end of this fill (4,175 psig, 7 stages) r = 2.265. If the tank is still below the suction
pressure, all ratios are 1. The compressor "idles" and gas flows straight through (THEORY 4.1).

### 3.2 One stage: `train.stage` (or `train.stage_polytropic`)

1. The ideal stage keeps entropy constant: $h_{2s} = h(P_2, s_1)$ (via `T_from_Ps`).
2. A real stage needs more work. The isentropic efficiency is the ratio of ideal to actual work:
   $h_2 = h_1 + (h_{2s} - h_1)/\eta_s$.
3. The discharge temperature is $T_2 = T(P_2, h_2)$ (via `T_from_Ph`).

In stage 1 of this run: 77.5 kJ/kg ideal, 103.3 kJ/kg actual (η_s = 0.75), and the gas leaves at
122.5 °C.

With `efficiency_type: polytropic`, the efficiency applies to every tiny step instead. The
stage is integrated along its path as $dh/d\ln P = P/(\rho\,\eta_p)$. The same number then means
a lower isentropic efficiency (THEORY 4.2; the "what changes when" table shows +3.4 % work).

### 3.3 Coolers: `train.cooler`

The gas is cooled to the set outlet temperature and loses a fraction f of its pressure:
$P_{out} = (1-f)P_{in}$, and the heat removed per kg is $q = h_{in} - h(P_{out}, T_{set})$. If the gas
is already cooler than the set point the cooler does nothing (it never heats). The last cooler is
the aftercooler. Its outlet is the gas that enters the tank.

### 3.4 Power and efficiencies: inside `train.run_train`

- Shaft power: $\dot W_{shaft} = \dot m \sum_i (h_{2,i} - h_{1,i})$.
- Electric power: $\dot W_{elec} = \dot W_{shaft} / (\eta_{mech}\,\eta_{motor})$.
- The difference is reported as motor and mechanical losses.
- **Isothermal reference** (`train.isothermal_work`): the least work any compressor could use,
  compressing at constant suction temperature:
  $w_{iso} = [h(P_{out},T_{in}) - h(P_{in},T_{in})] - T_{in}[s(P_{out},T_{in}) - s(P_{in},T_{in})]$.
  - Overall isothermal efficiency = $\dot W_{iso}/\dot W_{shaft}$ (or $/\dot W_{elec}$).
  - Train isentropic efficiency = the work-weighted average of the stages (decided at Gate 0).

### 3.5 How many stages: `train.auto_stages`

Try N = 1, 2, 3, ... and keep the first N whose hottest discharge stays under the limit (150 °C)
and whose ratio stays under the maximum (4). For air to 288.9 bar that is 7 stages. The ratio
limit alone would allow 4 stages; the temperature limit binds. `train.stage_sweep` runs the same
loop and keeps every N, for the sweep plot.

File: [train.py](../src/compfill/train.py).

## 4. The tank over time

**Plain words.** The tank is a fixed box. Gas flows in and carries its enthalpy, which is its
internal energy plus the "push work" needed to shove it in. That push work is why filling heats
the gas even with no compressor. The gas trades heat with the wall, and the wall with the room.
Three numbers describe the tank at any moment: gas mass m, gas internal energy U, and wall
temperature T_w (THEORY 5).

$$\frac{dm}{dt} = \dot m_{in}, \qquad \frac{dU}{dt} = \dot m_{in}\,h_{in} + \dot Q_{gw}, \qquad m_w c_w\frac{dT_w}{dt} = -\dot Q_{gw} + \dot Q_{aw}$$

$$\dot Q_{gw} = h_{in}A_{in}(T_w - T_g), \qquad \dot Q_{aw} = h_{out}A_{out}(T_{amb} - T_w)$$

- `fill._rhs_factory` builds the function that returns these derivatives. The solver
  (`scipy.integrate.solve_ivp`, method LSODA, relative tolerance 10⁻⁷) calls it thousands of
  times.
- Inside it, `fill._Gas` turns (m, U) into the gas state: ρ = m/V, u = U/m, then
  $T_g = T(\rho, u)$ (by `T_from_rhou`) and $P = P(\rho, T_g)$. It remembers the last answer as the
  next starting guess.
- The supply is asked what is coming in at the current tank pressure.
  - `fill.CompressorSupply.__call__` runs the whole train (section 3) and returns the flow, the
    aftercooler outlet enthalpy $h_{in}$, the shaft and electric power and the cooler duties.
  - `fill.ReservoirSupply` (mode B) returns the reservoir enthalpy. A valve conserves enthalpy.
    It also returns a fixed flow, or the flow through a real-gas orifice (`orifice.Orifice`).
- The same state vector also carries running totals: shaft and electric energy, cooler heats,
  heat to the wall and to the air, mass in, enthalpy in, isothermal work. They are integrated
  alongside the tank, so the totals are exact integrals, not sums of samples. They feed the
  energy balance (section 7).
- **Stopping.** An event function watches $P - P_{target}$ (or $m - m_{target}$ for overfill). The
  solver stops exactly where it crosses zero.
- **Fixed hardware.** In mode A the stage count is fixed before the fill, at the end-of-fill
  pressure (`CompressorSupply.bind`). Only the ratios change during the fill. A real compressor
  does not add stages halfway through.
- **Output sampling.** After the solve, `fill._sample` evaluates the solution at evenly spaced
  times. At each point it reruns the full phase checks and the full train, for the history plot
  and CSV.

File: [fill.py](../src/compfill/fill.py).

## 5. Heat transfer and the wall

- **Geometry** (`tank.Tank`): the inner area follows from the volume and L/D, treating the
  tank as a flat-ended cylinder. It can also be given directly. 50 L at L/D = 3 gives 0.843 m².
- **Wall heat capacity**: $\sum$ mass × cp over the layers (`Tank.heat_capacity`). The cp values
  come with their sources (`tank.WALL_MATERIALS`). One temperature for the whole wall is
  reasonable only if heat crosses the wall faster than it leaves it; `Tank.biot_warnings`
  checks this when thickness and conductivity are given.
- **Coefficients** (`fill._h_in`):
  - Default: constants from Woodfield et al. 2008. 500 W/(m² K) during the fill, 250 after,
    4.5 outside.
  - Alternative: the Woodfield 2007 correlation (`heat.woodfield2007`). It combines forced
    convection from the inlet jet with natural convection, and uses Daney's natural-convection
    form after the fill (`heat.daney1976`).
  - Test 6 (Johnson et al. 2015) showed the constant 500 is too high for a plastic-lined tank
    (THEORY 7.4).

Files: [tank.py](../src/compfill/tank.py), [heat.py](../src/compfill/heat.py).

## 6. After the fill: settle, and the overfill trick

**Settle** (still in `fill.run_fill`): a second integration with no inflow and the "after
filling" coefficient. The gas cools toward ambient through the wall. It stops when the gas is
within 0.1 K of ambient, or after `settle_max`. Here that takes 16.7 h, mostly because heat
leaves the outside of the wall slowly.

The **settled pressure** does not need that integration at all. The mass is fixed, so the
final state is "this density at ambient temperature": $P_{settled} = P(\rho_{end}, T_{amb})$, one
`state_DT` call.

**Overfill** (`fill.overfill`), because this case's target is the settled pressure:
1. After cooling, the tank holds a fixed mass at ambient temperature, so the mass needed is
   known in advance: $m_{target} = \rho(P_{target}, T_{amb})\,V$ = 13.64 kg.
2. The fill runs until it holds that mass. The pressure at that moment, 4,175 psig, is the
   answer.
3. No trial and error is needed. With auto stages the stage count is then re-checked at that
   higher pressure (one re-run if it changes).

## 7. Checking the books: `balance.close`

**Plain words.** Every joule must be accounted for. The system is compressor + coolers + tank
gas + wall, from the suction flange to the room:

$$E_{elec} + H_{suction} = \Delta U_{gas} + \Delta U_{wall} + Q_{ic} + Q_{ac} + Q_{loss} - Q_{aw}$$

- The residual, as a fraction of the electric energy, must be under 0.5 % (MISSION). In
  practice it is round-off (about 10⁻¹⁴), because the totals are integrated with the very same
  numbers as the tank.
- The mass balance ($m_{end} - m_0 = m_{in}$) is checked too, and so is the integrated U against
  the equation of state's u at the end state.
- This catches bookkeeping bugs. It cannot show that the model matches a real machine; the
  verification tests do that.

**The Sankey diagram** (`balance.sankey_flows`, `plots.fig_sankey`) uses the same numbers:
- electricity → shaft work + losses;
- shaft work → intercoolers + aftercooler + wall + air + "stored in the gas".

"Stored in the gas" is $\Delta U_{gas} - H_{suction}$, which does not depend on the arbitrary zero
of enthalpy (THEORY 8).

File: [balance.py](../src/compfill/balance.py).

## 8. Reporting

- `report.key_outputs` collects every MISSION §4 output: fill time, masses (kg and standard m³),
  pressures, temperatures, Z, energies, specific energy, cooler duties, efficiencies and balance
  residuals.
- `runner.markdown` writes them, with the input table and per-stage table, to `report.md`.
- `runner.write_outputs` also writes `summary.json`, `history.csv` and the figures:
  - history (`report.plot_history`);
  - stages (`report.plot_stages`);
  - T–s diagram (`report.plot_ts`);
  - Sankey (`report.plot_sankey`);
  - sweep (`report.plot_sweep`).
- The app ([app/streamlit_app.py](../app/streamlit_app.py)) builds the same case dictionary from
  its sidebar and calls the same `runner.run`. It draws interactive versions of the figures
  ([plots.py](../src/compfill/plots.py)). "Download case as YAML" gives you the file the CLI would
  need to reproduce it.

Files: [report.py](../src/compfill/report.py), [runner.py](../src/compfill/runner.py),
[cli.py](../src/compfill/cli.py).

---

## Where to look when you want to know...

| Question | Look at |
|---|---|
| where an input's value came from | the report's first table; `case.DEFAULTS`; `compfill validate` |
| why a run stopped with "two-phase" | `props.Fluid.check_phase`; THEORY 2.4 |
| how hot each stage gets during the fill | `history.csv` columns `T_d1_C ... T_dN_C`; `fill._sample` |
| how the stage count was chosen | `train.auto_stages`; "number of stages" in the report says at which pressure |
| what a knob does to the results | [WHAT_CHANGES_WHEN.md](WHAT_CHANGES_WHEN.md) |
| whether the physics is right | the tests in `tests/` and their plots in `reports/verification/`; THEORY 10 |
| what CoolProp does badly | RECON §3 (hangs, silent errors, phase traps) |
