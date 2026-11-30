"""GATE 2: one full compressor fill (mode A) with all key outputs, plus the overfill answer.

Case: air from 1 atm / 20 °C into a 50 L steel cylinder to 3,500 psig at 300 SLPM
(CGA reference), stage count from auto mode, then settle to ambient. Every input and
its source is printed to run_log.txt and listed in README.md.

Run:  conda run -n fill python studies/gate2_air_fill/run.py
Outputs (this folder): report.md, history.csv, history.png, stages.png, ts.png, sankey.png,
overfill_history.png
"""
from pathlib import Path

from compfill import plotstyle, report, units
from compfill.fill import CompressorSupply, FillCase, overfill, run_fill
from compfill.props import Fluid
from compfill.tank import Tank, WallLayer
from compfill.train import DEFAULT_SOURCES, TrainSpec

HERE = Path(__file__).parent
plotstyle.apply()


def make_case():
    air = Fluid("air")
    tank = Tank(V=0.050, layers=[WallLayer(mass=60.0, material="steel_CrMo", mass_source="assumed")])
    m_dot = units.std_to_mass_flow(300.0, "SLPM", air)
    supply = CompressorSupply(P_in=units.pressure_to_SI(1.0, "atm"), T_in=units.temperature_to_SI(20.0, "C"),
                              m_dot=m_dot, spec=TrainSpec(), N="auto")
    return FillCase(fluid=air, tank=tank, supply=supply, P_target=units.pressure_to_SI(3500.0, "psig"),
                    P0=units.pressure_to_SI(1.0, "atm"), T0=units.temperature_to_SI(20.0, "C"))


def main():
    case = make_case()
    t, sup = case.tank, case.supply
    print("INPUTS")
    print(f"  gas: {case.fluid.label} ({case.fluid.backend})")
    print(f"  tank: V = {t.V * 1e3:.1f} L, D = {t.D:.4f} m, L = {t.L:.4f} m, A_in = A_out = {t.A_in:.4f} m2 "
          f"[{t.area_source}]")
    for layer in t.layers:
        print(f"  wall layer: {layer.mass} kg [{layer.mass_source}], cp {layer.cp} J/kgK [{layer.cp_source}]")
    print(f"  h_in fill / settle / h_out: {t.h_in_fill} / {t.h_in_settle} / {t.h_out} W/m2K "
          f"[Woodfield et al. 2008, assumed transferable]")
    print(f"  flow: 300 SLPM at {units.reference().describe()} = {sup.m_dot * 1e3:.4f} g/s")
    print(f"  suction 1 atm, 20 °C; tank initially 1 atm, 20 °C; ambient {case.T_amb - 273.15:.1f} °C [assumed]")
    print(f"  end-of-fill target 3,500 psig = {case.P_target / 1e5:.4f} bar a")
    print(f"  train defaults: {DEFAULT_SOURCES}")

    res = run_fill(case)
    md = [f"# Gate 2 — compressor fill, air to 3,500 psig\n",
          report.markdown(res, "Fill to 3,500 psig end-of-fill pressure, then settle")]
    res.series.to_csv(HERE / "history.csv", index=False)
    report.plot_history(res, HERE / "history.png")
    report.plot_stages(res.train_end, case.supply.spec_run.T_lim, HERE / "stages.png")
    report.plot_ts(res.train_end, case.fluid, HERE / "ts.png")
    report.plot_sankey(res, HERE / "sankey.png")

    case2 = make_case()
    res2 = overfill(case2)
    md.append("\n" + report.markdown(res2, "Overfill: end-of-fill pressure that settles to 3,500 psig"))
    report.plot_history(res2, HERE / "overfill_history.png")
    (HERE / "report.md").write_text("\n".join(md) + "\n")
    print("\n" + "\n".join(md))


if __name__ == "__main__":
    main()
