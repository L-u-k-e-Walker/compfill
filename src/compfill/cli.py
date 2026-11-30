"""Command-line interface.

    compfill run CASE.yaml [--out DIR]     run a case, write report.md, data and figures
    compfill validate CASE.yaml            read a case and print every input with its source
    compfill sweep CASE.yaml [--out DIR] [--stages 1 8]
                                           stage-count sweep at the case's target pressure
    compfill examples                      list the example cases
    compfill app                           start the Streamlit app

Errors in the case file or the physics (two-phase states, failed property calls) are
printed as one clear message with exit code 2, not a traceback.
"""
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

from . import case as case_mod
from . import runner
from .props import PropertyError


def _print_inputs(c):
    w = max(len(r["input"]) for r in c.inputs)
    for r in c.inputs:
        print(f"  {r['input']:<{w}}  {r['value']:<28}  [{r['source']}]")


def cmd_run(args):
    c = case_mod.load_case(args.case)
    print(f"{c.name}  (mode {c.mode}, {c.fluid.label}, {c.fluid.backend})")
    if args.stages:
        c.sweep = {"stages": args.stages}
    rr = runner.run(c)
    out = Path(args.out) if args.out else Path("runs") / Path(args.case).resolve().parent.name
    files = runner.write_outputs(rr, out)
    if not args.quiet:
        for k, (v, unit) in runner.summary(rr).items():
            print(f"  {k:<58} {'—' if v is None else f'{v:.6g}'} {unit}")
        for wmsg in runner.warnings(rr):
            print(f"  WARNING: {wmsg}")
    print(f"wrote {len(files)} files to {out}/")


def cmd_validate(args):
    c = case_mod.load_case(args.case)
    print(f"{c.name}: OK (mode {c.mode}, {c.fluid.label}, {c.fluid.backend})")
    _print_inputs(c)


def cmd_sweep(args):
    args.stages = args.stages or [1, 8]
    c = case_mod.load_case(args.case)
    c.sweep = {"stages": args.stages}
    if c.mode == "A":  # sweep at the target pressure without running the fill
        cfg = dict(c.cfg, mode="train")
        c = case_mod.build(cfg)
        c.sweep = {"stages": args.stages}
    if c.mode != "train":
        raise case_mod.CaseError("a stage-count sweep needs a compressor (mode A or train)")
    rr = runner.run(c)
    out = Path(args.out) if args.out else Path("runs") / (Path(args.case).resolve().parent.name + "_sweep")
    files = runner.write_outputs(rr, out)
    print(rr.sweep[["N", "ratio", "T_d_max_C", "spec_elec_kWh_kg", "meets_T_lim", "meets_r_max"]]
          .round(4).to_string(index=False))
    print(f"wrote {len(files)} files to {out}/")


def cmd_examples(args):
    for p in case_mod.example_paths():
        c = case_mod.load(p)
        print(f"{p}\n    {c.get('name', '')}")


def cmd_app(args):
    app = Path(__file__).resolve().parents[2] / "app" / "streamlit_app.py"
    sys.exit(subprocess.call([sys.executable, "-m", "streamlit", "run", str(app)]))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="compfill", description="Multistage compression and tank fill simulator")
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("run", help="run a case file")
    p.add_argument("case")
    p.add_argument("--out", help="output folder (default runs/<case folder name>)")
    p.add_argument("--stages", nargs=2, type=int, metavar=("MIN", "MAX"), help="also run a stage-count sweep")
    p.add_argument("--quiet", action="store_true")
    p.set_defaults(fn=cmd_run)
    p = sub.add_parser("validate", help="read a case and list every input with its source")
    p.add_argument("case")
    p.set_defaults(fn=cmd_validate)
    p = sub.add_parser("sweep", help="stage-count sweep at the case's target pressure")
    p.add_argument("case")
    p.add_argument("--out")
    p.add_argument("--stages", nargs=2, type=int, metavar=("MIN", "MAX"))
    p.set_defaults(fn=cmd_sweep)
    sub.add_parser("examples", help="list the example cases").set_defaults(fn=cmd_examples)
    sub.add_parser("app", help="start the Streamlit app").set_defaults(fn=cmd_app)
    args = ap.parse_args(argv)
    try:
        args.fn(args)
    except (case_mod.CaseError, PropertyError, ValueError, FileNotFoundError) as e:
        print(f"compfill: error: {e}", file=sys.stderr)
        sys.exit(2)


if __name__ == "__main__":
    main()
