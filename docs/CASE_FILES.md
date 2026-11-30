# Case files (YAML): every key

A case file describes one run. The CLI (`compfill run case.yaml`) and the app ("Download case
as YAML") read and write the same format. The parser is
[src/compfill/case.py](../src/compfill/case.py); working examples are in
[examples/](../examples/).

## Rules

- **Every dimensional value carries its unit**, as a string: `3500 psig`, `20 C`, `50 L`,
  `300 SLPM`. A bare number for a pressure, temperature, volume, mass, flow, time or length
  is an error. A guessed unit is worse than an error.
- Bare numbers are allowed only where the unit is fixed by the key:
  - efficiencies (0–1);
  - pressure drop fraction (0–1);
  - ratios;
  - heat transfer coefficients in W/(m² K);
  - specific heat in J/(kg K);
  - mole fractions.
- **Anything you leave out takes a documented default.** The run's report lists every input
  with its source: `user`, a citation, or `assumed`. Run `compfill validate case.yaml` to see
  that list without running.
- Comments (`# ...`) are encouraged: say where your numbers come from.

## Units accepted

| Quantity | Units |
|---|---|
| pressure, absolute | `Pa`, `kPa`, `MPa`, `bar`, `bara`, `psia`, `psi` (= psia), `atm` |
| pressure, gauge (+ 101.325 kPa) | `barg`, `psig`, `kPag`, `MPag` |
| temperature | `K`, `C`, `F` (also `°C`, `°F`, `degC`, `degF`) |
| volume | `m3`, `L`, `l`, `ft3`, `gal` (US) |
| mass | `kg`, `g`, `lb` |
| mass flow | `kg/s`, `g/s`, `kg/min`, `kg/h`, `lb/min`, `lb/h` |
| standard volumetric flow (at the `reference` conditions) | `SLPM`, `L/min`, `SCFM`, `ft3/min`, `Nm3/h`, `Sm3/h`, `m3/h`, `m3/s` |
| time | `s`, `min`, `h` |
| length | `m`, `cm`, `mm`, `in` |
| area | `m2`, `cm2`, `mm2`, `in2` |

A standard flow is converted to mass flow with the real-gas density at the reference conditions.
The report shows the mass flow it implies.

## Top level

| Key | Meaning | Default |
|---|---|---|
| `name` | title for reports | "unnamed case" |
| `gas` | see [Gas](#gas) | required |
| `backend` | `HEOS` (reference equations), `PR` (Peng-Robinson), `ideal` (constant cp ideal gas) | `HEOS` |
| `reference` | standard conditions for SLPM/SCFM etc.: a preset name, or `{T: 15 C, P: 1 atm}` | `CGA_US` (70 °F, 1 atm; Gate 0) |
| `units` | display units of the report: `{pressure: psig, temperature: F}` | bar, C |
| `mode` | `A` compressor fill · `B` reservoir (cascade) fill · `T` supply at a given temperature · `train` steady-state compressor only | required |
| `ambient_temperature` | room air around the tank | 20 C (assumed, Gate 0) |

Reference presets:
- `CGA_US`: 70 °F, 1 atm.
- `ISO1217`: 20 °C, 100 kPa.
- `normal_DIN1343`: 0 °C, 1 atm.
- `IUPAC_STP`: 0 °C, 100 kPa.
- `NIST_NTP`: 20 °C, 1 atm.
- `US_60F`: 60 °F, 14.7 psia.

Sources are in [units.py](../src/compfill/units.py) and RECON §5.

## Gas

- A name: `N2`, `O2`, `Ar`, `CO2`, `H2`, `CH4`, `He`, `air`, or any CoolProp fluid name.
  `air` is CoolProp's pseudo-pure air (Lemmon et al. 2000).
- `air_mix`: air as a mixture, N2 0.7812 / O2 0.2096 / Ar 0.0092. Use this with `PR`, which has
  no pseudo-pure air.
- A mixture by mole fraction: `{N2: 0.68, O2: 0.32}`. The fractions must sum to 1.

The tool stops with a message if any state would be liquid or two-phase (THEORY 2.4).

## `compressor` (modes A and train)

| Key | Meaning | Default |
|---|---|---|
| `suction_pressure` | inlet pressure | 1 atm (assumed) |
| `suction_temperature` | inlet temperature | 20 C (assumed) |
| `flow` | mass or standard volumetric flow (constant through the fill) | required |
| `stages` | a number, or `auto` (fewest stages that respect `discharge_limit` and `max_ratio`) | auto |
| `efficiency` | stage efficiency | 0.75 (assumed) |
| `efficiency_type` | `isentropic` or `polytropic` | isentropic |
| `eta_mech`, `eta_motor` | mechanical and motor efficiencies | 0.95, 0.92 (assumed) |
| `intercooler_outlet`, `aftercooler_outlet` | gas temperature leaving each cooler | 30 C (assumed) |
| `cooler_pressure_drop` | fraction of pressure lost in each cooler | 0.01 (assumed, Gate 0) |
| `ratios` | manual stage ratios: N−1 values (the last stage closes the chain), or N values at the design pressure | equal ratios |
| `discharge_limit` | flag (and, in auto mode, avoid) discharges hotter than this | 150 C (assumed, Gate 0) |
| `max_ratio` | largest ratio allowed per stage in auto mode | 4 (assumed, Gate 0) |

In mode A the stage count is fixed for the whole fill, chosen at the end-of-fill pressure (the
"design pressure"). The ratios shrink and grow with the tank pressure (THEORY 6.2).

## `reservoir` (mode B)

| Key | Meaning | Default |
|---|---|---|
| `pressure`, `temperature` | the source bank (constant) | required |
| `flow` | a fixed mass or standard flow, **or** | — |
| `orifice_diameter` + `Cd` | a real-gas isentropic orifice; the flow falls as the tank pressure rises | Cd 0.8 (assumed, Gate 0) |

## `supply` (mode T)

`temperature` and `flow`: gas arrives at this temperature at the tank pressure. There is no
compressor. Used to reproduce published fills where the inlet temperature was measured.

## `tank`

| Key | Meaning | Default |
|---|---|---|
| `volume` | internal volume | required |
| `L_over_D` | length / diameter, used to work out the inner area | 3 (assumed, Gate 0) |
| `inner_area`, `outer_area` | give them directly instead | from volume and L/D |
| `wall` | list of layers, see below | none (zero heat capacity) |
| `initial_pressure` | gas in the tank at the start | 1 atm (assumed) |
| `initial_temperature` | gas at the start | = ambient |
| `wall_initial_temperature` | wall at the start | = initial gas temperature |

Each wall layer is `{material: ..., mass: 60 kg, mass_source: "where the mass comes from"}`.
You can also give `cp: 469` (J/(kg K)) instead of, or to override, the material. Optional
`thickness` and `conductivity` turn on a check that the wall is thin enough to treat as one
temperature (Biot number).

Materials and their cp (sources in [tank.py](../src/compfill/tank.py)):
- `stainless_304`: 469.
- `steel_CrMo`: 469, assumed equal to 304.
- `aluminium_6061`: 954.
- `Woodfield2008_Al_liner`: 896.
- `Woodfield2008_CFRP`: 799.

## `heat_transfer`

| Key | Meaning | Default |
|---|---|---|
| `model` | `constant` or `woodfield2007` (correlation; needs `inlet_diameter`, optional `height`) | constant |
| `h_in_fill`, `h_in_settle` | gas-to-wall coefficient during and after the fill, W/(m² K) | 500, 250 (Woodfield 2008) |
| `h_out` | wall-to-air coefficient, W/(m² K) | 4.5 (Woodfield 2008) |

The Woodfield values were inferred for hydrogen in Type 3 tanks. For other gases and tanks they
are a starting point, not a measurement (THEORY 7.4). Test 6 found an effective 73–103 W/(m² K)
for a plastic-lined tank.

## `fill`

| Key | Meaning | Default |
|---|---|---|
| `target_pressure` | where to stop | required |
| `target_is` | `end_of_fill` (stop there) or `settled` (overfill: stop at the pressure that cools down to the target) | end_of_fill |
| `adiabatic` | no gas–wall heat flow during the fill (bounding case) | false |
| `settle` | run the cool-down after the fill | true |
| `settle_max` | give up the cool-down after this long | 24 h |
| `rtol` | solver relative tolerance | 1e-7 |
| `n_out` | saved points per phase (plots, CSV) | 300 |

In mode `train`, `target_pressure` is the delivered pressure.

## `sweep`

`sweep: {stages: [3, 8]}` adds a stage-count sweep at the end-of-fill (or delivered) pressure:
energy and hottest discharge for each N. The command `compfill sweep` does the same on its own.

## A complete example

```yaml
# Breathing-air style fill: compressor (mode A) into a 50 L steel cylinder.
name: Air to 3,500 psig settled, 50 L steel cylinder, 300 SLPM
gas: air
reference: CGA_US            # 70 °F, 1 atm: what "300 SLPM" means
units: {pressure: psig, temperature: C}
mode: A
compressor:
  suction_pressure: 1 atm
  suction_temperature: 20 C
  flow: 300 SLPM
  stages: auto
  efficiency: 0.75           # isentropic, assumed
  discharge_limit: 150 C
tank:
  volume: 50 L
  wall:
    - {material: steel_CrMo, mass: 60 kg, mass_source: assumed}
  initial_pressure: 1 atm
ambient_temperature: 20 C
fill:
  target_pressure: 3500 psig
  target_is: settled         # overfill solver
sweep: {stages: [3, 8]}
```
