# compfill

**Multistage compression and high-pressure tank filling, with real-gas properties.**

> To get gas of composition X from inlet conditions to pressure P in a tank of volume V at
> flow F: how many compressor stages do I need, how much work and cooling does it take, how hot
> does everything get, how long does it take, and how much gas do I actually end up with after
> it cools?

compfill answers that with CoolProp reference equations of state. It comes as a Python
package, a command-line tool driven by YAML case files, and a Streamlit app.

> [!WARNING]
> **An estimation and learning tool, not for pressure-vessel or safety-critical design.**
> - **Lumped model:** one gas temperature and one wall temperature (no gradients inside the
>   tank or across the wall).
> - **Compressor:** quasi-steady, recomputed at every instant from the current tank pressure,
>   with no inertia or valve dynamics.
> - **Not modelled:** valve and line dynamics, pressure losses in pipes, kinetic energy of the
>   jet.
> - **Gas only:** dry, single-phase gas. The run stops with a message if anything would
>   condense.
> - **Heat transfer:** the default coefficients are published values for hydrogen tanks (cited)
>   and are only a starting point for other tanks. See [docs/THEORY.md](docs/THEORY.md) §0 and §7.

## What a run gives you

- **Fill:**
  - fill time;
  - gas mass (kg and standard m³);
  - end-of-fill and settled pressure and temperature;
  - compressibility Z;
  - wall temperature;
  - the cool-down after the fill.
- **Per stage:** ratio, suction and discharge P and T, isentropic and actual work, power,
  cooler duty, and the hottest discharge against your limit.
- **Totals:**
  - shaft and electric energy (kWh);
  - specific energy (kWh/kg and kWh per standard m³);
  - heat removed by intercoolers and aftercooler;
  - heat into the tank wall and to the air.
- **Efficiencies:** per-stage and train isentropic, overall isothermal, mechanical × motor.
- **Energy balance:** electric in = stored + rejected + losses, with the residual reported
  (required < 0.5 %; in practice round-off, ~10⁻¹⁴, because the totals are integrated alongside the tank).
- **Plots:**
  - P, T, mass and power against time;
  - per-stage bars;
  - a T–s diagram of the train;
  - a Sankey diagram of where the energy went;
  - energy and discharge temperature against the number of stages.
- **Inputs table:** every input with its source: yours, a citation, or "assumed".

Gases: N2, O2, Ar, CO2, H2, CH4, He, air (pseudo-pure or as a N2/O2/Ar mixture), and mixtures
by mole fraction. Property models: `HEOS` (default), `PR` (Peng-Robinson), `ideal`.

Fill modes:
- **A**, compressor: constant flow; the stage ratios follow the tank pressure.
- **B**, cascade: from a high-pressure bank through a valve or orifice, with no compressor.
- **T**, supply temperature: gas at a given temperature (for comparing with measured fills).
- **train**: steady-state compressor only.

Targets: an end-of-fill pressure, or a settled pressure (the overfill solver finds how far to
overfill).

## Install

**conda / mamba (Linux, macOS, Windows):**

```bash
cd compfill
mamba env create -f environment.yml      # or: conda env create -f environment.yml
conda activate fill
pip install -e . --no-deps               # puts the `compfill` command on your path
```

**Plain Python 3.12 with pip (e.g. Windows without conda):**

```bash
cd compfill
python -m venv .venv
.venv\Scripts\activate                   # Linux/macOS: source .venv/bin/activate
pip install -r requirements.txt
pip install -e . --no-deps
```

Both pin the versions the code is tested with (CoolProp 8.0.0, numpy, scipy, pandas,
matplotlib, plotly, streamlit, PyYAML, pytest).

Check the install with `python -m pytest -q`. That runs 80 tests in about a minute.

## Use it

### The app

```bash
compfill app                             # or: streamlit run app/streamlit_app.py
```

Pick an example under "Start from example", change anything in the sidebar, press **Run**.
- **Tabs:** summary, time history, stages, T–s, Sankey, stage sweep, inputs and their sources,
  and the full report.
- **Units:** switching pressure or temperature units converts the inputs; the results don't
  change.
- **Download case as YAML:** saves exactly what you set up, as a file the CLI can run.

### The command line

```bash
compfill examples                                    # list the example cases
compfill validate examples/h2_350bar/case.yaml       # every input, its value and its source
compfill run examples/h2_350bar/case.yaml            # → runs/h2_350bar/ (report.md, CSV, figures)
compfill run my_case.yaml --out results/ --stages 3 8
compfill sweep examples/air_train_sweep/case.yaml --stages 1 8
```

Errors (missing input, no unit, a gas that would condense) print one line,
`compfill: error: ...`, and exit with code 2.

### Case files

Every dimensional value carries its unit; anything you leave out takes a documented default:

```yaml
name: Air to 3,500 psig settled, 50 L steel cylinder, 300 SLPM
gas: air
reference: CGA_US            # what a "standard litre" means: 70 °F, 1 atm
units: {pressure: psig, temperature: C}
mode: A                      # compressor fill
compressor:
  flow: 300 SLPM
  stages: auto               # fewest stages with every discharge under the limit
  efficiency: 0.75
  discharge_limit: 150 C
tank:
  volume: 50 L
  wall:
    - {material: steel_CrMo, mass: 60 kg, mass_source: assumed}
fill:
  target_pressure: 3500 psig
  target_is: settled         # overfill so it cools down to 3,500 psig
```

All keys, units and defaults: [docs/CASE_FILES.md](docs/CASE_FILES.md).

### From Python

```python
from compfill.props import make_fluid
from compfill.train import TrainSpec, run_train
from compfill.tank import Tank, WallLayer
from compfill.fill import CompressorSupply, FillCase, run_fill, overfill
from compfill.units import pressure_to_SI

air = make_fluid("air")                      # HEOS; make_fluid("air_mix", "PR"); make_fluid("air", "ideal")

# steady-state train: 1 atm, 20 °C -> 200 bar, 4 stages, 6 g/s (SI units throughout)
tr = run_train(air, TrainSpec(N=4, eta=0.75), 101325, 293.15, 200e5, m_dot=0.006)
print(tr.stage_table())                      # pandas DataFrame, one row per stage
print(tr.W_elec, tr.eta_iso_elec)            # 5180 W, 0.513

# transient fill
tank = Tank(V=0.050, layers=[WallLayer(mass=60, material="steel_CrMo")])
supply = CompressorSupply(P_in=101325, T_in=293.15, m_dot=0.006, spec=TrainSpec(eta=0.75), N="auto")
case = FillCase(fluid=air, tank=tank, supply=supply, P_target=pressure_to_SI(3500, "psig"),
                P0=101325, T0=293.15)
res = run_fill(case)                         # overfill(case) for a settled target
print(res.t_fill / 60, res.P_settled_inf / 1e5)   # 33.1 min, settles to 207.7 bar
```

Or run a case file: `from compfill import case, runner;
rr = runner.run(case.load_case("my_case.yaml")); runner.summary(rr)`.

## Examples

Seven cases in [examples/](examples/README.md), each with its case file and saved output:

| Example | Shows | Result |
|---|---|---|
| `air_3500psig` | compressor fill, overfill solver, psig output | fill to 4,175 psig → cools to 3,500 psig; 7 stages; 37.7 min |
| `air_train_sweep` | steady-state train and stage sweep | 7 stages needed for 150 °C; 0.231 kWh/kg |
| `n2_cascade` | 300 bar bank through a 1 mm orifice, no compressor | 200 bar in 41 s, settles to 172 bar |
| `nitrox32_scuba` | N2/O2 mixture | 232 bar in 22.6 min, settles to 211 bar |
| `co2_gas_fill` | CO2 kept below condensation, strong real-gas effect (Z = 0.75) | settles to 41.8 bar |
| `co2_condenses` | stops on purpose: the gas would condense while cooling | clean two-phase message, exit code 2 |
| `h2_350bar` | H2 into a Type 3 tank | 350 bar in 8.1 min, 4 stages, settles to 305 bar |

## How it works, and how far to trust it

- **[docs/HOW_IT_WORKS.md](docs/HOW_IT_WORKS.md):** a walkthrough of one run through the
  code, with each equation next to the function that implements it.
- **[docs/THEORY.md](docs/THEORY.md):** every equation, symbol, assumption, limitation and
  source; the reference.
- **[docs/WHAT_CHANGES_WHEN.md](docs/WHAT_CHANGES_WHEN.md):** what each knob does to work,
  temperatures, fill time and settled pressure. Each direction was predicted, then confirmed
  by a test, and the wrong predictions are explained.
- **[docs/CASE_FILES.md](docs/CASE_FILES.md):** the YAML reference.
- **[docs/RECON.md](docs/RECON.md):** what was checked before building: CoolProp mixture
  support and failure modes (hangs, silent wrong answers, phase traps), standard-condition
  conventions, heat transfer data and their sources.
- **Development record:** [docs/LOG.md](docs/LOG.md) (dated notes),
  [docs/STATUS.md](docs/STATUS.md), and [docs/MISSION.md](docs/MISSION.md) (the brief).

### Verification

All automated (`python -m pytest -q`), with plots in [reports/verification/](reports/verification/):

| Test | What it checks |
|---|---|
| 1 | ideal-gas single stage: $T_2 = T_1 r^{(k-1)/k}$ and the analytic work; polytropic and isothermal formulas |
| 2 | ideal gas, N stages with perfect intercooling: an optimiser confirms equal ratios minimise work |
| 3 | adiabatic fill of an evacuated tank from a constant-enthalpy ideal-gas source ends at $T = k\,T_{in}$; the orifice matches the compressible-flow formula |
| 4 | real gas reduces to ideal gas at low pressure |
| 5 | energy and mass conservation in every mode; overfill settles to its target; HEOS vs PR for air and N2 (PR stores 2.7–3.2 % more) |
| 6 | Johnson et al. 2015 (Sandia, IJHE 40) measured hydrogen fills: initial masses from the EOS within 0.7 % (cases 4–5); the measured peak temperature of case 4 lies between the model's adiabatic and h = 500 W/(m² K) bounds ([studies/test6_johnson2015](studies/test6_johnson2015/)) |
| — | case files, CLI, app (driven headlessly), and the "what changes when" table |

Studies with their figures:
- [studies/gate1_air_sweep](studies/gate1_air_sweep/): stage-count sweep, air to 3,500 psig.
- [studies/gate2_air_fill](studies/gate2_air_fill/): one full fill with every output.
- [studies/test6_johnson2015](studies/test6_johnson2015/): the measured hydrogen fills.
- [studies/what_changes_when](studies/what_changes_when/): one knob at a time.

## Layout

```
src/compfill/     the package: props, units, train, tank, heat, orifice, fill, balance,
                  case, runner, report, plots, cli
app/              Streamlit app
examples/         case files + saved outputs
studies/          gate studies, the Sandia comparison, the what-changes-when study
tests/            pytest suite
docs/             THEORY, HOW_IT_WORKS, WHAT_CHANGES_WHEN, CASE_FILES, RECON, LOG, STATUS, MISSION
recon/            Phase 0 scripts that probed CoolProp
reports/          verification plots
```

Data and correlations are public, with their sources cited in the code and THEORY. No
proprietary equipment data is used.
