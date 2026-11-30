# N2 cascade fill, 300 bar bank to 200 bar, 10 L steel cylinder

*Estimation and learning tool, not for pressure-vessel or safety-critical design. Lumped tank gas and wall (no temperature gradients), quasi-steady compressor, no valve or line dynamics, dry single-phase gas only.*

- Mode: cascade / reservoir fill (mode B)
- Gas: N2, property model HEOS
- Standard reference conditions: CGA_US: 21.11 °C, 101.325 kPa (US industrial gases, 70 °F and 14.696 psia; CGA Handbook of Compressed Gases as cited by Wikipedia 'Standard cubic foot' (secondary))
- Fill target: end-of-fill pressure

## Inputs and their sources

| input | value | source |
|---|---|---|
| gas | N2 | user |
| backend | HEOS | default (THEORY 2.1) |
| reference | CGA_US | Gate 0 decision 2 |
| units.pressure | bar | user |
| units.temperature | C | user |
| mode | B | user |
| ambient_temperature | 20 C | user |
| reservoir.pressure | 300 bar | user |
| reservoir.temperature | 20 C | user |
| reservoir.orifice_diameter | 1 mm | user |
| reservoir.Cd | 0.8 | user |
| fill.target_pressure | 200 bar | user |
| tank.wall[0] | 14 kg of steel_CrMo, cp 469 J/(kg K) | mass: assumed; cp: assumed equal to 304 stainless (no open source found for Cr-Mo cylinder steel) |
| tank.volume | 10 L | user |
| tank.L_over_D | 3.0 | assumed, approved at Gate 0 |
| heat_transfer.h_in_fill | 500.0 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.h_in_settle | 250.0 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.h_out | 4.5 | Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks |
| heat_transfer.model | constant | default (THEORY 7.4) |
| tank.inner_area (used) | 0.2882 m2 | cylinder with flat ends, L/D = 3.0 (assumed) |
| tank.initial_pressure | 1 atm | user |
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
| fill time | 0.6836 | min |
| final mass | 1.911 | kg |
| final mass as standard volume (CGA_US) | 1.647 | m³ |
| mass added | 1.899 | kg |
| end-of-fill pressure | 200.00 | bar a |
| end-of-fill gas temperature | 55.47 | °C |
| end-of-fill Z | 1.073 | – |
| end-of-fill wall temperature | 35.17 | °C |
| settled pressure (fully cooled to ambient) | 171.71 | bar a |
| pressure at end of settle phase | 171.79 | bar a |
| gas temperature at end of settle phase | 20.10 | °C |
| settle time | 9.052 | h |
| heat from gas into wall during fill | 0.02776 | kWh |
| heat from wall to ambient during fill | 1.027e-04 | kWh |
| heat from wall to ambient, fill + settle | 0.04217 | kWh |
| energy balance residual | 4.895e-16 | (of |dU_gas - H_in| + |dU_wall| + |Q_aw| + m_in P_end/rho_end) |
| mass balance residual | 1.169e-16 | – |
