# CO2 gas fill to 45 bar, 20 L steel cylinder

*Estimation and learning tool, not for pressure-vessel or safety-critical design. Lumped tank gas and wall (no temperature gradients), quasi-steady compressor, no valve or line dynamics, dry single-phase gas only.*

- Mode: compressor fill (mode A)
- Gas: CO2, property model HEOS
- Standard reference conditions: CGA_US: 21.11 °C, 101.325 kPa (US industrial gases, 70 °F and 14.696 psia; CGA Handbook of Compressed Gases as cited by Wikipedia 'Standard cubic foot' (secondary))
- Fill target: end-of-fill pressure

## Inputs and their sources

| input | value | source |
|---|---|---|
| gas | CO2 | user |
| backend | HEOS | default (THEORY 2.1) |
| reference | CGA_US | Gate 0 decision 2 |
| units.pressure | bar | user |
| units.temperature | C | user |
| mode | A | user |
| ambient_temperature | 20 C | user |
| compressor.efficiency_type | isentropic | default |
| compressor.efficiency | 0.75 | assumed (typical-order value, no source) |
| compressor.eta_mech | 0.95 | assumed |
| compressor.eta_motor | 0.92 | assumed |
| compressor.intercooler_outlet | 35 C | user |
| compressor.aftercooler_outlet | 35 C | user |
| compressor.cooler_pressure_drop | 0.01 | assumed, approved at Gate 0 (1 % per cooler) |
| compressor.discharge_limit | 150 C | assumed, approved at Gate 0 (150 °C) |
| compressor.max_ratio | 4.0 | assumed, approved at Gate 0 (4.0) |
| compressor.stages | auto | user |
| compressor.suction_pressure | 1 atm | assumed |
| compressor.suction_temperature | 20 C | assumed |
| compressor.flow | 2 g/s | user |
| fill.target_pressure | 45 bar | user |
| tank.wall[0] | 25 kg of steel_CrMo, cp 469 J/(kg K) | mass: assumed; cp: assumed equal to 304 stainless (no open source found for Cr-Mo cylinder steel) |
| tank.volume | 20 L | user |
| tank.L_over_D | 3.0 | assumed, approved at Gate 0 |
| heat_transfer.h_in_fill | 500.0 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.h_in_settle | 250.0 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.h_out | 4.5 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.model | constant | default (THEORY 7.4) |
| tank.inner_area (used) | 0.4575 m2 | cylinder with flat ends, L/D = 3.0 (assumed) |
| tank.initial_pressure | 1 atm | assumed |
| tank.initial_temperature | = ambient | default |
| fill.target_is | end_of_fill | default |
| fill.adiabatic | False | default |
| fill.settle | True | default |
| fill.settle_max | 24 h | default |
| fill.rtol | 1e-07 | default |
| fill.n_out | 300 | default |

## Results

| Output | Value | Unit |
|---|---|---|
| fill time | 17.02 | min |
| final mass | 2.079 | kg |
| final mass as standard volume (CGA_US) | 1.135 | m³ |
| mass added | 2.042 | kg |
| end-of-fill pressure | 45.00 | bar a |
| end-of-fill gas temperature | 32.07 | °C |
| end-of-fill Z | 0.7508 | – |
| end-of-fill wall temperature | 31.43 | °C |
| settled pressure (fully cooled to ambient) | 41.76 | bar a |
| pressure at end of settle phase | 41.79 | bar a |
| gas temperature at end of settle phase | 20.10 | °C |
| settle time | 8.601 | h |
| number of stages | 4 | (auto at design pressure 45 bar) |
| hottest stage discharge during fill | 127.77 | °C |
| discharge limit | 150.00 | °C |
| compressor shaft energy | 0.1403 | kWh |
| compressor electric energy | 0.1605 | kWh |
| specific electric energy | 0.07861 | kWh/kg |
| specific electric energy per standard m³ (CGA_US) | 0.144 | kWh/m³ |
| heat rejected in intercoolers | 0.1038 | kWh |
| heat rejected in aftercooler | 0.04274 | kWh |
| motor and mechanical losses | 0.02023 | kWh |
| train isentropic efficiency (fill average) | 0.75 | – |
| overall isothermal efficiency, shaft (fill average) | 0.6384 | – |
| overall isothermal efficiency, electric (fill average) | 0.5579 | – |
| mechanical × motor efficiency | 0.874 | – |
| heat from gas into wall during fill | 0.04062 | kWh |
| heat from wall to ambient during fill | 0.003392 | kWh |
| heat from wall to ambient, fill + settle | 0.0459 | kWh |
| energy balance residual | 1.088e-14 | (of electric energy) |
| mass balance residual | 0 | – |

Per stage at the end of the fill (delivered pressure = tank pressure):

| stage | ratio | P suction bar a | T suction °C | P discharge bar a | T discharge °C | isentropic work kJ/kg | actual work kJ/kg | power kW | η_s | cooler duty kW |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2.608 | 1.013 | 20.0 | 2.642 | 109.3 | 58.74 | 78.32 | 0.1566 | 0.750 | 0.1338 |
| 2 | 2.608 | 2.616 | 35.0 | 6.821 | 127.2 | 61.22 | 81.62 | 0.1632 | 0.750 | 0.1706 |
| 3 | 2.608 | 6.752 | 35.0 | 17.61 | 127.4 | 60.00 | 80.00 | 0.1600 | 0.750 | 0.1802 |
| 4 | 2.608 | 17.43 | 35.0 | 45.45 | 127.8 | 56.76 | 75.68 | 0.1514 | 0.750 | 0.2159 |
