# Gate 1 — stage-count sweep, air to 3,500 psig

Steady-state compressor train (docs/THEORY.md section 4). Re-run with:

    conda run -n fill python studies/gate1_air_sweep/run_sweep.py

## Case

| Input | Value | Source |
|---|---|---|
| gas | air, CoolProp pseudo-pure (Lemmon et al. 2000), HEOS | THEORY 2.1 |
| suction | 1 atm, 20 °C | mission |
| delivered | 3,500 psig = 242.33 bar a (after the aftercooler) | Gate 0 decision 4 |
| flow | 100 SLPM at 70 °F / 1 atm (CGA) = 2.000 g/s | Gate 0 decision 2; the flow only scales power, not the per-kg results |
| stage isentropic efficiency | 0.75, all stages | **assumed** |
| mechanical × motor efficiency | 0.95 × 0.92 | **assumed** |
| intercooler / aftercooler gas outlet | 30 °C | **assumed** |
| cooler pressure drop | 1 % of cooler inlet pressure | assumed, approved at Gate 0 |
| limits for auto mode | discharge ≤ 150 °C, ratio ≤ 4 per stage | assumed, approved at Gate 0 |
| stage ratios | equal | THEORY 4.1 |

## Results

![sweep](sweep.png)

| N | ratio | hottest discharge °C | electric kWh/kg | electric kWh per std m³ (CGA) | isothermal eff. (electric) | meets 150 °C | meets r ≤ 4 |
|---|---|---|---|---|---|---|---|
| 1 | 241.6 | 1311 | 0.466 | 0.560 | 0.27 | no | no |
| 2 | 15.62 | 500 | 0.308 | 0.370 | 0.41 | no | no |
| 3 | 6.27 | 308 | 0.269 | 0.322 | 0.48 | no | no |
| 4 | 3.97 | 226 | 0.251 | 0.301 | 0.51 | no | yes |
| 5 | 3.02 | 180 | 0.241 | 0.289 | 0.53 | no | yes |
| 6 | 2.52 | 152.1 | 0.235 | 0.282 | 0.54 | no (by 2 K) | yes |
| **7** | **2.21** | **132.9** | **0.231** | **0.277** | **0.55** | **yes** | **yes** |
| 8 | 2.00 | 118.9 | 0.228 | 0.273 | 0.56 | yes | yes |

Auto mode picks **N = 7**. The limiting criterion is the 150 °C discharge limit. The ratio
limit alone would allow N = 4.

The isothermal reversible minimum is 0.128 kWh/kg of shaft work, or 0.146 kWh/kg electric after
the assumed 0.874 drive efficiency (dashed line). No compressor can do better than that.

Per stage at N = 7 ([stages_N7.csv](stages_N7.csv); N = 4 in [stages_N4.csv](stages_N4.csv)):

![stages](stages.png)

| stage | suction bar | discharge bar | discharge °C | work kJ/kg | cooler duty W |
|---|---|---|---|---|---|
| 1 | 1.01 | 2.24 | 119.0 | 99.8 | 180 |
| 2 | 2.22 | 4.89 | 132.3 | 103.2 | 208 |
| 3 | 4.85 | 10.70 | 132.4 | 103.2 | 209 |
| 4 | 10.60 | 23.41 | 132.5 | 103.3 | 212 |
| 5 | 23.17 | 51.19 | 132.7 | 103.5 | 218 |
| 6 | 50.67 | 111.93 | 132.9 | 104.5 | 231 |
| 7 | 110.81 | 244.78 | 132.2 | 108.1 | 248 (aftercooler) |

## What the numbers say

1. **Diminishing returns.**
   - Going from 1 to 3 stages cuts energy by 42 %.
   - From 4 to 8 stages it falls by only 9 %.
   - The stage count above about 4 is set by the **temperature limit**, not by energy.
2. **Stage 1 runs cooler** (119 °C vs about 132 °C) because its suction is 20 °C while the
   others start at the 30 °C intercooler outlet.
3. **Optimal ratios** at N = 7 give stage 1 a larger ratio (2.51) and the last stages smaller
   ones (2.06), but save only **0.07 %** of the work. Equal ratios are effectively optimal here.
4. **Real-gas effects are small for air on energy (about 1 %) but visible on the cooling side.**
   - At high pressure the coolers remove **more heat than the stage added as work**: stage 7 does
     216 W of work, and its aftercooler removes 248 W.
   - Over the whole train, work − heat = ṁ (h_delivered − h_suction) = −27.4 kJ/kg × ṁ.
   - Reason: air at 242 bar and 30 °C has a lower enthalpy than at 1 atm and 20 °C.
     Compressed air is "denser in energy-poor form": the molecules attract one another, the
     effect that also makes air cool when throttled (Joule–Thomson).
   - An ideal gas would give work − heat = ṁ c_p (30 − 20 °C) = +10 kJ/kg × ṁ.
5. **Backends.**
   - HEOS vs Peng–Robinson: PR is 0.6 % lower in energy and 0.5–1.9 K lower in discharge
     temperature at N ≥ 4.
   - Ideal gas (constant c_p): about 1 % lower energy at N ≥ 4, but 194 K too hot at N = 1,
     because a constant c_p is wrong over a 1,300 K rise.
6. **The answer depends strongly on the assumed stage efficiency** ([eta_sensitivity.csv](eta_sensitivity.csv)):

| η_s | 0.65 | 0.70 | 0.75 | 0.80 | 0.85 | 0.90 |
|---|---|---|---|---|---|---|
| auto N | 7 | 7 | 7 | 6 | 6 | 6 |
| electric kWh/kg at that N | 0.266 | 0.247 | 0.231 | 0.220 | 0.207 | 0.196 |

   The 150 °C limit and η_s are the two inputs that drive the stage count. Neither has a source
   here: both are assumed.

## Limits of this result

- Steady state at the end-of-fill pressure, the worst case for ratio and temperature.
- During a fill (Phase 2) the ratios start lower and rise.
- Dry air; no moisture knock-out.
- Equal-ratio idealisation (THEORY 6.2).
