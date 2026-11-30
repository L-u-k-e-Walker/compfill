# STATUS

- **Current phase:** 1 (properties + steady-state compressor train): complete, waiting at
  **GATE 1**.
- **Branch:** `phase-1` (not merged, not pushed). `main` has Phase 0.
- **Gate 1 material:** `studies/gate1_air_sweep/README.md` (sweep for air, 1 atm / 20 °C →
  3,500 psig at 100 SLPM CGA), `sweep.png`, `stages.png`, CSVs. Tests: 46 pass, verification
  plots in `reports/verification/`.
- **Waiting for:** your approval of Gate 1, and a view on the assumed inputs that drive the
  stage count:
  - stage η_s 0.75;
  - η_mech 0.95, η_motor 0.92;
  - intercooler and aftercooler outlets at 30 °C.
- **Next step after approval:** merge `phase-1` → `main`, branch `phase-2`. Then:
  - tank model, fill modes A and B, settle, overfill;
  - tests 3, 5 and 6 (Johnson et al. 2015);
  - Gate 2: one full fill with all key outputs.
- **Open:** "21C 1atm" was implemented as the CGA 70 °F = 21.11 °C preset; say if you meant
  exactly 21.00 °C.
