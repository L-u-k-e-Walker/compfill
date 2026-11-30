# H2 compressor fill, 20 bar to 350 bar, 50 L Type 3 tank

*Estimation and learning tool, not for pressure-vessel or safety-critical design. Lumped tank gas and wall (no temperature gradients), quasi-steady compressor, no valve or line dynamics, dry single-phase gas only.*

- Mode: compressor fill (mode A)
- Gas: H2, property model HEOS
- Standard reference conditions: CGA_US: 21.11 °C, 101.325 kPa (US industrial gases, 70 °F and 14.696 psia; CGA Handbook of Compressed Gases as cited by Wikipedia 'Standard cubic foot' (secondary))
- Fill target: end-of-fill pressure

## Inputs and their sources

| input | value | source |
|---|---|---|
| gas | H2 | user |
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
| compressor.suction_pressure | 20 bar | user |
| compressor.suction_temperature | 20 C | user |
| compressor.flow | 2 g/s | user |
| fill.target_pressure | 350 bar | user |
| tank.wall[0] | 9.67 kg of Woodfield2008_Al_liner, cp 896 J/(kg K) | mass: derived: 0.843 m2 x 4.25 mm x 2700 kg/m3 (Woodfield 2008); cp: derived from Woodfield et al. 2008 Table 2 as k/(rho alpha) |
| tank.wall[1] | 21.9 kg of Woodfield2008_CFRP, cp 799 J/(kg K) | mass: derived: 0.843 m2 x 17 mm x 1530 kg/m3 (Woodfield 2008); cp: derived from Woodfield et al. 2008 Table 2 as k/(rho alpha) |
| tank.volume | 50 L | user |
| tank.L_over_D | 3.0 | assumed, approved at Gate 0 |
| heat_transfer.h_in_fill | 500.0 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.h_in_settle | 250.0 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.h_out | 4.5 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.model | constant | default (THEORY 7.4) |
| tank.inner_area (used) | 0.8428 m2 | cylinder with flat ends, L/D = 3.0 (assumed) |
| tank.initial_pressure | 20 bar | user |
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
| fill time | 8.123 | min |
| final mass | 1.056 | kg |
| final mass as standard volume (CGA_US) | 12.66 | m³ |
| mass added | 0.9748 | kg |
| end-of-fill pressure | 350.00 | bar a |
| end-of-fill gas temperature | 61.70 | °C |
| end-of-fill Z | 1.199 | – |
| end-of-fill wall temperature | 57.47 | °C |
| settled pressure (fully cooled to ambient) | 305.04 | bar a |
| pressure at end of settle phase | 305.15 | bar a |
| gas temperature at end of settle phase | 20.10 | °C |
| settle time | 16.26 | h |
| number of stages | 4 | (auto at design pressure 350 bar) |
| hottest stage discharge during fill | 125.57 | °C |
| discharge limit | 150.00 | °C |
| compressor shaft energy | 1.002 | kWh |
| compressor electric energy | 1.147 | kWh |
| specific electric energy | 1.177 | kWh/kg |
| specific electric energy per standard m³ (CGA_US) | 0.09818 | kWh/m³ |
| heat rejected in intercoolers | 0.6903 | kWh |
| heat rejected in aftercooler | 0.2513 | kWh |
| motor and mechanical losses | 0.1445 | kWh |
| train isentropic efficiency (fill average) | 0.75 | – |
| overall isothermal efficiency, shaft (fill average) | 0.6624 | – |
| overall isothermal efficiency, electric (fill average) | 0.5789 | – |
| mechanical × motor efficiency | 0.874 | – |
| heat from gas into wall during fill | 0.2826 | kWh |
| heat from wall to ambient during fill | 0.01028 | kWh |
| heat from wall to ambient, fill + settle | 0.4097 | kWh |
| energy balance residual | 4.511e-16 | (of electric energy) |
| mass balance residual | 3.417e-16 | – |

Per stage at the end of the fill (delivered pressure = tank pressure):

| stage | ratio | P suction bar a | T suction °C | P discharge bar a | T discharge °C | isentropic work kJ/kg | actual work kJ/kg | power kW | η_s | cooler duty kW |
|---|---|---|---|---|---|---|---|---|---|---|
| 1 | 2.066 | 20 | 20.0 | 41.32 | 110.6 | 991.56 | 1322.08 | 2.6442 | 0.750 | 2.3376 |
| 2 | 2.066 | 40.91 | 30.0 | 84.51 | 123.9 | 1041.82 | 1389.10 | 2.7782 | 0.750 | 2.7362 |
| 3 | 2.066 | 83.67 | 30.0 | 172.9 | 124.5 | 1077.08 | 1436.11 | 2.8722 | 0.750 | 2.7767 |
| 4 | 2.066 | 171.1 | 30.0 | 353.5 | 125.6 | 1150.56 | 1534.08 | 3.0682 | 0.750 | 2.8418 |
