# Gate 2 — one full compressor fill, air to 3,500 psig

Re-run: `conda run -n fill python studies/gate2_air_fill/run.py`. It writes:
- [report.md](report.md): every key output, two runs;
- [history.csv](history.csv): time series;
- the figures below;
- [run_log.txt](run_log.txt): every input and its source.

## Case

| Input | Value | Source |
|---|---|---|
| gas | air, HEOS pseudo-pure (Lemmon 2000) | THEORY 2.1 |
| suction | 1 atm, 20 °C | — |
| flow | 300 SLPM at 70 °F / 1 atm (CGA) = 6.000 g/s, constant | Gate 0 decision 2 |
| compressor | auto stage count (→ 7), η_s 0.75, η_mech 0.95, η_motor 0.92, coolers to 30 °C, 1 % drop each | assumed (as Gate 1) |
| tank | 50 L, flat-ended cylinder L/D = 3 (D 277 mm, L 831 mm, inner area 0.843 m²) | assumed |
| wall | 60 kg steel, c_p 469 J/(kg K) | mass **assumed**; c_p assumed equal to 304 stainless (NIST) |
| heat transfer | h_in 500 W/(m² K) during fill, 250 after; h_out 4.5 W/(m² K) | Woodfield et al. 2008, assumed transferable |
| initial tank, ambient | 1 atm, 20 °C; ambient 20 °C | assumed |
| target | 3,500 psig = 242.33 bar a at the end of the fill | Gate 0 decision 4 |

## Results

| | Fill to 3,500 psig | Overfill (settles to 3,500 psig) |
|---|---|---|
| fill time | 33.1 min | 37.7 min |
| end-of-fill pressure | 242.33 bar | **288.86 bar** |
| end-of-fill gas / wall temperature | 53.9 / 52.7 °C | 57.8 / 56.6 °C |
| Z at end of fill | 1.078 | 1.114 |
| final mass (standard volume, CGA) | 11.97 kg (9.98 m³) | 13.64 kg (11.37 m³) |
| **settled pressure** (cooled to 20 °C) | **207.7 bar** | **242.33 bar** |
| time to settle within 0.1 K | 15.8 h | 16.7 h |
| hottest discharge during fill | 132.9 °C (limit 150) | 136.5 °C |
| electric energy | 2.158 kWh | 2.551 kWh |
| specific electric energy | 0.181 kWh/kg = 0.217 kWh/m³ | 0.188 kWh/kg = 0.225 kWh/m³ |
| heat rejected: intercoolers / aftercooler / motor losses | 1.616 / 0.304 / 0.272 kWh | 1.914 / 0.364 / 0.322 kWh |
| heat from gas into wall during fill; to ambient over fill + settle | 0.292; 0.376 kWh | 0.332; 0.441 kWh |
| train isentropic efficiency (fill average) | 0.750 | 0.750 |
| isothermal efficiency, shaft / electric (fill average) | 0.646 / 0.565 | 0.644 / 0.563 |
| energy balance residual | 2e-15 | 0 |

The per-stage table at the end of the fill is in [report.md](report.md).

![history](history.png)

The time axis is linear through the 33-minute fill and logarithmic over the 16-hour settle.

![stages](stages.png)
![T-s](ts.png)
![Sankey](sankey.png)

## What the numbers say

1. **Filling to 3,500 psig leaves you 14 % short.**
   - The gas is at 54 °C when the fill stops. Cooled to 20 °C at constant mass, the pressure
     falls to 207.7 bar (3,000 psig).
   - To end at 3,500 psig after cooling, stop the fill at 288.9 bar (4,175 psig). That stores
     14 % more gas for 18 % more electric energy.
   - This assumes the vessel, the compressor and the 150 °C limit allow it. Its hottest
     discharge is 136.5 °C, still inside the limit.
2. **The tank stays fairly cool (54 °C)** because the assumed 60 kg steel wall holds about three
   times the heat capacity of the 12 kg of gas, and h = 500 keeps gas and wall within 1–2 K of
   each other.
   - A light composite tank with a plastic liner would run much hotter.
   - Test 6 showed that h = 500 overcools such a tank. The measured behaviour needs about
     90 W/(m² K) (`studies/test6_johnson2015`).
   - The wall mass and h_in are the two biggest assumptions in this result.
3. **Cooling takes hours.** The outer coefficient (4.5 W/(m² K), natural convection in still
   air) and the wall's heat capacity give a time constant of about 2.7 h, so the last degree
   takes most of the 16 h. The settled pressure is reported exactly (the constant-density state
   at 20 °C) without waiting for it.
4. **Energy per kg is lower than the Gate 1 number (0.181 vs 0.231 kWh/kg)**, because most of
   the gas is compressed while the tank is still at lower pressure. Gate 1 was the steady state
   at the final pressure, the worst case.
5. **"Released by the gas" in the Sankey diagram (0.41 kWh).**
   - The coolers and the tank wall reject more heat (2.57 kWh) than the electricity supplied
     (2.16 kWh).
   - The difference is energy the gas itself gave up. The gas pushed into the tank brings flow
     work (its pressure times its volume at the inlet). At high pressure air's molecules also
     attract one another, which lowers its stored energy.
   - That energy leaves as extra heat once everything has cooled back to 20 °C.
6. **Real gas vs Peng–Robinson** (test 5, `reports/verification/test5_heos_vs_pr.csv`, same fill
   at 6 g/s):
   - PR fits 2.7 % more air (3.2 % more N2) into the tank at the same pressure, so its fill is
     correspondingly longer.
   - Discharge temperatures and settled pressures agree within 0.5 K and 0.5 bar.

## Mode B and the other checks (tests)

`tests/test_fill.py` covers:
- **Mode B cascade fill:** N2 from a 300 bar reservoir through a real-gas orifice, the classic
  hot fill.
- **The temperature-supply mode:** H2 with the Woodfield 2007 correlation.
- **The overfill solver.**
- **CO2 condensing in the tank:** the run stops with a phase message.
- **Verification tests 3 and 5**, plus the ideal-gas choked-orifice check.

Test 6 is in `tests/test_johnson2015.py` and `studies/test6_johnson2015/`.
