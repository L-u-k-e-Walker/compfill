"""The 'what changes when' table (docs/WHAT_CHANGES_WHEN.md): every knob, up and down.

Runs studies/what_changes_when/study.py --check (53 fills, 8 in parallel) and
checks that every measured direction agrees with the expected one, and that every wrong
original prediction has a lesson. Expected = the prediction written before the first
run, or, where that was wrong, the revised prediction with its lesson (the doc keeps
both).
"""
import subprocess
import sys
from pathlib import Path

STUDY_DIR = Path(__file__).resolve().parents[1] / "studies" / "what_changes_when"


def _study():
    # The study's base case and helpers, for single in-process runs.
    if str(STUDY_DIR) not in sys.path:
        sys.path.insert(0, str(STUDY_DIR))
    import study
    return study


def test_every_knob_moves_the_outputs_the_expected_way():
    # Its own Python process: the study's worker pool must not inherit pytest's state
    # (after the Streamlit AppTest tests, spawned workers re-import the wrong main module).
    r = subprocess.run([sys.executable, str(STUDY_DIR / "study.py"), "--check"],
                       capture_output=True, text=True, timeout=1200)
    assert r.returncode == 0, r.stdout[-4000:] + r.stderr[-4000:]
    assert "disagreeing with the (revised) expectation: 0" in r.stdout


def test_tank_side_is_independent_of_the_compressor_settings():
    """Knobs inside the compressor leave the tank results unchanged: the gas always enters
    the tank at the aftercooler outlet temperature. (Only while the tank is above the
    suction pressure: below it the train idles and gas enters at the suction temperature,
    THEORY 4.1, so the suction pressure is left at the base 1 atm here.)"""
    st = _study()
    base = st.run_cfg(st.make_cfg({}))
    other = st.run_cfg(st.make_cfg({"compressor.efficiency": 0.6, "compressor.stages": 5,
                                    "compressor.intercooler_outlet": "45 C",
                                    "compressor.cooler_pressure_drop": 0.03}))
    for k in ("t_fill", "T_g", "P_set", "m"):
        assert abs(other[k] / base[k] - 1) < 1e-6, k
    assert other["e_spec"] != base["e_spec"]
