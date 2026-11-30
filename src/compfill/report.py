"""Key outputs, tables and static figures for a fill run (THEORY.md section 9).

    key_outputs(res)       every MISSION section 4 number, as a dict of (value, unit)
    markdown(res, ...)     the same as Markdown tables
    plot_history(res, p)   P, T (gas and wall), mass and power vs time (small multiples)
    plot_stages(res, p)    per-stage work, cooler duty and discharge T at the end of the fill
    plot_ts(res, p)        T-s diagram of the train states at the end of the fill
    plot_sankey(res, p)    where the electric energy went (fill + settle)
"""
from __future__ import annotations

import matplotlib.pyplot as plt
import numpy as np
from matplotlib.sankey import Sankey

from . import units
from .balance import sankey_flows
from .fill import CompressorSupply
from .plotstyle import LIMIT, SERIES, TEXT, TEXT2

KWH = 3.6e6


def key_outputs(res, ref=units.DEFAULT_REFERENCE) -> dict:
    case, tf, tot = res.case, res.totals_fill, res.totals
    fluid = case.fluid
    r = units.reference(ref)
    rho_ref = units.reference_density(fluid, r)
    m_end = res.m_end
    out = {
        "fill time": (res.t_fill / 60, "min"),
        "final mass": (m_end, "kg"),
        f"final mass as standard volume ({r.name})": (m_end / rho_ref, "m³"),
        "mass added": (tf["m_in"], "kg"),
        "end-of-fill pressure": (res.end_fill.P / 1e5, "bar a"),
        "end-of-fill gas temperature": (res.end_fill.T - 273.15, "°C"),
        "end-of-fill Z": (res.end_fill.Z, "–"),
        "end-of-fill wall temperature": (tf["Tw"] - 273.15, "°C"),
        "settled pressure (fully cooled to ambient)": (res.P_settled_inf / 1e5, "bar a"),
    }
    if res.end_settle is not None:
        out["pressure at end of settle phase"] = (res.end_settle.P / 1e5, "bar a")
        out["gas temperature at end of settle phase"] = (res.end_settle.T - 273.15, "°C")
        settle_s = res.series[res.series.phase == "settle"].t_s
        out["settle time"] = ((settle_s.iloc[-1] - settle_s.iloc[0]) / 3600, "h")
    if isinstance(case.supply, CompressorSupply):
        spec = case.supply.spec_run
        out.update({
            "number of stages": (case.supply.N_used, f"({case.supply.N_source})"),
            "hottest stage discharge during fill": (res.T_d_max - 273.15, "°C"),
            "discharge limit": (spec.T_lim - 273.15, "°C"),
            "compressor shaft energy": (tf["E_shaft"] / KWH, "kWh"),
            "compressor electric energy": (tf["E_elec"] / KWH, "kWh"),
            "specific electric energy": (tf["E_elec"] / KWH / tf["m_in"], "kWh/kg"),
            f"specific electric energy per standard m³ ({r.name})": (tf["E_elec"] / KWH / (tf["m_in"] / rho_ref), "kWh/m³"),
            "heat rejected in intercoolers": (tf["Q_ic"] / KWH, "kWh"),
            "heat rejected in aftercooler": (tf["Q_ac"] / KWH, "kWh"),
            "motor and mechanical losses": (tf["Q_loss"] / KWH, "kWh"),
            "train isentropic efficiency (fill average)": (tf["W_s"] / tf["E_shaft"], "–"),
            "overall isothermal efficiency, shaft (fill average)": (tf["W_iso"] / tf["E_shaft"], "–"),
            "overall isothermal efficiency, electric (fill average)": (tf["W_iso"] / tf["E_elec"], "–"),
            "mechanical × motor efficiency": (spec.eta_mech * spec.eta_motor, "–"),
        })
    out.update({
        "heat from gas into wall during fill": (-tf["Q_gw"] / KWH, "kWh"),
        "heat from wall to ambient during fill": (-tf["Q_aw"] / KWH, "kWh"),
        "heat from wall to ambient, fill + settle": (-tot["Q_aw"] / KWH, "kWh"),
        "energy balance residual": (res.balance["residual"], f"(of {res.balance['scale_name']})"),
        "mass balance residual": (res.balance["mass_residual"], "–"),
    })
    return out


def markdown(res, title="Fill result", ref=units.DEFAULT_REFERENCE) -> str:
    lines = [f"## {title}", "", "| Output | Value | Unit |", "|---|---|---|"]
    for k, (v, u) in key_outputs(res, ref).items():
        lines.append(f"| {k} | {_fmt(v)} | {u} |")
    if res.train_end is not None:
        t = res.train_end.stage_table()
        lines += ["", "Per stage at the end of the fill (delivered pressure = tank pressure):", "",
                  "| stage | ratio | P suction bar | T suction °C | P discharge bar | T discharge °C | "
                  "isentropic work kJ/kg | actual work kJ/kg | power kW | η_s | cooler duty kW |",
                  "|---|---|---|---|---|---|---|---|---|---|---|"]
        for _, s in t.iterrows():
            lines.append(f"| {int(s.stage)} | {s.ratio:.3f} | {s.P_suction_bar:.3f} | {s.T_suction_C:.1f} | "
                         f"{s.P_discharge_bar:.3f} | {s.T_discharge_C:.1f} | {s.w_s_kJ_kg:.2f} | "
                         f"{s.w_kJ_kg:.2f} | {s.W_kW:.4f} | {s.eta_s:.3f} | {s.Q_cooler_kW:.4f} |")
    if res.warnings:
        lines += ["", "Warnings:", ""] + [f"- {w}" for w in res.warnings]
    return "\n".join(lines)


def _fmt(v):
    if isinstance(v, (int, np.integer)):
        return str(v)
    a = abs(v)
    if a == 0:
        return "0"
    if a < 1e-3 or a >= 1e5:
        return f"{v:.3e}"
    return f"{v:.4g}" if a < 10 else f"{v:.2f}" if a < 1000 else f"{v:.0f}"


# ------------------------------------------------------------------- figures
def plot_history(res, path):
    s = res.series
    t = s.t_s / 60
    fill = s.phase == "fill"
    tf = res.t_fill / 60
    has_power = "W_elec_kW" in s
    fig, axes = plt.subplots(2, 2, figsize=(11, 7))
    ax = axes[0, 0]
    ax.plot(t, s.P_bar, color=SERIES[0])
    ax.axhline(res.P_settled_inf / 1e5, color=LIMIT, ls="--", lw=1)
    ax.annotate(f"settled {res.P_settled_inf / 1e5:.1f} bar", (t.iloc[-1], res.P_settled_inf / 1e5),
                xytext=(0, -14), textcoords="offset points", ha="right", color=TEXT2, fontsize=9)
    ax.set(ylabel="tank pressure (bar a)", title="Pressure")
    ax = axes[0, 1]
    ax.plot(t, s.T_C, color=SERIES[1], label="gas")
    ax.plot(t, s.Tw_C, color=SERIES[0], label="wall")
    ax.axhline(res.case.T_amb - 273.15, color=LIMIT, ls="--", lw=1)
    ax.set(ylabel="temperature (°C)", title="Gas and wall temperature")
    ax.legend()
    ax = axes[1, 0]
    ax.plot(t, s.m_kg, color=SERIES[2])
    ax.set(ylabel="gas mass in tank (kg)", title="Mass")
    ax = axes[1, 1]
    if has_power:
        ax.plot(t[fill], s.W_elec_kW[fill], color=SERIES[0], label="electric")
        ax.plot(t[fill], s.W_shaft_kW[fill], color=SERIES[2], label="shaft")
        ax.set(ylabel="power (kW)", title="Compressor power")
        ax.legend()
    else:
        ax.plot(t[fill], s.m_dot_g_s[fill], color=SERIES[0])
        ax.set(ylabel="mass flow (g/s)", title="Inflow")
    for ax in axes.flat:
        ax.axvline(tf, color=TEXT2, lw=1, alpha=0.4)
        ax.set_xlabel("time (min)")
    if s.t_s.iloc[-1] > 3 * res.t_fill:  # long settle: linear through the fill, logarithmic after
        for ax in axes.flat:
            ax.set_xscale("symlog", linthresh=max(tf, 1e-3), linscale=1.5)
            ax.set_xlim(left=0)
        if has_power:
            axes[1, 1].set_xscale("linear")
            axes[1, 1].set_xlim(0, tf * 1.02)
    axes[0, 0].annotate("end of fill", (tf, axes[0, 0].get_ylim()[0]), xytext=(3, 6), textcoords="offset points",
                        color=TEXT2, fontsize=9)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_stages(res, path):
    tr = res.train_end
    t = tr.stage_table()
    lim = res.case.supply.spec_run.T_lim - 273.15
    fig, (a1, a2, a3) = plt.subplots(1, 3, figsize=(13, 4.4))
    a1.bar(t.stage - 0.2, t.w_s_kJ_kg, 0.36, color=SERIES[2], label="isentropic")
    a1.bar(t.stage + 0.2, t.w_kJ_kg, 0.36, color=SERIES[0], label="actual")
    a1.set(ylabel="work (kJ/kg)", title="Stage work")
    a1.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2)
    a2.bar(t.stage, t.Q_cooler_kW * 1e3, 0.6, color=SERIES[1])
    a2.set(ylabel="cooler duty (W)", title="Cooler duty (last = aftercooler)")
    a3.bar(t.stage, t.T_discharge_C, 0.6, color=SERIES[0])
    a3.axhline(lim, color=LIMIT, ls="--", lw=1)
    a3.annotate(f"limit {lim:.0f} °C", (t.stage.iloc[-1], lim), xytext=(0, 4), textcoords="offset points",
                ha="right", color=TEXT2, fontsize=9)
    a3.set(ylabel="discharge temperature (°C)", title="Discharge temperature")
    for ax in (a1, a2, a3):
        ax.set_xticks(list(t.stage))
        ax.set_xlabel("stage")
    fig.suptitle(f"Per stage at the end of the fill (tank {res.end_fill.P / 1e5:.1f} bar)", color=TEXT2, fontsize=10)
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_ts(res, path):
    """T-s diagram: compression (solid), isentropic reference (dashed), cooling (solid)."""
    tr, fluid = res.train_end, res.case.fluid
    fig, ax = plt.subplots(figsize=(7.5, 5.2))
    s_all = []
    # faint isobars at each discharge and the suction pressure, for orientation
    Ts = np.linspace(min(st.cooler_out.T for st in tr.stages) - 10, tr.T_d_max + 15, 60)
    pressures = [tr.P_in] + [st.discharge.P for st in tr.stages]
    for P in pressures:
        ss = [fluid.state_PT(P, T).s / 1e3 for T in Ts]
        ax.plot(ss, Ts - 273.15, color="#d9d8d3", lw=1, zorder=0)
        ax.annotate(f"{P / 1e5:.3g} bar", (ss[-1], Ts[-1] - 273.15), fontsize=8, color=TEXT2, ha="center",
                    xytext=(0, 3), textcoords="offset points")
    for st in tr.stages:
        a, d, i, c = st.suction, st.discharge, st.isentropic_out, st.cooler_out
        ax.plot([a.s / 1e3, d.s / 1e3], [a.T - 273.15, d.T - 273.15], color=SERIES[0],
                label="compression" if st.i == 1 else None)
        ax.plot([a.s / 1e3, i.s / 1e3], [a.T - 273.15, i.T - 273.15], "--", color=SERIES[2], lw=1.5,
                label="isentropic reference" if st.i == 1 else None)
        # cooling at (almost) constant pressure: follow the isobar through T
        Tc = np.linspace(d.T, c.T, 20)
        sc = [fluid.state_PT(d.P + (c.P - d.P) * k / 19, T).s / 1e3 for k, T in enumerate(Tc)]
        ax.plot(sc, Tc - 273.15, color=SERIES[1], label="cooler" if st.i == 1 else None)
        ax.annotate(str(st.i), (d.s / 1e3, d.T - 273.15), xytext=(4, 2), textcoords="offset points",
                    fontsize=9, color=TEXT)
        s_all += [a.s, d.s, c.s]
    ax.set(xlabel="specific entropy (kJ/(kg K))", ylabel="temperature (°C)",
           title=f"Train at the end of the fill, T–s ({fluid.label}, {fluid.backend})")
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(path, dpi=140)
    plt.close(fig)


def plot_sankey(res, path):
    """Where the electric energy went over fill + settle (single-node Sankey, kWh)."""
    flows = sankey_flows(res)
    total_in = sum(v for _, v, d in flows if d == "in")
    big = [(lab, v, d) for lab, v, d in flows if v >= 0.005 * total_in]
    small = [(lab, v, d) for lab, v, d in flows if v < 0.005 * total_in]
    vals = [v / KWH if d == "in" else -v / KWH for _, v, d in big]
    labels = [f"{lab}\n{v / KWH:.3f} kWh" for lab, v, _ in big]
    # inputs from the left/top, outputs fanned to the right/bottom
    # electric enters from the left, other inputs from the top; coolers leave to the right,
    # losses and heat to ambient leave downward
    orient = []
    for lab, _, d in big:
        if d == "in":
            orient.append(0 if lab == "electric input" else 1)
        else:
            orient.append(0 if "cooler" in lab else -1)
    # stagger arrows that leave on the same side so their labels do not collide
    paths, down = [], 0
    for o in orient:
        if o == -1:
            paths.append([0.35, 0.95, 0.65][down % 3])
            down += 1
        else:
            paths.append(0.6)
    fig = plt.figure(figsize=(9.5, 7))
    ax = fig.add_axes([0.03, 0.10, 0.94, 0.74], xticks=[], yticks=[])
    ax.grid(False)
    for sp in ax.spines.values():
        sp.set_visible(False)
    sk = Sankey(ax=ax, scale=1.0 / (total_in / KWH), offset=0.25, head_angle=120, format="", unit="",
                gap=0.35, margin=0.6)
    sk.add(flows=vals, labels=labels, orientations=orient, facecolor=SERIES[0], edgecolor=SERIES[0],
           alpha=0.55, pathlengths=paths)
    diagrams = sk.finish()
    for txt in diagrams[0].texts:
        txt.set_fontsize(9)
        txt.set_color(TEXT)
    note = "Not drawn (< 0.5 %): " + ", ".join(f"{lab} {v / KWH:.4f} kWh" for lab, v, _ in small) if small else ""
    fig.suptitle("Where the energy went, fill + settle", color=TEXT, fontweight="bold", y=0.98)
    fig.text(0.5, 0.02, "Inflows left/top, outflows right/bottom. 'Released by the gas': the stored gas holds less "
             "energy than it brought in\n(flow work at the inlet, and molecular attraction at high pressure). "
             + note, ha="center", fontsize=8, color=TEXT2)
    fig.savefig(path, dpi=140)
    plt.close(fig)
