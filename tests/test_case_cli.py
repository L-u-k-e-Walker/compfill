"""Case files (YAML), the CLI and the runner."""
import json
import math

import pytest

from compfill import case as case_mod
from compfill import cli, runner
from compfill.case import CaseError, parse


def test_parse_quantities():
    assert parse("3500 psig", "pressure") == pytest.approx(242.3298e5, rel=1e-6)
    assert parse("20 C", "temperature") == pytest.approx(293.15)
    assert parse("68 °F", "temperature") == pytest.approx(293.15)
    assert parse("50 L", "volume") == pytest.approx(0.05)
    assert parse("60 kg", "mass") == 60.0
    assert parse("6 g/s", "flow") == ("mass", pytest.approx(0.006))
    assert parse("300 SLPM", "flow") == ("std", 300.0, "SLPM")
    assert parse("24 h", "time") == 86400.0
    assert parse("1 mm", "length") == pytest.approx(1e-3)
    with pytest.raises(CaseError, match="give a unit"):
        parse(200, "pressure", "fill.target_pressure")
    with pytest.raises(CaseError, match="unknown unit"):
        parse("200 furlongs", "pressure")


@pytest.mark.parametrize("path", case_mod.example_paths(), ids=lambda p: p.parent.name)
def test_every_example_builds(path):
    c = case_mod.load_case(path)
    assert c.inputs and all({"input", "value", "source"} <= set(r) for r in c.inputs)


def test_defaults_are_labelled_with_their_source():
    c = case_mod.load_case(case_mod.example_paths()[0].parent.parent / "n2_cascade" / "case.yaml")
    rows = {r["input"]: r for r in c.inputs}
    assert rows["heat_transfer.h_in_fill"]["source"].startswith("Woodfield")
    assert rows["reservoir.pressure"]["source"] == "user"
    assert "Gate 0" in rows["ambient_temperature"]["source"] or rows["ambient_temperature"]["source"] == "user"


def test_missing_required_input():
    with pytest.raises(CaseError, match="missing required input 'fill.target_pressure'"):
        case_mod.build({"gas": "N2", "mode": "B", "reservoir": {"pressure": "300 bar", "temperature": "20 C",
                                                                 "flow": "5 g/s"}, "tank": {"volume": "10 L"}})


def test_yaml_case_reproduces_gate2_overfill():
    """examples/air_3500psig is the Gate 2 overfill case: same answer through the YAML path."""
    c = case_mod.load_case(case_mod.example_paths()[0].parent.parent / "air_3500psig" / "case.yaml")
    c.sweep = None
    c.fill_case.n_out = 30
    rr = runner.run(c)
    assert rr.fill.end_fill.P / 1e5 == pytest.approx(288.86, abs=0.01)   # Gate 2 README
    assert rr.fill.P_settled_inf / 1e5 == pytest.approx(242.33, abs=0.01)


def test_cli_run_writes_outputs(tmp_path, capsys):
    path = case_mod.example_paths()[0].parent.parent / "n2_cascade" / "case.yaml"
    cli.main(["run", str(path), "--out", str(tmp_path), "--quiet"])
    names = {p.name for p in tmp_path.iterdir()}
    assert {"report.md", "summary.json", "history.csv", "history.png"} <= names
    s = json.loads((tmp_path / "summary.json").read_text())
    P = s["outputs"]["end-of-fill pressure"][0]
    assert math.isclose(P, 200.0, rel_tol=1e-6)
    assert "Inputs and their sources" in (tmp_path / "report.md").read_text()


def test_cli_phase_stop_is_a_clean_error(tmp_path, capsys):
    path = case_mod.example_paths()[0].parent.parent / "co2_condenses" / "case.yaml"
    with pytest.raises(SystemExit) as e:
        cli.main(["run", str(path), "--out", str(tmp_path), "--quiet"])
    assert e.value.code == 2
    err = capsys.readouterr().err
    assert "two-phase" in err and "settle phase" in err and "Traceback" not in err


def test_cli_sweep_on_train_case(tmp_path, capsys):
    path = case_mod.example_paths()[0].parent.parent / "air_train_sweep" / "case.yaml"
    cli.main(["sweep", str(path), "--out", str(tmp_path), "--stages", "5", "8"])
    out = capsys.readouterr().out
    assert "meets_T_lim" in out and (tmp_path / "sweep.png").exists()
