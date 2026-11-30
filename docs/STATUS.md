# STATUS

- **Current phase:** 2 (tank fill modes A/B, settle, overfill, tests 3/5/6): complete,
  waiting at **GATE 2**.
- **Branch:** `phase-2` (not merged, not pushed). `main` has Phases 0–1.
- **Gate 2 material:**
  - `studies/gate2_air_fill/README.md`: one full fill with all key outputs, plus the overfill
    answer;
  - `report.md`, figures;
  - test 6 comparison in `studies/test6_johnson2015/`.
  - Tests: 60 pass; verification plots in `reports/verification/`.
- **Waiting for:** your approval of Gate 2. Biggest assumptions in the Gate 2 case:
  - wall mass 60 kg;
  - h_in 500 W/m²K, which test 6 shows overcools plastic-lined tanks;
  - stage η_s 0.75.
- **Next step after approval:** merge `phase-2` → `main`, branch `phase-3`. Then:
  - CLI with YAML case files, including examples: air, N2, an N2/O2 mixture, CO2 below its
    critical issues, H2;
  - the Streamlit app with knobs, plots and a Plotly Sankey.
