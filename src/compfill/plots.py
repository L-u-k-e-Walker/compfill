"""Interactive plotly figures for the Streamlit app (THEORY.md section 9).

Same content as the static report figures, with hover. Colours from the dataviz
reference palette (plotstyle.SERIES); one y-axis per panel (no dual axes).
"""
from __future__ import annotations

import plotly.graph_objects as go
from plotly.subplots import make_subplots

from .plotstyle import GRID, SERIES, SURFACE, TEXT, TEXT2

KWH = 3.6e6


def _style(fig, height):
    fig.update_layout(height=height, paper_bgcolor=SURFACE, plot_bgcolor=SURFACE,
                      font=dict(color=TEXT, size=12), margin=dict(l=60, r=20, t=50, b=50),
                      legend=dict(orientation="h", y=-0.15), hovermode="x unified")
    fig.update_xaxes(gridcolor=GRID, zeroline=False)
    fig.update_yaxes(gridcolor=GRID, zeroline=False)
    return fig


def fig_history(res, u):
    s = res.series
    t = s.t_s / 60
    fill = s.phase == "fill"
    has_power = "W_elec_kW" in s
    fig = make_subplots(rows=2, cols=2, subplot_titles=(
        f"Tank pressure ({u.p_label})", f"Temperature ({u.T_label})", "Gas mass in tank (kg)",
        "Compressor power (kW)" if has_power else "Inflow (g/s)"), vertical_spacing=0.14)
    P = [u.p(x * 1e5) for x in s.P_bar]
    fig.add_trace(go.Scatter(x=t, y=P, name="pressure", line=dict(color=SERIES[0], width=2)), 1, 1)
    fig.add_hline(y=u.p(res.P_settled_inf), line=dict(color=TEXT2, dash="dash", width=1), row=1, col=1,
                  annotation_text="settled", annotation_font_color=TEXT2)
    fig.add_trace(go.Scatter(x=t, y=[u.T(x + 273.15) for x in s.T_C], name="gas",
                             line=dict(color=SERIES[1], width=2)), 1, 2)
    fig.add_trace(go.Scatter(x=t, y=[u.T(x + 273.15) for x in s.Tw_C], name="wall",
                             line=dict(color=SERIES[0], width=2, dash="dot")), 1, 2)
    fig.add_trace(go.Scatter(x=t, y=s.m_kg, name="mass", line=dict(color=SERIES[2], width=2)), 2, 1)
    if has_power:
        fig.add_trace(go.Scatter(x=t[fill], y=s.W_elec_kW[fill], name="electric power",
                                 line=dict(color=SERIES[0], width=2)), 2, 2)
        fig.add_trace(go.Scatter(x=t[fill], y=s.W_shaft_kW[fill], name="shaft power",
                                 line=dict(color=SERIES[2], width=2)), 2, 2)
    else:
        fig.add_trace(go.Scatter(x=t[fill], y=s.m_dot_g_s[fill], name="mass flow",
                                 line=dict(color=SERIES[0], width=2)), 2, 2)
    for r in (1, 2):
        for c in (1, 2):
            fig.add_vline(x=res.t_fill / 60, line=dict(color=TEXT2, width=1), opacity=0.4, row=r, col=c)
            fig.update_xaxes(title_text="time (min)", row=r, col=c)
    if s.t_s.iloc[-1] > 3 * res.t_fill:
        for r, c in [(1, 1), (1, 2), (2, 1)]:
            fig.update_xaxes(type="log", row=r, col=c)
    return _style(fig, 650)


def fig_stage_discharge(res, u, T_lim):
    """Discharge temperature of every stage over the fill (mode A)."""
    s = res.series[res.series.phase == "fill"]
    cols = sorted(c for c in s.columns if c.startswith("T_d") and c.endswith("_C") and c != "T_d_max_C")
    fig = go.Figure()
    for j, c in enumerate(cols):
        fig.add_trace(go.Scatter(x=s.t_s / 60, y=[u.T(x + 273.15) for x in s[c]], name=f"stage {c[3:-2]}",
                                 line=dict(color=SERIES[j % len(SERIES)], width=2)))
    fig.add_hline(y=u.T(T_lim), line=dict(color=TEXT2, dash="dash", width=1), annotation_text="limit")
    fig.update_layout(title="Stage discharge temperatures during the fill",
                      xaxis_title="time (min)", yaxis_title=f"discharge temperature ({u.T_label})")
    return _style(fig, 420)


def fig_stages(train, T_lim, u):
    t = train.stage_table()
    fig = make_subplots(rows=1, cols=3, subplot_titles=("Stage work (kJ/kg)", "Cooler duty (kW)",
                                                        f"Discharge temperature ({u.T_label})"))
    fig.add_trace(go.Bar(x=t.stage, y=t.w_s_kJ_kg, name="isentropic", marker_color=SERIES[2]), 1, 1)
    fig.add_trace(go.Bar(x=t.stage, y=t.w_kJ_kg, name="actual", marker_color=SERIES[0]), 1, 1)
    fig.add_trace(go.Bar(x=t.stage, y=t.Q_cooler_kW, name="cooler duty (last = aftercooler)",
                         marker_color=SERIES[1]), 1, 2)
    fig.add_trace(go.Bar(x=t.stage, y=[u.T(x + 273.15) for x in t.T_discharge_C], name="discharge T",
                         marker_color=SERIES[0], showlegend=False), 1, 3)
    fig.add_hline(y=u.T(T_lim), line=dict(color=TEXT2, dash="dash", width=1), row=1, col=3,
                  annotation_text="limit")
    fig.update_xaxes(title_text="stage", dtick=1)
    fig = _style(fig, 400)
    fig.update_layout(hovermode="closest", barmode="group", bargap=0.25)
    return fig


def fig_ts(train, fluid):
    fig = go.Figure()
    for st in train.stages:
        a, d, i, c = st.suction, st.discharge, st.isentropic_out, st.cooler_out
        fig.add_trace(go.Scatter(x=[a.s / 1e3, d.s / 1e3], y=[a.T - 273.15, d.T - 273.15], mode="lines+markers",
                                 line=dict(color=SERIES[0], width=2), name="compression", legendgroup="c",
                                 showlegend=st.i == 1, hovertext=[f"stage {st.i} suction", f"stage {st.i} discharge"]))
        fig.add_trace(go.Scatter(x=[a.s / 1e3, i.s / 1e3], y=[a.T - 273.15, i.T - 273.15], mode="lines",
                                 line=dict(color=SERIES[2], width=1.5, dash="dash"), name="isentropic reference",
                                 legendgroup="i", showlegend=st.i == 1))
        n = 15
        Ts = [d.T + (c.T - d.T) * k / (n - 1) for k in range(n)]
        ss = [fluid.state_PT(d.P + (c.P - d.P) * k / (n - 1), T).s / 1e3 for k, T in enumerate(Ts)]
        fig.add_trace(go.Scatter(x=ss, y=[T - 273.15 for T in Ts], mode="lines", line=dict(color=SERIES[1], width=2),
                                 name="cooler", legendgroup="k", showlegend=st.i == 1))
    fig.update_layout(title=f"Compressor train, T–s ({fluid.label}, {fluid.backend})",
                      xaxis_title="specific entropy (kJ/(kg K))", yaxis_title="temperature (°C)")
    fig = _style(fig, 480)
    fig.update_layout(hovermode="closest")
    return fig


def fig_sankey(res):
    """Electric -> shaft work + losses; shaft work (+ energy released by the gas) -> coolers,
    ambient, wall. Uses the identity E_shaft = Q_ic + Q_ac - Q_aw + dU_wall + S (THEORY 8)."""
    tot = res.totals
    C_w = res.case.tank.heat_capacity
    dU_wall = C_w * (tot["Tw"] - res.Tw0)
    S = (tot["U"] - res.U0) - tot["H_suction"]
    nodes = ["electric input", "shaft work", "motor & mechanical losses", "gas stream and tank"]
    links = [(0, 1, tot["E_shaft"]), (0, 2, tot["Q_loss"]), (1, 3, tot["E_shaft"])]
    terms = [("intercoolers", tot["Q_ic"]), ("aftercooler", tot["Q_ac"]),
             ("to ambient via tank wall", -tot["Q_aw"]), ("left in tank wall", dU_wall),
             ("stored in gas (vs suction state)", S)]
    alt = {"to ambient via tank wall": "from ambient via tank wall", "left in tank wall": "released by tank wall",
           "stored in gas (vs suction state)": "released by the gas (flow work + real-gas)"}
    for label, v in terms:
        if abs(v) < 1e-9 * tot["E_elec"]:
            continue
        if v > 0:
            nodes.append(label)
            links.append((3, len(nodes) - 1, v))
        else:
            nodes.append(alt.get(label, label))
            links.append((len(nodes) - 1, 3, -v))
    colors = [SERIES[0], SERIES[0], SERIES[7], SERIES[2]] + [SERIES[1] if "cooler" in n else SERIES[3]
                                                             for n in nodes[4:]]
    fig = go.Figure(go.Sankey(
        valueformat=".3f", valuesuffix=" kWh",
        node=dict(label=[f"{n}" for n in nodes], pad=18, thickness=16, color=colors,
                  line=dict(color=SURFACE, width=2)),
        link=dict(source=[a for a, _, _ in links], target=[b for _, b, _ in links],
                  value=[v / KWH for _, _, v in links], color="rgba(42,120,214,0.25)")))
    fig.update_layout(title="Where the energy went, fill + settle (kWh)", height=460, paper_bgcolor=SURFACE,
                      font=dict(color=TEXT, size=12), margin=dict(l=20, r=20, t=50, b=20))
    return fig


def fig_sweep(df, T_lim, u):
    fig = make_subplots(rows=1, cols=2, subplot_titles=("Specific electric energy (kWh/kg)",
                                                        f"Hottest discharge ({u.T_label})"))
    fig.add_trace(go.Scatter(x=df.N, y=df.spec_elec_kWh_kg, mode="lines+markers", name="energy",
                             line=dict(color=SERIES[0], width=2), marker=dict(size=9)), 1, 1)
    fig.add_trace(go.Scatter(x=df.N, y=[u.T(x + 273.15) for x in df.T_d_max_C], mode="lines+markers",
                             name="hottest discharge", line=dict(color=SERIES[1], width=2), marker=dict(size=9)), 1, 2)
    fig.add_hline(y=u.T(T_lim), line=dict(color=TEXT2, dash="dash", width=1), row=1, col=2, annotation_text="limit")
    fig.update_xaxes(title_text="number of stages N", dtick=1)
    fig.update_yaxes(rangemode="tozero", row=1, col=1)
    return _style(fig, 400)
