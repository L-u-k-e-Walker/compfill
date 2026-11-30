# LOG

## 2026-11-29 — Phase 0 (recon + THEORY.md)
- Repo initialised (`main`: mission + .gitignore), working on branch `phase-0`.
- Env `fill` created with mamba from conda-forge: python 3.12.16, coolprop 8.0.0, numpy 2.5.5,
  scipy 1.18.1, pandas 3.1.1, matplotlib 3.11.2, plotly 7.2.0, streamlit 1.67.0, pyyaml 6.0.3,
  pytest 9.2.0.
  - `environment.yml` is hand-pinned to these versions (the full `conda env export` has 260
    platform-specific lines, so it is not portable).
  - `requirements.txt` has the same pins for pip. A CoolProp 8.0.0 win_amd64 cp312 wheel
    exists on PyPI (checked with `pip download --platform win_amd64`).
- Recon scripts `recon/01`–`05`; findings in `docs/RECON.md`. Main surprises:
  - HEOS mixture flashes other than PT can hang (26/1512 cases > 20 s) or return silently
    wrong results (O2/CO2 PH, 15 K off, no error).
  - Imposing the gas phase disables the stability test.
  - CoolProp extrapolates silently above Tmax.
  - A PR PH flash clears the imposed phase.
  - Phase envelopes are unreliable (N2/H2 cricondentherm 1024 K; CH4/CO2 fails).
- Strategy adopted: PT/DT calls only, own bracketed inverse solves with residual checks,
  Tc-based two-phase guard plus an unimposed stability check below it. Prototype
  (`recon/03`) matches CoolProp to 1e-9 K and is faster.
- First run of recon/01 hung inside a CoolProp call (unkillable from Python). Rewrote it to
  run each flash in a forked process with a 20 s timeout (`recon/_killable.py`).
- Literature (full texts read via a pypdf install in the session scratchpad, not in the env):
  - Woodfield 2007 (charging correlation Eq. 5) and Woodfield 2008 (h = 500/250/4.5 W/m2K,
    wall properties);
  - ISO 1217:2009 Annex F (20 °C, 100 kPa, 0 RH);
  - CGA S-1.2-1980 §2.10 (free air 14.7 psia, 60 °F);
  - NIST cryogenic cp fits (304 SS 469, 6061-T6 954 J/kgK at 300 K).
  - Could not read: the CGA handbook (70 °F basis, secondary only) and AME 2020 H2-fill paper
    (HTTP 403).
- THEORY.md drafted; six decisions listed in its section 12. **Stopped at GATE 0.**
