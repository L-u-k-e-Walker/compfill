"""compfill Streamlit app: knobs on the left, results on the right.

Start:  compfill app      (or: streamlit run app/streamlit_app.py)

The app builds the same case dictionary a YAML file would hold and runs it through
compfill.case / compfill.runner, so the app and the CLI share one code path. The
current case can be downloaded as YAML and re-run with `compfill run`.
"""
from __future__ import annotations

import json

import pandas as pd
import streamlit as st
import yaml

from compfill import case as case_mod
from compfill import plots, report, runner, units
from compfill.props import PropertyError
from compfill.tank import WALL_MATERIALS

st.set_page_config(page_title="compfill", layout="wide")

P_UNITS = ["bar", "barg", "psig", "psia", "MPa", "kPa"]
T_UNITS = ["C", "F", "K"]
FLOW_UNITS = ["SLPM", "SCFM", "Nm3/h", "g/s", "kg/h"]
GASES = ["air", "air_mix", "N2", "O2", "Ar", "CO2", "H2", "CH4", "He", "custom mixture"]
MODES = {"A": "A — compressor fill", "B": "B — cascade / reservoir fill", "T": "T — supply at a given temperature",
         "train": "train — steady-state compressor only"}

EXAMPLES = {case_mod.load(p).get("name", p.parent.name): p for p in case_mod.example_paths()}


# ------------------------------------------------------------------ helpers
def default(cfg, path):
    node = cfg
    for part in path.split("."):
        if isinstance(node, dict) and node.get(part) is not None:
            node = node[part]
        else:
            return case_mod.DEFAULTS.get(path, (None, ""))[0]
    return node


def to_display(raw, kind, unit):
    si = case_mod.parse(raw, kind)
    if kind == "pressure":
        return units.pressure_from_SI(si, unit)
    if kind == "temperature":
        return units.temperature_from_SI(si, unit)
    return si


def qty(label, cfg, path, kind, unit, prefix, fallback=None, **kw):
    """Number input in the display unit; returns 'value unit' for the case dict."""
    raw = default(cfg, path) or fallback
    val = to_display(raw, kind, unit)
    v = st.number_input(f"{label} ({unit})", value=float(val), key=f"{prefix}|{path}|{unit}", **kw)
    return f"{v!r} {unit}"


def num(label, cfg, path, prefix, fallback=None, **kw):
    raw = default(cfg, path)
    return st.number_input(label, value=float(raw if raw is not None else fallback), key=f"{prefix}|{path}", **kw)


@st.cache_resource(max_entries=12, show_spinner=False)
def run_cached(cfg_json: str):
    cfg = json.loads(cfg_json)
    c = case_mod.build(cfg)
    return runner.run(c)


# ------------------------------------------------------------------ sidebar
st.sidebar.title("compfill")
ex_name = st.sidebar.selectbox("Start from example", list(EXAMPLES), index=0)
base = case_mod.load(EXAMPLES[ex_name])
pre = ex_name  # widget-key prefix: a new example gives fresh widgets with its defaults

pu = st.sidebar.selectbox("Pressure unit", P_UNITS, index=P_UNITS.index(default(base, "units.pressure"))
                          if default(base, "units.pressure") in P_UNITS else 0)
tu = st.sidebar.selectbox("Temperature unit", T_UNITS, index=T_UNITS.index(default(base, "units.temperature")))
cfg = {"name": base.get("name", "app case"), "units": {"pressure": pu, "temperature": tu}}

with st.sidebar.expander("Gas and properties", expanded=True):
    g0 = base.get("gas", "air")
    g_idx = GASES.index(g0) if isinstance(g0, str) and g0 in GASES else GASES.index("custom mixture")
    gas = st.selectbox("Gas", GASES, index=g_idx, key=f"{pre}|gas")
    if gas == "custom mixture":
        comp = g0 if isinstance(g0, dict) else {"N2": 0.79, "O2": 0.21}
        df = st.data_editor(pd.DataFrame({"component": list(comp), "mole fraction": list(comp.values())}),
                            num_rows="dynamic", key=f"{pre}|mix")
        mix = {r["component"]: float(r["mole fraction"]) for _, r in df.iterrows() if r["component"]}
        st.caption(f"sum of fractions: {sum(mix.values()):.6f} (must be 1)")
        cfg["gas"] = mix
    else:
        cfg["gas"] = gas
    cfg["backend"] = st.radio("Property model", ["HEOS", "PR", "ideal"],
                              index=["HEOS", "PR", "ideal"].index(default(base, "backend")), horizontal=True,
                              key=f"{pre}|backend")
    refs = list(units.REFERENCES)
    cfg["reference"] = st.selectbox("Standard reference conditions", refs,
                                    index=refs.index(default(base, "reference")), key=f"{pre}|ref",
                                    help="\n".join(r.describe() for r in units.REFERENCES.values()))

mode = st.sidebar.radio("Mode", list(MODES), format_func=MODES.get, index=list(MODES).index(base["mode"]),
                        key=f"{pre}|mode")
cfg["mode"] = mode

if mode in ("A", "train"):
    with st.sidebar.expander("Compressor", expanded=True):
        c = {}
        c["suction_pressure"] = qty("Suction pressure", base, "compressor.suction_pressure", "pressure", pu, pre)
        c["suction_temperature"] = qty("Suction temperature", base, "compressor.suction_temperature", "temperature",
                                       tu, pre)
        f0 = str(default(base, "compressor.flow") or "100 SLPM").split()
        col1, col2 = st.columns([2, 1])
        fu = col2.selectbox("unit", FLOW_UNITS, index=FLOW_UNITS.index(f0[1]) if f0[1] in FLOW_UNITS else 0,
                            key=f"{pre}|flowunit")
        fv = col1.number_input("Flow", value=float(f0[0]) if f0[1] == fu else 100.0, key=f"{pre}|flow|{fu}")
        c["flow"] = f"{fv!r} {fu}"
        auto = st.checkbox("Auto stage count", value=default(base, "compressor.stages") == "auto",
                           key=f"{pre}|auto")
        c["stages"] = "auto" if auto else int(st.number_input("Stages", 1, 12, 4, key=f"{pre}|N"))
        c["efficiency_type"] = st.radio("Efficiency type", ["isentropic", "polytropic"], horizontal=True,
                                        index=["isentropic", "polytropic"].index(default(base, "compressor.efficiency_type")),
                                        key=f"{pre}|etype")
        c["efficiency"] = num("Stage efficiency", base, "compressor.efficiency", pre, min_value=0.3, max_value=1.0,
                              step=0.01)
        c["eta_mech"] = num("Mechanical efficiency", base, "compressor.eta_mech", pre, min_value=0.5, max_value=1.0,
                            step=0.01)
        c["eta_motor"] = num("Motor efficiency", base, "compressor.eta_motor", pre, min_value=0.5, max_value=1.0,
                             step=0.01)
        c["intercooler_outlet"] = qty("Intercooler outlet", base, "compressor.intercooler_outlet", "temperature", tu, pre)
        c["aftercooler_outlet"] = qty("Aftercooler outlet", base, "compressor.aftercooler_outlet", "temperature", tu, pre)
        c["cooler_pressure_drop"] = num("Cooler pressure drop (fraction)", base, "compressor.cooler_pressure_drop",
                                        pre, min_value=0.0, max_value=0.2, step=0.005, format="%.3f")
        c["discharge_limit"] = qty("Discharge temperature limit", base, "compressor.discharge_limit", "temperature",
                                   tu, pre)
        c["max_ratio"] = num("Max ratio per stage (auto mode)", base, "compressor.max_ratio", pre, min_value=1.1,
                             step=0.1)
        cfg["compressor"] = c

if mode == "B":
    with st.sidebar.expander("Reservoir", expanded=True):
        r = {"pressure": qty("Reservoir pressure", base, "reservoir.pressure", "pressure", pu, pre, "300 bar"),
             "temperature": qty("Reservoir temperature", base, "reservoir.temperature", "temperature", tu, pre, "20 C")}
        use_orifice = st.radio("Flow", ["orifice", "fixed mass flow"], horizontal=True, key=f"{pre}|bflow") == "orifice"
        if use_orifice:
            d0 = case_mod.parse(default(base, "reservoir.orifice_diameter") or "1 mm", "length") * 1e3
            r["orifice_diameter"] = f"{st.number_input('Orifice diameter (mm)', value=d0, key=f'{pre}|od'):.6g} mm"
            r["Cd"] = num("Discharge coefficient Cd", base, "reservoir.Cd", pre, min_value=0.1, max_value=1.0)
        else:
            r["flow"] = f"{st.number_input('Mass flow (g/s)', value=10.0, key=f'{pre}|bm'):.6g} g/s"
        cfg["reservoir"] = r

if mode == "T":
    with st.sidebar.expander("Supply", expanded=True):
        cfg["supply"] = {"temperature": qty("Supply temperature", base, "supply.temperature", "temperature", tu, pre, "20 C"),
                         "flow": f"{st.number_input('Mass flow (g/s)', value=5.0, key=f'{pre}|tm'):.6g} g/s"}

if mode != "train":
    with st.sidebar.expander("Tank and wall", expanded=True):
        t = {"volume": f"{st.number_input('Volume (L)', value=case_mod.parse(default(base, 'tank.volume') or '50 L', 'volume') * 1e3, min_value=0.01, key=f'{pre}|V'):.6g} L",
             "L_over_D": num("Length / diameter", base, "tank.L_over_D", pre, min_value=0.5)}
        walls = base.get("tank", {}).get("wall") or [{"material": "steel_CrMo", "mass": "60 kg"}]
        layers = []
        for k, w in enumerate(walls):
            mats = list(WALL_MATERIALS)
            mat = st.selectbox(f"Wall layer {k + 1} material", mats,
                               index=mats.index(w.get("material")) if w.get("material") in mats else 0,
                               key=f"{pre}|mat{k}", help=WALL_MATERIALS[mats[0]][1])
            mass = st.number_input(f"Wall layer {k + 1} mass (kg)", value=case_mod.parse(w["mass"], "mass"),
                                   min_value=0.0, key=f"{pre}|wm{k}")
            layers.append({"material": mat, "mass": f"{mass:.6g} kg",
                           "mass_source": w.get("mass_source", "user") if mass == case_mod.parse(w["mass"], "mass") else "user"})
        t["wall"] = layers
        t["initial_pressure"] = qty("Initial tank pressure", base, "tank.initial_pressure", "pressure", pu, pre)
        t["initial_temperature"] = qty("Initial tank temperature", base, "tank.initial_temperature", "temperature",
                                       tu, pre, default(base, "ambient_temperature"))
        cfg["tank"] = t
    with st.sidebar.expander("Heat transfer and ambient"):
        h = {"model": st.radio("Inner coefficient", ["constant", "woodfield2007"], horizontal=True,
                               index=["constant", "woodfield2007"].index(default(base, "heat_transfer.model")),
                               key=f"{pre}|hmodel")}
        if h["model"] == "constant":
            h["h_in_fill"] = num("h_in during fill (W/m²K)", base, "heat_transfer.h_in_fill", pre, min_value=0.0)
            h["h_in_settle"] = num("h_in after fill (W/m²K)", base, "heat_transfer.h_in_settle", pre, min_value=0.0)
        else:
            d0 = case_mod.parse(default(base, "heat_transfer.inlet_diameter") or "4 mm", "length") * 1e3
            h["inlet_diameter"] = f"{st.number_input('Inlet diameter (mm)', value=d0, key=f'{pre}|di'):.6g} mm"
        h["h_out"] = num("h_out (W/m²K)", base, "heat_transfer.h_out", pre, min_value=0.0)
        cfg["heat_transfer"] = h
        cfg["ambient_temperature"] = qty("Ambient temperature", base, "ambient_temperature", "temperature", tu, pre)
        st.caption("Defaults: Woodfield et al. 2008 (H2, Type 3 tanks). For plastic-lined tanks the measured "
                   "behaviour needs a much lower h_in (test 6: about 90 W/m²K).")

with st.sidebar.expander("Fill target", expanded=True):
    fl = {"target_pressure": qty("Target pressure", base, "fill.target_pressure", "pressure", pu, pre)}
    if mode != "train":
        fl["target_is"] = st.radio("Target applies to", ["end_of_fill", "settled"],
                                   index=["end_of_fill", "settled"].index(default(base, "fill.target_is")),
                                   format_func=lambda s: {"end_of_fill": "end of fill",
                                                          "settled": "after cooling (overfill solver)"}[s],
                                   key=f"{pre}|tis")
        fl["adiabatic"] = st.checkbox("Adiabatic fill", value=bool(default(base, "fill.adiabatic")), key=f"{pre}|adi")
        fl["settle"] = st.checkbox("Run settle phase", value=bool(default(base, "fill.settle")), key=f"{pre}|set")
    cfg["fill"] = fl
    if mode in ("A", "train"):
        sw = st.slider("Stage-count sweep (N range)", 1, 12, tuple((base.get("sweep") or {}).get("stages", [1, 8])),
                       key=f"{pre}|sweep")
        cfg["sweep"] = {"stages": list(sw)}

# ------------------------------------------------------------------ main
st.title("compfill — compression and tank fill")
st.caption(runner.LIMITS)

col_run, col_dl = st.columns([1, 3])
run_clicked = col_run.button("Run", type="primary")
col_dl.download_button("Download this case as YAML", yaml.safe_dump(cfg, sort_keys=False),
                       file_name="case.yaml", mime="text/yaml")

if run_clicked:
    st.session_state["cfg_json"] = json.dumps(cfg, sort_keys=True)

if "cfg_json" not in st.session_state:
    st.info("Set the inputs on the left and press **Run**.")
    st.stop()

if st.session_state["cfg_json"] != json.dumps(cfg, sort_keys=True):
    st.warning("Inputs changed since the last run; press **Run** to update the results.")

try:
    with st.spinner("Running..."):
        rr = run_cached(st.session_state["cfg_json"])
except (case_mod.CaseError, PropertyError, ValueError, RuntimeError) as e:
    st.error(f"The run stopped: {e}")
    st.stop()

c = rr.case
u = report.Units(c.p_unit, c.T_unit)
tabs = st.tabs(["Summary", "Time history", "Stages", "T–s diagram", "Sankey", "Stage sweep", "Inputs", "Report"])

with tabs[0]:
    summ = runner.summary(rr)
    st.dataframe(pd.DataFrame([{"output": k, "value": "—" if v is None else report._fmt(v), "unit": unit}
                               for k, (v, unit) in summ.items()]), hide_index=True, width="stretch")
    for wmsg in runner.warnings(rr):
        st.warning(wmsg)

with tabs[1]:
    if rr.fill is not None:
        st.plotly_chart(plots.fig_history(rr.fill, u), width="stretch")
        if rr.train is not None:
            st.plotly_chart(plots.fig_stage_discharge(rr.fill, u, rr.T_lim), width="stretch")
        st.download_button("Download time history (CSV)", rr.fill.series.to_csv(index=False), "history.csv")
    else:
        st.info("Steady-state train: no time history.")

with tabs[2]:
    if rr.train is not None:
        st.caption("At the end of the fill (delivered pressure = tank pressure)." if rr.fill is not None else "")
        st.plotly_chart(plots.fig_stages(rr.train, rr.T_lim, u), width="stretch")
        st.dataframe(rr.train.stage_table().round(4), hide_index=True, width="stretch")
    else:
        st.info("No compressor in this mode.")

with tabs[3]:
    if rr.train is not None:
        st.plotly_chart(plots.fig_ts(rr.train, c.fluid), width="stretch")
    else:
        st.info("No compressor in this mode.")

with tabs[4]:
    if rr.fill is not None and rr.fill.totals["E_elec"] > 0:
        st.plotly_chart(plots.fig_sankey(rr.fill), width="stretch")
        st.caption("'Released by the gas': the stored gas holds less energy than it brought in (flow work at the "
                   "inlet, and molecular attraction at high pressure); it leaves as extra heat. Energy balance "
                   f"residual: {rr.fill.balance['residual']:.2e}.")
    elif rr.fill is not None:
        b = rr.fill.balance
        st.write(f"No electric input in mode {c.mode}. Heat from gas into the wall during the fill: "
                 f"{-rr.fill.totals_fill['Q_gw'] / 3.6e6:.4f} kWh; to ambient over fill + settle: "
                 f"{-rr.fill.totals['Q_aw'] / 3.6e6:.4f} kWh. Balance residual {b['residual']:.2e}.")
    else:
        st.info("Steady-state train: see the Summary for powers and cooler duties.")

with tabs[5]:
    if rr.sweep is not None:
        st.plotly_chart(plots.fig_sweep(rr.sweep, rr.T_lim, u), width="stretch")
        st.dataframe(rr.sweep.round(4), hide_index=True, width="stretch")
    else:
        st.info("The sweep needs a compressor (mode A or train).")

with tabs[6]:
    st.dataframe(pd.DataFrame(c.inputs), hide_index=True, width="stretch")

with tabs[7]:
    md = runner.markdown(rr)
    st.download_button("Download report (Markdown)", md, "report.md")
    st.markdown(md)
