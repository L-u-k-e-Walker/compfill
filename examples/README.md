# Example cases

Each folder holds a `case.yaml`, the CLI output (`output/`: report.md, summary.json, CSVs,
figures) and `run_log.txt`. Re-run any of them with:

    compfill run examples/<folder>/case.yaml --out examples/<folder>/output

or open them in the app (`compfill app`, "Start from example").

| Folder | What it shows | Headline result |
|---|---|---|
| `air_3500psig` | mode A compressor fill, **overfill solver** (target = settled pressure), stage sweep; outputs in psig | stop at 4,175 psig → settles to 3,500 psig; 7 stages; 37.7 min; 0.188 kWh/kg |
| `air_train_sweep` | steady-state train only, stage-count sweep (the Gate 1 case) | auto N = 7, hottest discharge 132.9 °C, 0.231 kWh/kg |
| `n2_cascade` | mode B: 300 bar bank → empty 10 L cylinder through a 1 mm real-gas orifice, no compressor | 200 bar in 41 s, gas 55 °C (steel wall absorbs much of the heat), settles to 171.7 bar |
| `nitrox32_scuba` | **N2/O2 mixture** (68/32) with the HEOS mixture model into an aluminium cylinder | 232 bar in 22.6 min, settles to 210.9 bar |
| `co2_gas_fill` | **CO2 below its critical issues**: gas fill to 45 bar, all states single-phase; strong real-gas effect (Z = 0.75) | settles to 41.8 bar |
| `co2_condenses` | **expected to stop**: 75 bar end-of-fill packs CO2 denser than saturated vapour at 20 °C (194 kg/m³), so it would condense while cooling | stops in the settle phase at 61.4 bar, 23 °C with a two-phase message (exit code 2) |
| `h2_350bar` | **H2** from 20 bar into a 50 L Type 3 tank (wall masses derived from Woodfield 2008 vessel A) | 350 bar in 8.1 min, 4 stages, gas 62 °C, settles to 305 bar; 1.18 kWh/kg |

Why `co2_condenses` stops at 75 bar but a 65 bar fill would not: what decides condensation on
cooling is the **density**, not the end-of-fill pressure.
- At constant mass the gas cools toward 20 °C, and it reaches the saturation line only if
  m/V > 194 kg/m³.
- A 65 bar fill ends at about 39 °C and 174 kg/m³. It settles to 55.2 bar, still gas,
  although 65 bar is above the 57.3 bar saturation pressure at 20 °C.

All inputs not given in a case file take documented defaults. `report.md` lists every input
with its source ("user", the citation, or "assumed").
