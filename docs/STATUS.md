# STATUS

- **Current phase:** 3 (CLI + YAML case files + Streamlit app): complete, waiting at
  **GATE 3**.
- **Branch:** `phase-3` (not merged, not pushed). `main` has Phases 0–2.
- **Gate 3 material:**
  - `examples/README.md` and the 7 example folders (case.yaml + output/);
  - the app: `conda run -n fill compfill app`, or
    `conda run -n fill streamlit run app/streamlit_app.py`;
  - CLI: `compfill run|validate|sweep|examples|app`.
  - Tests: 77 pass.
- **Waiting for:** your try-out of the app and CLI, and Gate 3 approval.
- **Next step after approval:** merge `phase-3` → `main`, branch `phase-4` (docs). Then:
  - README (install, usage, examples);
  - "how it works" walkthrough mapping equations to code;
  - "what changes when" table, with each predicted direction confirmed by a test or sweep.
