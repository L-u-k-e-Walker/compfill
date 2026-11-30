# Air to 3,500 psig settled, 50 L steel cylinder, 300 SLPM

*Estimation and learning tool, not for pressure-vessel or safety-critical design. Lumped tank gas and wall (no temperature gradients), quasi-steady compressor, no valve or line dynamics, dry single-phase gas only.*

- Mode: compressor fill (mode A)
- Gas: air, property model HEOS
- Standard reference conditions: CGA_US: 21.11 °C, 101.325 kPa (US industrial gases, 70 °F and 14.696 psia; CGA Handbook of Compressed Gases as cited by Wikipedia 'Standard cubic foot' (secondary))
- Fill target: settled pressure (overfill solver)

## Inputs and their sources

| input | value | source |
|---|---|---|
| gas | air | user |
| backend | HEOS | user |
| reference | CGA_US | user |
| units.pressure | psig | user |
| units.temperature | C | user |
| mode | A | user |
| ambient_temperature | 20 C | user |
| compressor.efficiency_type | isentropic | default |
| compressor.efficiency | 0.75 | user |
| compressor.eta_mech | 0.95 | assumed |
| compressor.eta_motor | 0.92 | assumed |
| compressor.intercooler_outlet | 30 C | user |
| compressor.aftercooler_outlet | 30 C | user |
| compressor.cooler_pressure_drop | 0.01 | assumed, approved at Gate 0 (1 % per cooler) |
| compressor.discharge_limit | 150 C | user |
| compressor.max_ratio | 4.0 | assumed, approved at Gate 0 (4.0) |
| compressor.stages | auto | user |
| compressor.suction_pressure | 1 atm | user |
| compressor.suction_temperature | 20 C | user |
| compressor.flow | 300 SLPM | user |
| (implied mass flow) | 6.0001 g/s | 300 SLPM at CGA_US: 21.11 °C, 101.325 kPa (US industrial gases, 70 °F and 14.696 psia; CGA Handbook of Compressed Gases as cited by Wikipedia 'Standard cubic foot' (secondary)) |
| fill.target_pressure | 3500 psig | user |
| tank.wall[0] | 60 kg of steel_CrMo, cp 469 J/(kg K) | mass: assumed; cp: assumed equal to 304 stainless (no open source found for Cr-Mo cylinder steel) |
| tank.volume | 50 L | user |
| tank.L_over_D | 3 | user |
| heat_transfer.h_in_fill | 500.0 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.h_in_settle | 250.0 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.h_out | 4.5 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.model | constant | default (THEORY 7.4) |
| tank.inner_area (used) | 0.8428 m2 | cylinder with flat ends, L/D = 3.0 (assumed) |
| tank.initial_pressure | 1 atm | user |
| tank.initial_temperature | 20 C | user |
| fill.target_is | settled | user |
| fill.adiabatic | False | default |
| fill.settle | True | default |
| fill.settle_max | 24 h | default |
| fill.rtol | 1e-07 | default |
| fill.n_out | 300 | default |

## Results

| Output | Value | Unit |
|---|---|---|
| fill time | 37.73 | min |
| final mass | 13.64 | kg |
| final mass as standard volume (CGA_US) | 11.37 | m³ |
| mass added | 13.58 | kg |
| end-of-fill pressure | 4175 | psig |
| end-of-fill gas temperature | 57.83 | °C |
| end-of-fill Z | 1.114 | – |
| end-of-fill wall temperature | 56.57 | °C |
| settled pressure (fully cooled to ambient) | 3500 | psig |
| pressure at end of settle phase | 3502 | psig |
| gas temperature at end of settle phase | 20.10 | °C |
| settle time | 16.73 | h |
| number of stages | 7 | (auto at design pressure 288.9 bar) |
| hottest stage discharge during fill | 136.54 | °C |
| discharge limit | 150.00 | °C |
| compressor shaft energy | 2.23 | kWh |
| compressor electric energy | 2.551 | kWh |
| specific electric energy | 0.1878 | kWh/kg |
| specific electric energy per standard m³ (CGA_US) | 0.2254 | kWh/m³ |
| heat rejected in intercoolers | 1.914 | kWh |
| heat rejected in aftercooler | 0.3635 | kWh |
| motor and mechanical losses | 0.3215 | kWh |
| train isentropic efficiency (fill average) | 0.75 | – |
| overall isothermal efficiency, shaft (fill average) | 0.6437 | – |
| overall isothermal efficiency, electric (fill average) | 0.5626 | – |
| mechanical × motor efficiency | 0.874 | – |
| heat from gas into wall during fill | 0.3322 | kWh |
| heat from wall to ambient during fill | 0.04631 | kWh |
| heat from wall to ambient, fill + settle | 0.4405 | kWh |
| energy balance residual | 0 | (of electric energy) |
| mass balance residual | 0 | – |

Per stage at the end of the fill (delivered pressure = tank pressure):

| stage | ratio | P suction psig | T suction °C | P discharge psig | T discharge °C | isentropic work kJ/kg | actual work kJ/kg | power kW | η_s | cooler duty kW |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2.265 | 0 | 20.0 | 18.59 | 122.5 | 77.49 | 103.32 | 0.6199 | 0.750 | 0.5612 |
| 2 | 2.265 | 18.26 | 30.0 | 59.95 | 135.9 | 80.14 | 106.85 | 0.6411 | 0.750 | 0.6449 |
| 3 | 2.265 | 59.2 | 30.0 | 152.7 | 136.0 | 80.16 | 106.89 | 0.6413 | 0.750 | 0.6496 |
| 4 | 2.265 | 151 | 30.0 | 360.6 | 136.2 | 80.24 | 106.99 | 0.6419 | 0.750 | 0.6601 |
| 5 | 2.265 | 356.9 | 30.0 | 826.9 | 136.4 | 80.50 | 107.33 | 0.6440 | 0.750 | 0.6828 |
| 6 | 2.265 | 818.5 | 30.0 | 1873 | 136.5 | 81.47 | 108.62 | 0.6517 | 0.750 | 0.7270 |
| 7 | 2.265 | 1854 | 30.0 | 4217 | 135.5 | 85.32 | 113.76 | 0.6825 | 0.750 | 0.7802 |

## Stage-count sweep (equal ratios, at the end-of-fill / delivered pressure)

| N | ratio | T_d_max_C | spec_elec_kWh_kg | eta_iso_elec | meets_T_lim | meets_r_max |
|---|---|---|---|---|---|---|
| 3 | 6.648 | 319.66 | 0.2806 | 0.4706 | False | False |
| 4 | 4.151 | 233.21 | 0.2615 | 0.5051 | False | False |
| 5 | 3.129 | 185.71 | 0.2508 | 0.5265 | False | True |
| 6 | 2.591 | 156.57 | 0.2441 | 0.541 | False | True |
| 7 | 2.265 | 136.54 | 0.2396 | 0.5513 | True | True |
| 8 | 2.048 | 121.97 | 0.2363 | 0.5589 | True | True |
