# STATUS

- **Current phase:** 0 (recon + THEORY.md) — complete, waiting at **GATE 0**.
- **Branch:** `phase-0` (not merged, not pushed).
- **Waiting for:** your read and approval of `docs/THEORY.md`, and answers to its section 12
  decisions:
  1. standard volume basis
  2. default reference conditions
  3. train isentropic efficiency definition
  4. 3,500 psig vs 241 bar(a)
  5. assumed defaults
  6. ratio schedule during a fill
- **Next step after approval:** merge `phase-0` → `main`, branch `phase-1`. Then:
  - `props.py`, `units.py`, `train.py`;
  - tests 1, 2, 4;
  - Gate 1 stage-count sweep for air, 1 atm / 20 °C → 3,500 psig.
- **Open items:** verification test 6 needs an independent published real-gas example
  (RECON §9); a paper or textbook example from you would help.
