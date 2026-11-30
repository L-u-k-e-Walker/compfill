# Air train, 1 atm to 3,500 psig, steady state

*Estimation and learning tool, not for pressure-vessel or safety-critical design. Lumped tank gas and wall (no temperature gradients), quasi-steady compressor, no valve or line dynamics, dry single-phase gas only.*

- Mode: steady-state compressor train
- Gas: air, property model HEOS
- Standard reference conditions: CGA_US: 21.11 °C, 101.325 kPa (US industrial gases, 70 °F and 14.696 psia; CGA Handbook of Compressed Gases as cited by Wikipedia 'Standard cubic foot' (secondary))
- Target: delivered pressure

## Inputs and their sources

| input | value | source |
|---|---|---|
| gas | air | user |
| backend | HEOS | default (THEORY 2.1) |
| reference | CGA_US | Gate 0 decision 2 |
| units.pressure | bar | default |
| units.temperature | C | default |
| mode | train | user |
| ambient_temperature | 20 C | assumed, approved at Gate 0 |
| compressor.efficiency_type | isentropic | default |
| compressor.efficiency | 0.75 | assumed (typical-order value, no source) |
| compressor.eta_mech | 0.95 | assumed |
| compressor.eta_motor | 0.92 | assumed |
| compressor.intercooler_outlet | 30 C | assumed (30 °C) |
| compressor.aftercooler_outlet | 30 C | assumed (30 °C) |
| compressor.cooler_pressure_drop | 0.01 | assumed, approved at Gate 0 (1 % per cooler) |
| compressor.discharge_limit | 150 C | assumed, approved at Gate 0 (150 °C) |
| compressor.max_ratio | 4.0 | assumed, approved at Gate 0 (4.0) |
| compressor.stages | auto | user |
| compressor.suction_pressure | 1 atm | assumed |
| compressor.suction_temperature | 20 C | assumed |
| compressor.flow | 100 SLPM | user |
| (implied mass flow) | 2 g/s | 100 SLPM at CGA_US: 21.11 °C, 101.325 kPa (US industrial gases, 70 °F and 14.696 psia; CGA Handbook of Compressed Gases as cited by Wikipedia 'Standard cubic foot' (secondary)) |
| fill.target_pressure | 3500 psig | user |

## Results

| Output | Value | Unit |
|---|---|---|
| number of stages | 7 |  |
| stage ratio | 2.209 | – |
| delivered pressure | 242.33 | bar a |
| hottest discharge | 132.89 | °C |
| discharge limit | 150.00 | °C |
| shaft power | 1.451 | kW |
| electric power | 1.66 | kW |
| specific electric energy | 0.2306 | kWh/kg |
| specific electric energy per standard m³ (CGA_US) | 0.2767 | kWh/m³ |
| intercooler duty | 1.258 | kW |
| aftercooler duty | 0.2484 | kW |
| train isentropic efficiency | 0.75 | – |
| overall isothermal efficiency, shaft | 0.6333 | – |
| overall isothermal efficiency, electric | 0.5535 | – |

Per stage:

| stage | ratio | P suction bar a | T suction °C | P discharge bar a | T discharge °C | isentropic work kJ/kg | actual work kJ/kg | power kW | η_s | cooler duty kW |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2.209 | 1.013 | 20.0 | 2.238 | 119.0 | 74.83 | 99.77 | 0.1995 | 0.750 | 0.1800 |
| 2 | 2.209 | 2.216 | 30.0 | 4.894 | 132.3 | 77.39 | 103.19 | 0.2064 | 0.750 | 0.2075 |
| 3 | 2.209 | 4.846 | 30.0 | 10.7 | 132.4 | 77.41 | 103.21 | 0.2064 | 0.750 | 0.2089 |
| 4 | 2.209 | 10.6 | 30.0 | 23.41 | 132.5 | 77.47 | 103.29 | 0.2066 | 0.750 | 0.2120 |
| 5 | 2.209 | 23.17 | 30.0 | 51.19 | 132.7 | 77.66 | 103.55 | 0.2071 | 0.750 | 0.2184 |
| 6 | 2.209 | 50.67 | 30.0 | 111.9 | 132.9 | 78.37 | 104.49 | 0.2090 | 0.750 | 0.2310 |
| 7 | 2.209 | 110.8 | 30.0 | 244.8 | 132.2 | 81.10 | 108.13 | 0.2163 | 0.750 | 0.2484 |

## Stage-count sweep (equal ratios, at the end-of-fill / delivered pressure)

| N | ratio | T_d_max_C | spec_elec_kWh_kg | eta_iso_elec | meets_T_lim | meets_r_max |
|---|---|---|---|---|---|---|
| 1 | 241.58 | 1311 | 0.4663 | 0.2738 | False | False |
| 2 | 15.62 | 499.80 | 0.3082 | 0.4141 | False | False |
| 3 | 6.27 | 307.98 | 0.2685 | 0.4754 | False | False |
| 4 | 3.972 | 225.61 | 0.2509 | 0.5089 | False | True |
| 5 | 3.021 | 180.28 | 0.241 | 0.5297 | False | True |
| 6 | 2.517 | 152.12 | 0.2348 | 0.5436 | False | True |
| 7 | 2.209 | 132.89 | 0.2306 | 0.5535 | True | True |
| 8 | 2.003 | 118.86 | 0.2276 | 0.5608 | True | True |
