# What changes when

For every knob: which way do the work, the temperatures and the fill time move when you turn it
up or down? Each row below was **predicted first, then run**. The table shows the measured
change and whether the prediction held. Where it did not, the prediction is kept as it was
(✗), and the lesson section explains the physics I had missed.

- Script: [studies/what_changes_when/study.py](../studies/what_changes_when/study.py). It
  holds every knob, its predictions and the explanations, and writes the table below plus
  `results.csv`.
- Test: [tests/test_what_changes_when.py](../tests/test_what_changes_when.py). It re-runs all
  of it (53 fills, 8 in parallel, ~30 s) and fails if any direction no longer matches.
  So the table cannot silently go stale when the code changes.
- Re-run: `conda run -n fill python studies/what_changes_when/study.py`.

## Base case

The Gate 2 fill with the stage count fixed:
- **Gas and compressor:** air (HEOS), compressor fill (mode A) from 1 atm, 20 °C at 300 SLPM;
  7 stages, isentropic efficiency 0.75.
- **Coolers:** intercoolers and aftercooler at 30 °C, 1 % pressure drop each.
- **Tank:** 50 L with a 60 kg steel wall (cp 469 J/(kg K)); h_in 500 (fill) / 250 (after),
  h_out 4.5 W/(m² K); ambient 20 °C.
- **Fill:** 1 atm → 242.33 bar (3,500 psig) end-of-fill, then the settle phase.

Only one knob changes per row. The two rows marked "stages: auto" start from the same case
with automatic stage selection, which also picks 7 stages.

## How to read the table

- **▲ / ▼:** the output went up or down, with its relative change (temperatures: change in K).
- **≈:** no change. That means less than 0.1 % (0.05 K for temperatures); a number after ≈
  shows how small.
- **✓:** the prediction held.
- **✗ (predicted ▲):** the prediction was wrong; the lessons below explain why.
- **No mark:** no prediction was made (the property-model rows, and one settle time).
- **—:** the output does not exist in that case (no compressor in a cascade fill).

Outputs:
- **fill time;**
- **specific electric energy:** compressor electricity per kilogram added;
- **hottest stage discharge:** the hottest gas leaving any stage during the fill;
- **peak tank gas temperature;**
- **settled pressure:** once the gas is back at ambient;
- **final gas mass;**
- **settle time:** until the gas is within 0.1 K of ambient.

<!-- table start -->
| knob | change | fill time (min) | specific electric energy (kWh/kg) | hottest stage discharge (°C) | peak tank gas temperature (°C) | settled pressure (bar) | final gas mass (kg) | settle time (h) |
|---|---|---|---|---|---|---|---|---|
| **base case** | — | 33.09 | 0.1812 | 132.9 | 53.91 | 207.7 | 11.97 | 15.84 |
| compressor flow | 300 SLPM → 450 SLPM | ▼ -34 % ✓ | ≈ -0.04 % ✗ (predicted ▲) | ≈ ✓ | ▲ +1.4 K ✓ | ▼ -0.56 % ✓ | ▼ -0.49 % ✓ | ▲ +0.37 % ✓ |
| compressor flow | 300 SLPM → 200 SLPM | ▲ +51 % ✓ | ≈ +0.07 % ✗ (predicted ▼) | ≈ ✓ | ▼ -1.7 K ✓ | ▲ +0.70 % ✓ | ▲ +0.60 % ✓ | ▼ -0.60 % ✓ |
| suction pressure | 1 atm → 1.5 bar | ≈ ✓ | ▼ -9.5 % ✓ | ▼ -8.1 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| suction pressure | 1 atm → 0.8 bar | ≈ ✓ | ▲ +5.8 % ✓ | ▲ +4.9 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| suction temperature | 20 C → 40 C | ≈ ✓ | ▲ +0.94 % ✓ | ▲ +12.7 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| suction temperature | 20 C → 10 C | ≈ ✓ | ▼ -0.47 % ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| number of stages | 7 → 8 | ≈ ✓ | ▼ -0.99 % ✓ | ▼ -14.0 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| number of stages | 7 → 6 | ≈ ✓ | ▲ +1.4 % ✓ | ▲ +19.2 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| isentropic efficiency | 0.75 → 0.85 | ≈ ✓ | ▼ -12 % ✓ | ▼ -11.2 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| isentropic efficiency | 0.75 → 0.65 | ≈ ✓ | ▲ +15 % ✓ | ▲ +15.0 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| efficiency type | isentropic 0.75 → polytropic 0.75 | ≈ ✓ | ▲ +3.4 % ✓ | ▲ +3.9 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| mechanical efficiency | 0.95 → 0.98 | ≈ ✓ | ▼ -3.1 % ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| mechanical efficiency | 0.95 → 0.90 | ≈ ✓ | ▲ +5.6 % ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| motor efficiency | 0.92 → 0.96 | ≈ ✓ | ▼ -4.2 % ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| motor efficiency | 0.92 → 0.88 | ≈ ✓ | ▲ +4.5 % ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| intercooler outlet temperature | 30 C → 40 C | ≈ ✓ | ▲ +2.9 % ✓ | ▲ +13.3 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| intercooler outlet temperature | 30 C → 20 C | ≈ ✓ | ▼ -3.0 % ✓ | ▼ -13.4 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| aftercooler outlet temperature | 30 C → 40 C | ▼ -1.1 % ✓ | ▼ -0.10 % ✗ (predicted ▲) | ≈ ✓ | ▲ +3.1 K ✓ | ▼ -1.2 % ✓ | ▼ -1.1 % ✓ | ▲ +1.2 % ✓ |
| aftercooler outlet temperature | 30 C → 20 C | ▲ +1.1 % ✓ | ▲ +0.11 % ✗ (predicted ▼) | ≈ ✓ | ▼ -3.1 K ✓ | ▲ +1.3 % ✓ | ▲ +1.1 % ✓ | ▼ -1.4 % ✓ |
| cooler pressure drop | 1 % → 3 % | ≈ ✓ | ▲ +3.5 % ✓ | ▲ +3.0 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| cooler pressure drop | 1 % → 0 | ≈ ✓ | ▼ -1.7 % ✓ | ▼ -1.5 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| discharge temperature limit (stages: auto) | 150 C (auto: 7 stages) → 200 C (stages 7 → 5) | ≈ ✓ | ▲ +3.5 % ✓ | ▲ +47.4 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| discharge temperature limit (stages: auto) | 150 C (auto: 7 stages) → 120 C (stages 7 → 8) | ≈ ✓ | ▼ -0.99 % ✓ | ▼ -14.0 K ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| maximum ratio per stage (stages: auto) | 4 (auto: 7 stages) → 6 (stages unchanged) | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| maximum ratio per stage (stages: auto) | 4 (auto: 7 stages) → 3 (stages unchanged) | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
| tank volume (same wall) | 50 L → 75 L | ▲ +47 % ✓ | ▼ -0.14 % ✗ (predicted ▲) | ≈ ✓ | ▲ +6.6 K ✓ | ▼ -2.6 % ✓ | ▲ +47 % ✓ | ▼ -12 % ✗ (predicted ▲) |
| tank volume (same wall) | 50 L → 35 L | ▼ -28 % ✓ | ▲ +0.19 % ✗ (predicted ▼) | ≈ ✓ | ▼ -5.9 K ✓ | ▲ +2.5 % ✓ | ▼ -28 % ✓ | ▲ +14 % ✗ (predicted ▼) |
| initial tank pressure | 1 atm → 50 bar | ▼ -23 % ✓ | ▲ +11 % ✓ | ≈ ✓ | ▼ -5.6 K ✓ | ▲ +2.4 % ✓ | ▲ +2.0 % ✓ | ▼ -2.7 % ✓ |
| initial tank pressure | 1 atm → 0.1 bar | ▲ +0.42 % ✓ | ▼ -0.45 % ✓ | ≈ ✓ | ▲ +0.1 K ✓ | ≈ -0.04 % ✗ (predicted ▼) | ≈ -0.03 % ✗ (predicted ▼) | ≈ +0.04 % ✗ (predicted ▲) |
| initial tank and wall temperature | 20 C → 35 C | ▼ -2.8 % ✓ | ▲ +0.28 % ✓ | ≈ ✓ | ▲ +8.1 K ✓ | ▼ -3.2 % ✓ | ▼ -2.8 % ✓ | ▲ +3.1 % ✓ |
| initial tank and wall temperature | 20 C → 5 C | ▲ +2.9 % ✓ | ▼ -0.31 % ✓ | ≈ ✓ | ▼ -7.8 K ✓ | ▲ +3.3 % ✓ | ▲ +2.9 % ✓ | ▼ -4.0 % ✓ |
| wall mass | 60 kg → 120 kg | ▲ +4.5 % ✓ | ▲ +0.40 % ✗ (predicted ▼) | ≈ ✓ | ▼ -12.0 K ✓ | ▲ +5.2 % ✓ | ▲ +4.5 % ✓ | ▲ +62 % ✓ |
| wall mass | 60 kg → 30 kg | ▼ -4.8 % ✓ | ▼ -0.32 % ✗ (predicted ▲) | ≈ ✓ | ▲ +14.3 K ✓ | ▼ -5.4 % ✓ | ▼ -4.8 % ✓ | ▼ -35 % ✓ |
| wall specific heat | 469 J/(kg K) → 900 | ▲ +4.3 % ✓ | ▲ +0.38 % ✗ (predicted ▼) | ≈ ✓ | ▼ -11.4 K ✓ | ▲ +4.9 % ✓ | ▲ +4.2 % ✓ | ▲ +58 % ✓ |
| wall specific heat | 469 J/(kg K) → 300 | ▼ -3.1 % ✓ | ▼ -0.23 % ✗ (predicted ▲) | ≈ ✓ | ▲ +9.1 K ✓ | ▼ -3.5 % ✓ | ▼ -3.1 % ✓ | ▼ -25 % ✓ |
| inner heat transfer coefficient during the fill | 500 W/(m² K) → 1000 | ▲ +0.15 % ✓ | ≈ -0.01 % ✗ (predicted ▼) | ≈ ✓ | ▼ -0.4 K ✓ | ▲ +0.18 % ✓ | ▲ +0.15 % ✓ | ≈ +0.06 % |
| inner heat transfer coefficient during the fill | 500 W/(m² K) → 250 | ▼ -0.30 % ✓ | ≈ +0.02 % ✗ (predicted ▲) | ≈ ✓ | ▲ +0.8 K ✓ | ▼ -0.34 % ✓ | ▼ -0.30 % ✓ | ▼ -0.12 % |
| inner heat transfer coefficient after the fill | 250 W/(m² K) → 500 | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ -0.08 % ✗ (predicted ▼) |
| inner heat transfer coefficient after the fill | 250 W/(m² K) → 125 | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ▲ +0.17 % ✓ |
| outer heat transfer coefficient | 4.5 W/(m² K) → 9 | ▲ +0.98 % ✓ | ▲ +0.14 % ✗ (predicted ▼) | ≈ ✓ | ▼ -2.7 K ✓ | ▲ +1.1 % ✓ | ▲ +0.97 % ✓ | ▼ -51 % ✓ |
| outer heat transfer coefficient | 4.5 W/(m² K) → 2.25 | ▼ -0.52 % ✓ | ≈ -0.08 % ✗ (predicted ▲) | ≈ ✓ | ▲ +1.5 K ✓ | ▼ -0.60 % ✓ | ▼ -0.52 % ✓ | ▲ +101 % ✓ |
| ambient temperature (tank starts at 20 C) | 20 C → 30 C | ▼ -0.57 % ✓ | ≈ -0.05 % ✗ (predicted ▲) | ≈ ✓ | ▲ +1.6 K ✓ | ▲ +4.2 % ✓ | ▼ -0.56 % ✓ | ▼ -5.2 % ✓ |
| ambient temperature (tank starts at 20 C) | 20 C → 10 C | ▲ +0.58 % ✓ | ≈ +0.05 % ✗ (predicted ▼) | ≈ ✓ | ▼ -1.6 K ✓ | ▼ -4.3 % ✓ | ▲ +0.57 % ✓ | ▲ +4.1 % ✓ |
| target pressure | 242.33 bar → 300 bar | ▲ +17 % ✓ | ▲ +4.4 % ✓ | ▲ +4.4 K ✓ | ▲ +4.8 K ✓ | ▲ +21 % ✓ | ▲ +17 % ✓ | ▲ +6.9 % ✓ |
| target pressure | 242.33 bar → 200 bar | ▼ -14 % ✓ | ▼ -4.1 % ✓ | ▼ -4.0 K ✓ | ▼ -4.0 K ✓ | ▼ -16 % ✓ | ▼ -14 % ✓ | ▼ -5.8 % ✓ |
| gas | air → argon | ▲ +6.8 % ✗ (predicted ▼) | ▼ -24 % ✓ | ▲ +47.7 K ✓ | ▲ +3.2 K ✓ | ▼ -2.1 % ✓ | ▲ +47 % ✓ | ▼ -6.8 % ✗ (predicted ▲) |
| property model | HEOS → Peng-Robinson (air as N2/O2/Ar mixture) | ▲ +2.7 % ✓ | ≈ -0.05 % | ▼ -0.5 K | ≈ | ▲ +0.23 % | ▲ +2.7 % ✓ | ▲ +1.2 % |
| property model | HEOS → ideal gas | ▲ +9.3 % ✓ | ▲ +1.3 % | ▼ -0.2 K | ▼ -4.2 K | ▲ +5.9 % | ▲ +9.2 % ✓ | ▼ -1.4 % |
| fill mode | compressor (A) → 300 bar, 20 °C reservoir, same mass flow (B) | ▲ +3.3 % ✓ | — | — | ▼ -8.8 K ✓ | ▲ +3.8 % ✓ | ▲ +3.2 % ✓ | ▼ -4.5 % ✓ |
| adiabatic fill switch | off → on (no gas-wall heat flow during the fill) | ▼ -26 % ✓ | ▲ +0.98 % ✓ | ≈ ✓ | ▲ +103.0 K ✓ | ▼ -28 % ✓ | ▼ -26 % ✓ | ▼ -10 % ✗ (predicted ▲) |
| solver tolerance | 1e-7 → 1e-9 | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ | ≈ ✓ |
<!-- table end -->

## The patterns, in plain words

1. **The aftercooler separates the compressor from the tank.** Whatever happens inside the
   compressor (stages, efficiencies, intercoolers, pressure drops, suction pressure), the gas
   enters the tank at the aftercooler temperature, so the tank behaves identically. Those knobs
   only move the work and the discharge temperatures. The exception is a tank below the suction
   pressure: there the compressor idles and gas flows straight through at the suction temperature
   (THEORY 4.1).
2. **The tank cannot change the hottest discharge** (with a fixed stage count). Discharge
   temperatures depend only on the stage ratios, and those are set by the tank pressure at the
   end of the fill, which is the target.
3. **The wall controls the tank temperature.** A 60 kg steel wall holds three times the heat of
   the gas in a full tank. That is why doubling the inside heat transfer coefficient moves the
   peak by only 0.4 K, while doubling the wall mass moves it by 12 K. It is also why argon (which
   heats far more when compressed) makes the tank only 3 K hotter.
4. **A hotter tank holds less gas.** Every knob that heats the tank (faster flow, warmer
   aftercooler, lighter wall, adiabatic fill) shortens the fill and lowers the gas mass and
   settled pressure, by the same few percent. The settled pressure depends only on the mass.
5. **Work per kilogram depends on the shape of the pressure path, not on how hot the tank is.**
   This is the lesson that overturned most of my wrong predictions (below). The effects are
   tenths of a percent; what really sets the work is the stage design and the target pressure.
6. **The stage count is a staircase.** In auto mode the work and discharge temperature jump
   when the limit crosses a threshold (150 → 200 °C drops 7 stages to 5), and a limit that does
   not bind (the maximum ratio here) changes nothing at all.
7. **The settle is controlled by the outside of the tank.** Halving the outside coefficient
   doubles the settle time; changing the inside one barely matters. Settle time follows the
   heat stored (gas + wall) divided by the outside area and coefficient.

## Why each prediction was made

<!-- why start -->
- **compressor flow** (450 SLPM / 200 SLPM): Faster filling leaves less time for the gas to hand its heat to the wall, so the gas ends hotter. Hot gas reaches the target pressure with fewer kilograms, so the tank holds less and settles lower. The hottest discharge depends only on the stage ratios at the end pressure, so it does not move. The work per kilogram barely moves (below 0.1 %): see the lesson on work per kilogram below.
- **suction pressure** (1.5 bar / 0.8 bar): A higher suction pressure means a smaller overall pressure ratio, so each of the 7 stages has a smaller ratio: less work and cooler discharges. The flow is set in standard litres, which is a fixed mass flow, and the gas leaves the aftercooler at 30 °C whatever the suction pressure, so the tank sees the same gas. (Strictly: with 1.5 bar suction the tank starts below the suction pressure, so for the first moments the compressor idles and gas flows straight through at 20 °C (THEORY 4.1). The effect on the tank is about 0.002 %.)
- **suction temperature** (40 C / 10 C): Only stage 1 breathes the inlet gas; stages 2 to 7 take gas from the intercoolers at 30 °C. Work per kilogram scales with the absolute suction temperature, so stage 1 costs more when the inlet is warmer. At 40 °C stage 1 becomes the hottest stage. At 10 °C it gets cooler, but it was not the hottest stage to begin with (the others start from 30 °C), so the hottest discharge does not change.
- **number of stages** (8 / 6): More stages means a smaller ratio per stage and more intercooling in between: the process gets closer to the isothermal ideal, so less work and cooler discharges. The tank side is unchanged because the gas still leaves the aftercooler at 30 °C.
- **isentropic efficiency** (0.85 / 0.65): Efficiency is the ideal (isentropic) work divided by the actual work. The extra work of an inefficient stage ends up as heat in the gas, so a better stage needs less work and discharges cooler gas.
- **efficiency type** (polytropic 0.75): A polytropic efficiency describes each tiny step of the compression. Over a whole stage the small losses heat the gas, and hotter gas is harder to compress further, so the same number as a polytropic efficiency means a lower isentropic efficiency (THEORY 4.2).
- **mechanical efficiency** (0.98 / 0.90): Mechanical losses (friction in bearings and seals) sit between the motor and the gas. They raise the electricity needed but do not touch the gas, so temperatures do not change.
- **motor efficiency** (0.96 / 0.88): Same as mechanical efficiency: electric losses in the motor, outside the gas.
- **intercooler outlet temperature** (40 C / 20 C): Warmer intercooler outlets mean warmer suction for stages 2 to 7. Work per kilogram and discharge temperature both scale with the absolute suction temperature.
- **aftercooler outlet temperature** (40 C / 20 C): The aftercooler sets the temperature of the gas entering the tank. Warmer gas in means a warmer tank, which reaches the target pressure with fewer kilograms (shorter fill, less gas, lower settled pressure). The stages themselves are unaffected; the work per kilogram falls slightly because the tank warms more over the fill (see the lesson on work per kilogram).
- **cooler pressure drop** (3 % / 0): Pressure lost in each cooler has to be made up by the stages, so the ratio per stage is a little higher: a little more work and slightly hotter discharges.
- **discharge temperature limit (stages: auto)** (200 C / 120 C): In auto mode the tool picks the fewest stages that keep every discharge under the limit. A looser limit allows fewer stages, each with a bigger ratio: more work, hotter discharges. This is a step function: the stage count only changes when the limit crosses a threshold.
- **maximum ratio per stage (stages: auto)** (6 / 3): Auto mode honours both the temperature limit and the maximum ratio. For air to 242 bar the 150 °C limit already forces 7 stages (ratio about 2.2), far below a maximum ratio of 3, 4 or 6, so changing the maximum ratio does nothing here. It matters for gases or limits where the temperature limit is loose.
- **tank volume (same wall)** (75 L / 35 L): A bigger tank at the same flow takes longer to fill and holds more gas. The wall (60 kg) is kept, so each kilogram of gas has less wall to warm up and the gas runs hotter, which lowers the settled pressure and (see the lesson on work per kilogram) slightly lowers the work per kilogram. The settle is shorter: the tank's surface area grows with its volume (the area follows from V and L/D), while the heat to be stored barely grows because the 60 kg wall holds most of it.
- **initial tank pressure** (50 bar / 0.1 bar): Gas already in the tank is a cushion: the incoming gas compresses it, but there is less incoming gas to push and do work on, so the tank heats less (the classic result: an evacuated tank gets hottest). Less heating means more gas at the end. Every kilogram added goes into a tank that is already at higher pressure, so the work per kilogram added rises. Going down from 1 atm to 0.1 bar removes almost no cushion, so the gas mass, settled pressure and settle time change by less than 0.1 %.
- **initial tank and wall temperature** (35 C / 5 C): The wall starts at the initial gas temperature unless told otherwise. A warm tank and wall absorb less of the compression heat, so the gas ends hotter: less gas at the target pressure and a lower settled pressure.
- **wall mass** (120 kg / 30 kg): The wall is a heat sponge. A heavier wall soaks up more of the heat of compression, so the gas stays cooler and more of it fits at the target pressure. A heavier wall also stores more heat and takes longer to return to ambient. The work per kilogram rises slightly (see the lesson on work per kilogram).
- **wall specific heat** (900 / 300): Only the product mass × specific heat (the wall's heat capacity) enters the model, so this behaves exactly like the wall mass.
- **inner heat transfer coefficient during the fill** (1000 / 250): A higher inner coefficient moves heat from the gas into the wall faster: cooler gas, more gas at the target pressure. No prediction for the settle time: the gas starts the settle cooler but the wall starts it hotter, and the slow step is the wall losing heat to the air. The work per kilogram changes by less than 0.1 %.
- **inner heat transfer coefficient after the fill** (500 / 125): This coefficient only acts after the fill, so the fill is untouched. The settled pressure is the pressure once the gas is back at ambient, which depends only on the mass, so it does not move either. Only the time to get there changes, and only a little: the slow step is the outside of the wall losing heat to still air (4.5 W/(m² K)), not the gas warming the wall.
- **outer heat transfer coefficient** (9 / 2.25): The outside of the tank loses heat to still air slowly. Doubling that helps a little during the fill (slightly cooler gas, slightly more gas) and a lot during the settle, where it is the bottleneck. The work per kilogram rises slightly with more cooling (see the lesson on work per kilogram).
- **ambient temperature (tank starts at 20 C)** (30 C / 10 C): The suction, intercoolers and starting tank temperature are fixed, so ambient only acts through the wall's loss to the air. Warmer air takes less heat out, so the gas runs a little hotter and the tank holds a little less. But the settled pressure is the pressure at ambient, and 10 K warmer ambient raises it by about 3 %, which outweighs the smaller mass. The gas has less far to cool, so the settle is shorter. The work per kilogram changes by less than 0.1 %.
- **target pressure** (300 bar / 200 bar): A higher target means more gas, a longer fill, bigger stage ratios (with 7 stages fixed), so hotter discharges and more work per kilogram, and more compression heating in the tank.
- **gas** (argon): Argon is monatomic: its heat capacity ratio k is 1.67 against 1.40 for air, so compression heats it much more (an ideal adiabatic fill ends at k × T_in): much hotter discharges. The tank gets only a little hotter (+3 K), because the steel wall takes most of the heat. 300 SLPM is about the same number of molecules per second for both gases. At 242 bar argon is much closer to an ideal gas than air (Z = 0.99 against 1.08 at 50 °C), so more molecules fit before the target pressure: the fill is longer. Argon atoms are 1.38 times heavier, so the tank holds far more kilograms, and the work per kilogram is lower (work per molecule is higher, but each kilogram has fewer molecules). Argon also stores less heat per kilogram (cv about 340 against 760 J/(kg K) in the full tank), so the settle is shorter.
- **property model** (Peng-Robinson (air as N2/O2/Ar mixture)): Peng-Robinson is a simpler equation of state. At Gate 2 it put about 2.7 % more air in the same tank at the same pressure, so the fill should take longer. CoolProp's Peng-Robinson has no pseudo-pure air, so this row also switches to air as a N2/O2/Ar mixture. No prediction for the rest; the table shows how far the models disagree.
- **property model** (ideal gas): Real air at 242 bar is harder to squeeze than an ideal gas (Z ≈ 1.08 at the end of the fill), so the ideal-gas model should put more gas in the tank and take longer. No prediction for the rest; the table shows the size of real-gas effects.
- **fill mode** (300 bar, 20 °C reservoir, same mass flow (B)): Without a compressor there is no work and no discharge temperature (shown as —). The reservoir gas has the enthalpy of air at 300 bar and 20 °C. Air cools when it is throttled from that pressure (Joule-Thomson), so that enthalpy is lower than the enthalpy of the compressor's gas at 30 °C and the low tank pressure of the early fill. Same mass flow, less energy in: a cooler tank that takes more gas. Cascade fills get hot in practice because they are fast, not because of the source.
- **adiabatic fill switch** (on (no gas-wall heat flow during the fill)): With no heat flow to the wall the gas keeps all the heat of the fill: much hotter, far less gas at the target pressure. The settle is shorter, not longer: the heat that has to leave comes mostly from the work of pushing gas into the tank, which scales with the mass added, and the adiabatic fill adds 26 % less gas. In the first minute of the settle the small mass of hot gas dumps its heat into the cold wall.
- **solver tolerance** (1e-9): A numerical setting, not physics: a tighter tolerance must not change any answer.
<!-- why end -->

## Where the predictions were wrong, and why

<!-- lessons start -->
- **Work per kilogram** (compressor flow, aftercooler outlet temperature, tank volume (same wall), wall mass, wall specific heat, outer heat transfer coefficient): I expected a hotter tank to cost more work per kilogram, because a hotter tank reaches each pressure with fewer kilograms. The run showed the opposite. What sets the work per kilogram is the shape of the pressure path: at what fraction of the final pressure each kilogram goes in. Every fill starts at 20 °C and ends at the same 242 bar; a tank that ends hotter has risen further in temperature during the fill, so its early kilograms went in at a smaller fraction of the final pressure. Averaged over the added mass, P/P_end is 0.462 with a 30 kg wall, 0.464 in the base and 0.469 with a 120 kg wall, in the same order as the work per kilogram (0.1806, 0.1812, 0.1819 kWh/kg). The effects are a few tenths of a percent.
- **compressor flow**: With a faster fill the gas is hotter early and late, so the shape hardly changes and the change stays below 0.1 %.
- **tank volume (same wall)**: Settle time: I expected more gas per square metre of wall to cool more slowly. But the area for heat loss grows with the volume (75 L has 31 % more area than 50 L) while the heat capacity of gas plus wall grows only 11 %, because the fixed 60 kg wall dominates it. The cooling time constant (heat capacity / (h × area)) gets shorter.
- **initial tank pressure**: Going down to 0.1 bar, I predicted small but visible opposite changes. The gas mass and settled pressure do move the expected way (-0.03 %), but 0.9 bar of cushion is too small to clear the 0.1 % threshold.
- **inner heat transfer coefficient during the fill**: I predicted the work per kilogram would follow the gas temperature. It moves by only -0.01 % (doubling) and +0.02 % (halving): at 500 W/(m² K) the gas already sits close to the wall temperature all through the fill, so the coefficient hardly changes the pressure path (the peak gas temperature moves by 0.4 K). Changes this small have no meaningful direction.
- **inner heat transfer coefficient after the fill**: I predicted a shorter settle with a doubled inside coefficient. It is shorter, but only by 0.08 %, below the 0.1 % threshold: the outside coefficient is about 50 times smaller and controls the settle (halving the inside coefficient does lengthen it by 0.17 %).
- **outer heat transfer coefficient**: Halving the outside coefficient moves the work per kilogram by only -0.08 %, under the 0.1 % threshold.
- **ambient temperature (tank starts at 20 C)**: I predicted a small rise in work per kilogram with warmer air (hotter tank). By the lesson on work per kilogram it actually falls slightly, but only by 0.05 %, under the threshold.
- **gas**: I predicted a shorter fill because argon heats more. Two things beat that: the steel wall keeps the tank only 3 K hotter, and argon at 242 bar is nearly ideal (Z = 0.99) while air is not (Z = 1.08), so about 7 % more molecules fit. I also expected a longer settle from the hotter tank, but the heat capacity of the argon in the tank is about a third smaller than air's, so it cools faster.
- **adiabatic fill switch**: I predicted a longer settle because the gas ends 103 K hotter. But hot is not the same as a lot of heat: the gas holds little heat compared with the 60 kg wall, and the total heat to shed scales with the mass added (the flow work, roughly R × T per kilogram), which is 26 % smaller. Once the gas has warmed the cold wall, gas and wall sit closer to ambient than in the base case and finish sooner.
<!-- lessons end -->
