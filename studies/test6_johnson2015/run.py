"""Verification test 6: compare compfill with the Sandia H2 fill measurements of
Johnson et al. 2015 (src/compfill/data_johnson2015.py, docs/RECON.md section 9).

Three comparisons, from most to least independent:

(a) Initial mass: the EOS mass at the reported (P0, T0) in 36.9 L vs the
    reported initial mass.
(b) End state: the EOS temperature at the reported final mass and final
    pressure (13.79 MPa) vs the reported maximum gas temperature. This is a
    pure real-gas check: no heat transfer model involved.
(c) Dynamic fill (constant mass flow = filled mass / fill time, gas entering
    at the reported average inlet temperature, stop at the reported final
    mass), bracketed by two limits that need no wall data:
      - adiabatic (no heat to the wall),
      - wall held at room temperature (infinite heat capacity) with the cited
        default h_in = 500 W/(m2 K).
    Johnson et al. give no wall material properties, so a lumped wall with
    real heat capacity cannot be built without assumptions. Instead the
    effective h_in (wall at room temperature) that reproduces each measured
    maximum temperature is reported: if one value fits all cases, a lumped
    constant-h model is adequate for this tank with that value.

Run:  conda run -n fill python studies/test6_johnson2015/run.py
Outputs: comparison.csv, comparison.png in this folder.
"""
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import brentq

from compfill import plotstyle
from compfill.data_johnson2015 import CASES, DIAMETER, LINER_T, P_FINAL, T_ROOM, V_TANK, WRAP_T
from compfill.fill import FillCase, TemperatureSupply, run_fill
from compfill.plotstyle import SERIES, TEXT2
from compfill.props import Fluid
from compfill.tank import Tank, WallLayer

HERE = Path(__file__).parent
plotstyle.apply()
H2 = Fluid("H2")
D_IN = DIAMETER - 2 * (LINER_T + WRAP_T)
L_OVER_D = (V_TANK / (np.pi * D_IN ** 2 / 4)) / D_IN   # flat-ended cylinder of the same volume


def simulate(case_no, h_in, adiabatic):
    P0, tf, T0, Tin, mi, mf, mt, Tmax, _ = CASES[case_no]
    wall = WallLayer(mass=1e6, cp=1e3, mass_source="infinite heat capacity: wall stays at room T")
    tank = Tank(V=V_TANK, layers=[wall], L_over_D=L_OVER_D, h_in_fill=h_in)
    m0 = H2.state_PT(P0 * 1e6, T0 + 273.15).rho * V_TANK
    case = FillCase(H2, tank, TemperatureSupply(Tin + 273.15, mf / 1e3 / tf), P_target=P_FINAL,
                    P0=P0 * 1e6, T0=T0 + 273.15, Tw0=T_ROOM, T_amb=T_ROOM, adiabatic=adiabatic,
                    settle=False, n_out=60, rtol=1e-8)
    return run_fill(case, stop="mass", target=m0 + mf / 1e3)


def main():
    rows, histories = [], {}
    for c, (P0, tf, T0, Tin, mi, mf, mt, Tmax, note) in CASES.items():
        m0_eos = H2.state_PT(P0 * 1e6, T0 + 273.15).rho * V_TANK * 1e3
        rho_end = mt / 1e3 / V_TANK
        T_eos = brentq(lambda T: H2.state_DT(rho_end, T).P - P_FINAL, 250.0, 600.0)
        adi = simulate(c, 0.0, True)
        wall = simulate(c, 500.0, False)
        h_eff = brentq(lambda h: simulate(c, h, False).end_fill.T - (Tmax + 273.15), 1.0, 500.0, xtol=0.05)
        best = simulate(c, h_eff, False)
        histories[c] = (adi, wall, best)
        rows.append(dict(case=c, note=note, m0_reported_g=mi, m0_EOS_g=m0_eos,
                         m0_diff_pct=100 * (m0_eos / mi - 1), T_max_measured_C=Tmax,
                         T_EOS_end_C=T_eos - 273.15, dT_EOS_minus_measured_K=T_eos - 273.15 - Tmax,
                         T_adiabatic_C=adi.end_fill.T - 273.15, P_adiabatic_MPa=adi.end_fill.P / 1e6,
                         T_wall500_C=wall.end_fill.T - 273.15, P_wall500_MPa=wall.end_fill.P / 1e6,
                         h_eff_W_m2K=h_eff, P_end_at_h_eff_MPa=best.end_fill.P / 1e6,
                         t_fill_s=tf))
    df = pd.DataFrame(rows)
    df.to_csv(HERE / "comparison.csv", index=False)
    pd.set_option("display.width", 220)
    print(df.drop(columns=["note"]).round(2).to_string(index=False))
    print(f"\ninner area {Tank(V=V_TANK, L_over_D=L_OVER_D).A_in:.3f} m2 (flat-ended cylinder, D_in = {D_IN:.4f} m)")
    plot(df, histories)


def plot(df, histories):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11.5, 5.0))
    x = np.arange(len(df))
    w = 0.2
    a1.bar(x - 1.5 * w, df.T_adiabatic_C, w * 0.92, color=SERIES[1], label="model, adiabatic")
    a1.bar(x - 0.5 * w, df.T_EOS_end_C, w * 0.92, color=SERIES[2], label="EOS at measured mass + 13.79 MPa")
    a1.bar(x + 0.5 * w, df.T_max_measured_C, w * 0.92, color=TEXT2, label="measured max gas T")
    a1.bar(x + 1.5 * w, df.T_wall500_C, w * 0.92, color=SERIES[0], label="model, wall at 23 °C, h = 500")
    a1.set_xticks(x, [f"case {c}" for c in df.case])
    a1.set(ylabel="gas temperature at end of fill (°C)", title="End-of-fill gas temperature")
    a1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.1), ncol=2, fontsize=9)
    for j, c in enumerate([1, 4]):
        adi, wall, best = histories[c]
        for res, ls, lab in [(adi, ":", "adiabatic"), (best, "-", f"h_eff = {df.h_eff_W_m2K[c - 1]:.0f}"),
                             (wall, "--", "h = 500")]:
            s = res.series
            a2.plot(s.t_s, s.T_C, ls, color=SERIES[j], label=f"case {c}, {lab}")
        a2.plot([s.t_s.iloc[-1]], [df.T_max_measured_C[c - 1]], "o", color=SERIES[j], mfc="none",
                label=f"case {c}, measured max")
    a2.set(xlabel="time (s)", ylabel="gas temperature (°C)",
           title="Model histories (wall at 23 °C, constant h)")
    a2.legend(fontsize=8, ncol=2, loc="upper center", bbox_to_anchor=(0.5, -0.14))
    fig.suptitle("Test 6 — Johnson et al. 2015 (Sandia), H2 into a 36.9 L Type IV tank to 13.79 MPa",
                 fontsize=10, color=TEXT2)
    fig.tight_layout()
    fig.savefig(HERE / "comparison.png", dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    main()
