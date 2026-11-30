"""Run a Case (from case.py) and write its outputs. Shared by the CLI and the app."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from . import plotstyle, report, units
from .case import Case
from .fill import CompressorSupply, overfill, run_fill
from .train import TrainSpec, auto_stages, run_train, stage_sweep

LIMITS = ("Estimation and learning tool, not for pressure-vessel or safety-critical design. Lumped tank gas "
          "and wall (no temperature gradients), quasi-steady compressor, no valve or line dynamics, dry "
          "single-phase gas only.")


@dataclass
class RunResult:
    case: Case
    fill: object | None           # FillResult (modes A, B, T)
    train: object | None          # TrainResult: steady state (mode train) or at the end of the fill (A)
    T_lim: float | None
    sweep: pd.DataFrame | None


def run(case: Case) -> RunResult:
    fill, train, T_lim, sweep_P = None, None, None, None
    if case.mode == "train":
        a = case.train_args
        spec = a["spec"]
        if a["N"] == "auto":
            _, train, _ = auto_stages(case.fluid, spec, a["P_in"], a["T_in"], a["P_out"], a["m_dot"])
        else:
            train = run_train(case.fluid, TrainSpec(**{**asdict(spec), "N": int(a["N"])}),
                              a["P_in"], a["T_in"], a["P_out"], a["m_dot"])
        T_lim, sweep_P = spec.T_lim, a["P_out"]
        sup_args = (spec, a["P_in"], a["T_in"], a["m_dot"])
    else:
        fc = case.fill_case
        fill = overfill(fc) if case.target_is == "settled" else run_fill(fc)
        if isinstance(fc.supply, CompressorSupply):
            train, T_lim = fill.train_end, fc.supply.spec_run.T_lim
            sweep_P = fill.end_fill.P
            sup_args = (fc.supply.spec, fc.supply.P_in, fc.supply.T_in, fc.supply.m_dot)
    sweep = None
    if case.sweep and sweep_P is not None:
        lo, hi = case.sweep.get("stages", [1, 8])
        spec, P_in, T_in, m_dot = sup_args
        sweep = stage_sweep(case.fluid, spec, P_in, T_in, sweep_P, m_dot, range(int(lo), int(hi) + 1))
    return RunResult(case, fill, train, T_lim, sweep)


def summary(rr: RunResult) -> dict:
    """Key outputs as {name: [value, unit]} (JSON friendly)."""
    u = report.Units(rr.case.p_unit, rr.case.T_unit)
    if rr.fill is not None:
        out = report.key_outputs(rr.fill, rr.case.reference, u)
    else:
        tr = rr.train
        rho_ref = units.reference_density(rr.case.fluid, rr.case.reference)
        out = {"number of stages": (tr.N, ""), "stage ratio": (tr.stages[0].r, "–"),
               "delivered pressure": (u.p(tr.P_out), u.p_label),
               "hottest discharge": (u.T(tr.T_d_max), u.T_label), "discharge limit": (u.T(rr.T_lim), u.T_label),
               "shaft power": (tr.W_shaft / 1e3, "kW"), "electric power": (tr.W_elec / 1e3, "kW"),
               "specific electric energy": (tr.W_elec / tr.m_dot / 3.6e6, "kWh/kg"),
               f"specific electric energy per standard m³ ({rr.case.reference.name})":
                   (tr.W_elec / tr.m_dot / 3.6e6 * rho_ref, "kWh/m³"),
               "intercooler duty": (tr.Q_ic / 1e3, "kW"), "aftercooler duty": (tr.Q_ac / 1e3, "kW"),
               "train isentropic efficiency": (tr.eta_s_train, "–"),
               "overall isothermal efficiency, shaft": (tr.eta_iso_shaft, "–"),
               "overall isothermal efficiency, electric": (tr.eta_iso_elec, "–")}
    return {k: [None if v is None else float(v), unit] for k, (v, unit) in out.items()}


def warnings(rr: RunResult) -> list[str]:
    if rr.fill is not None:
        return rr.fill.warnings
    return rr.train.warnings if rr.train is not None else []


def markdown(rr: RunResult) -> str:
    c = rr.case
    u = report.Units(c.p_unit, c.T_unit)
    mode_name = {"A": "compressor fill (mode A)", "B": "cascade / reservoir fill (mode B)",
                 "T": "supply at a given temperature (mode T)", "train": "steady-state compressor train"}[c.mode]
    lines = [f"# {c.name}", "", f"*{LIMITS}*", "", f"- Mode: {mode_name}",
             f"- Gas: {c.fluid.label}, property model {c.fluid.backend}",
             f"- Standard reference conditions: {c.reference.describe()}",
             f"- Fill target: {'settled pressure (overfill solver)' if c.target_is == 'settled' else 'end-of-fill pressure'}"
             if c.mode != "train" else "- Target: delivered pressure",
             "", "## Inputs and their sources", "", "| input | value | source |", "|---|---|---|"]
    lines += [f"| {r['input']} | {r['value']} | {r['source']} |" for r in c.inputs]
    if rr.fill is not None:
        lines += ["", report.markdown(rr.fill, "Results", c.reference, u).replace("## Results", "## Results", 1)]
    else:
        lines += ["", "## Results", "", "| Output | Value | Unit |", "|---|---|---|"]
        lines += [f"| {k} | {report._fmt(v) if v is not None else '—'} | {unit} |" for k, (v, unit) in summary(rr).items()]
        lines += report.stage_markdown(rr.train, u, "Per stage:")
        if rr.train.warnings:
            lines += ["", "Warnings:", ""] + [f"- {w}" for w in rr.train.warnings]
    if rr.sweep is not None:
        cols = ["N", "ratio", "T_d_max_C", "spec_elec_kWh_kg", "eta_iso_elec", "meets_T_lim", "meets_r_max"]
        lines += ["", "## Stage-count sweep (equal ratios, at the end-of-fill / delivered pressure)", "",
                  "| " + " | ".join(cols) + " |", "|" + "---|" * len(cols)]
        for _, r in rr.sweep[cols].iterrows():
            lines.append("| " + " | ".join(report._fmt(v) if isinstance(v, float) else str(v) for v in r) + " |")
    return "\n".join(lines) + "\n"


def write_outputs(rr: RunResult, outdir) -> list[Path]:
    """Report, data and figures into outdir. Returns the files written."""
    plotstyle.apply()
    out = Path(outdir)
    out.mkdir(parents=True, exist_ok=True)
    files = []

    def w(name):
        files.append(out / name)
        return out / name

    w("report.md").write_text(markdown(rr))
    w("summary.json").write_text(json.dumps({"name": rr.case.name, "outputs": summary(rr),
                                             "warnings": warnings(rr)}, indent=2))
    if rr.fill is not None:
        rr.fill.series.to_csv(w("history.csv"), index=False)
        report.plot_history(rr.fill, w("history.png"))
        if rr.fill.totals_fill["E_elec"] > 0:
            report.plot_sankey(rr.fill, w("sankey.png"))
    if rr.train is not None:
        report.plot_stages(rr.train, rr.T_lim, w("stages.png"))
        report.plot_ts(rr.train, rr.case.fluid, w("ts.png"))
    if rr.sweep is not None:
        rr.sweep.to_csv(w("sweep.csv"), index=False)
        report.plot_sweep(rr.sweep, rr.T_lim, w("sweep.png"))
    return files
