"""The Streamlit app, driven headlessly with streamlit.testing.AppTest."""
from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

APP = str(Path(__file__).resolve().parents[1] / "app" / "streamlit_app.py")


def _run(example_substring, **changes):
    at = AppTest.from_file(APP, default_timeout=300)
    at.run()
    names = at.sidebar.selectbox[0].options
    at.sidebar.selectbox[0].set_value(next(n for n in names if example_substring in n)).run()
    for label, value in changes.items():
        next(w for w in at.sidebar.selectbox if w.label == label).set_value(value).run()
    at.button[0].click().run()
    return at


def test_app_runs_an_example_and_shows_results():
    at = _run("cascade")
    assert not at.exception and not at.error
    assert len(at.tabs) == 8


def test_app_unit_switch_keeps_the_physics():
    """Switching display units converts the inputs; the result must not change."""
    a = _run("cascade")
    b = _run("cascade", **{"Pressure unit": "psig", "Temperature unit": "F"})
    assert not b.exception and not b.error

    def end_P_pa(at, unit):
        df = at.dataframe[0].value
        v = float(df[df.output == "end-of-fill pressure"].value.iloc[0])
        from compfill.units import pressure_to_SI
        return pressure_to_SI(v, unit)

    assert end_P_pa(b, "psig") == pytest.approx(end_P_pa(a, "bar"), rel=1e-3)


def test_app_shows_phase_stop_as_message():
    at = _run("CO2 fill to 75 bar")
    assert not at.exception
    assert at.error and "two-phase" in at.error[0].value
