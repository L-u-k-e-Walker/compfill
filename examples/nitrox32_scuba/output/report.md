# Nitrox 32 to 232 bar, 11.1 L aluminium cylinder

*Estimation and learning tool, not for pressure-vessel or safety-critical design. Lumped tank gas and wall (no temperature gradients), quasi-steady compressor, no valve or line dynamics, dry single-phase gas only.*

- Mode: compressor fill (mode A)
- Gas: N2 68%/O2 32%, property model HEOS
- Standard reference conditions: CGA_US: 21.11 °C, 101.325 kPa (US industrial gases, 70 °F and 14.696 psia; CGA Handbook of Compressed Gases as cited by Wikipedia 'Standard cubic foot' (secondary))
- Fill target: end-of-fill pressure

## Inputs and their sources

| input | value | source |
|---|---|---|
| gas | N2 0.68, O2 0.32 | user |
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
| compressor.intercooler_outlet | 30 C | assumed (30 °C) |
| compressor.aftercooler_outlet | 30 C | assumed (30 °C) |
| compressor.cooler_pressure_drop | 0.01 | assumed, approved at Gate 0 (1 % per cooler) |
| compressor.discharge_limit | 150 C | assumed, approved at Gate 0 (150 °C) |
| compressor.max_ratio | 4.0 | assumed, approved at Gate 0 (4.0) |
| compressor.stages | auto | user |
| compressor.suction_pressure | 1 atm | assumed |
| compressor.suction_temperature | 20 C | assumed |
| compressor.flow | 100 SLPM | user |
| (implied mass flow) | 2.0224 g/s | 100 SLPM at CGA_US: 21.11 °C, 101.325 kPa (US industrial gases, 70 °F and 14.696 psia; CGA Handbook of Compressed Gases as cited by Wikipedia 'Standard cubic foot' (secondary)) |
| fill.target_pressure | 232 bar | user |
| tank.wall[0] | 14 kg of aluminium_6061, cp 954 J/(kg K) | mass: assumed; cp: NIST cryogenic material properties fit at 300 K (fit range 4-300 K, ±5 %) |
| tank.volume | 11.1 L | user |
| tank.L_over_D | 4 | user |
| heat_transfer.h_in_fill | 500.0 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.h_in_settle | 250.0 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.h_out | 4.5 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.model | constant | default (THEORY 7.4) |
| tank.inner_area (used) | 0.328 m2 | cylinder with flat ends, L/D = 4.0 (assumed) |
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
| fill time | 22.57 | min |
| final mass | 2.752 | kg |
| final mass as standard volume (CGA_US) | 2.268 | m³ |
| mass added | 2.739 | kg |
| end-of-fill pressure | 232.00 | bar a |
| end-of-fill gas temperature | 40.06 | °C |
| end-of-fill Z | 1.052 | – |
| end-of-fill wall temperature | 38.76 | °C |
| settled pressure (fully cooled to ambient) | 210.90 | bar a |
| pressure at end of settle phase | 211.00 | bar a |
| gas temperature at end of settle phase | 20.10 | °C |
| settle time | 15.24 | h |
| number of stages | 7 | (auto at design pressure 232 bar) |
| hottest stage discharge during fill | 131.51 | °C |
| discharge limit | 150.00 | °C |
| compressor shaft energy | 0.4268 | kWh |
| compressor electric energy | 0.4883 | kWh |
| specific electric energy | 0.1783 | kWh/kg |
| specific electric energy per standard m³ (CGA_US) | 0.2164 | kWh/m³ |
| heat rejected in intercoolers | 0.3659 | kWh |
| heat rejected in aftercooler | 0.06898 | kWh |
| motor and mechanical losses | 0.06152 | kWh |
| train isentropic efficiency (fill average) | 0.75 | – |
| overall isothermal efficiency, shaft (fill average) | 0.6462 | – |
| overall isothermal efficiency, electric (fill average) | 0.5648 | – |
| mechanical × motor efficiency | 0.874 | – |
| heat from gas into wall during fill | 0.07483 | kWh |
| heat from wall to ambient during fill | 0.00522 | kWh |
| heat from wall to ambient, fill + settle | 0.08596 | kWh |
| energy balance residual | -2.384e-15 | (of electric energy) |
| mass balance residual | 0 | – |

Per stage at the end of the fill (delivered pressure = tank pressure):

| stage | ratio | P suction bar a | T suction °C | P discharge bar a | T discharge °C | isentropic work kJ/kg | actual work kJ/kg | power kW | η_s | cooler duty kW |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2.195 | 1.013 | 20.0 | 2.224 | 117.7 | 73.32 | 97.76 | 0.1977 | 0.750 | 0.1780 |
| 2 | 2.195 | 2.202 | 30.0 | 4.834 | 130.9 | 75.82 | 101.10 | 0.2045 | 0.750 | 0.2056 |
| 3 | 2.195 | 4.786 | 30.0 | 10.51 | 131.0 | 75.84 | 101.12 | 0.2045 | 0.750 | 0.2070 |
| 4 | 2.195 | 10.4 | 30.0 | 22.83 | 131.1 | 75.87 | 101.17 | 0.2046 | 0.750 | 0.2100 |
| 5 | 2.195 | 22.6 | 30.0 | 49.62 | 131.3 | 76.01 | 101.34 | 0.2050 | 0.750 | 0.2163 |
| 6 | 2.195 | 49.12 | 30.0 | 107.8 | 131.5 | 76.53 | 102.04 | 0.2064 | 0.750 | 0.2287 |
| 7 | 2.195 | 106.8 | 30.0 | 234.3 | 130.9 | 78.74 | 104.99 | 0.2123 | 0.750 | 0.2462 |
