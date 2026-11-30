"""GATE 1: stage-count sweep for air, 1 atm / 20 °C -> 3,500 psig (242.33 bar a).

Steady-state compressor train (THEORY section 4) at a nominal flow of
100 SLPM (CGA 70 °F / 1 atm reference, Gate 0 decision 2). Shaft work scales
linearly with flow, so the specific energies and temperatures here do not
depend on the flow chosen.

Outputs (this folder):
    sweep.csv            one row per (backend, N)
    stages_N{n}.csv      per-stage table for the auto-picked N and for N = 4
    eta_sensitivity.csv  auto-picked N for other stage efficiencies
    sweep.png            specific energy and hottest discharge vs N
    stages.png           per-stage discharge temperature and work, auto-picked N

Run:  conda run -n fill python studies/gate1_air_sweep/run_sweep.py
"""
from dataclasses import asdict
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

from compfill import plotstyle, units
from compfill.plotstyle import LIMIT, SERIES, TEXT2
from compfill.props import Fluid, IdealGas
from compfill.train import DEFAULT_SOURCES, TrainSpec, auto_stages, optimise_ratios, run_train, stage_sweep

HERE = Path(__file__).parent
plotstyle.apply()

P_IN = units.pressure_to_SI(1.0, "atm")
T_IN = units.temperature_to_SI(20.0, "C")
P_OUT = units.pressure_to_SI(3500.0, "psig")          # 242.33 bar absolute
SPEC = TrainSpec()                                     # defaults, provenance in DEFAULT_SOURCES
NS = range(1, 9)


def main():
    air = Fluid("air")                                 # pseudo-pure air, Lemmon et al. 2000
    m_dot = units.std_to_mass_flow(100.0, "SLPM", air)
    rho_ref = units.reference_density(air)
    ref = units.reference()
    print(f"air (HEOS pseudo-pure), {P_IN / 1e5:.5f} bar, {T_IN - 273.15:.2f} °C -> {P_OUT / 1e5:.4f} bar a")
    print(f"flow 100 SLPM at {ref.describe()} -> {m_dot * 1e3:.4f} g/s")
    print("spec:", asdict(SPEC))
    for k, v in DEFAULT_SOURCES.items():
        print(f"  {k}: {v}")

    models = {"HEOS": air, "PR": Fluid("air_mix", "PR"), "ideal": IdealGas("air", T_cp=T_IN)}
    frames = []
    for name, fl in models.items():
        df = stage_sweep(fl, SPEC, P_IN, T_IN, P_OUT, m_dot, NS)
        df.insert(0, "backend", name)
        frames.append(df)
    sweep = pd.concat(frames, ignore_index=True)
    sweep["spec_elec_kWh_per_std_m3"] = sweep["spec_elec_kWh_kg"] * rho_ref
    sweep.to_csv(HERE / "sweep.csv", index=False)

    N_auto, res_auto, tried = auto_stages(air, SPEC, P_IN, T_IN, P_OUT, m_dot)
    print(f"\nauto mode: N = {N_auto} (T_lim {SPEC.T_lim - 273.15:.0f} °C, r_max {SPEC.r_max})")
    for N in sorted({N_auto, 4}):
        res = run_train(air, TrainSpec(**{**asdict(SPEC), "N": N}), P_IN, T_IN, P_OUT, m_dot)
        res.stage_table().to_csv(HERE / f"stages_N{N}.csv", index=False)
    rs, res_opt = optimise_ratios(air, TrainSpec(**{**asdict(SPEC), "N": N_auto}), P_IN, T_IN, P_OUT, m_dot)
    saving = 1 - res_opt.W_shaft / res_auto.W_shaft
    print(f"optimal ratios at N = {N_auto}: {[round(r, 3) for r in rs]} "
          f"(equal: {res_auto.stages[0].r:.3f}); shaft work saving {100 * saving:.3f} %")

    # How the auto-picked N depends on the (assumed) stage efficiency
    sens = []
    for eta in (0.65, 0.70, 0.75, 0.80, 0.85, 0.90):
        s = TrainSpec(**{**asdict(SPEC), "eta": eta})
        N, res, _ = auto_stages(air, s, P_IN, T_IN, P_OUT, m_dot)
        sens.append(dict(eta_s=eta, N_auto=N, T_d_max_C=res.T_d_max - 273.15,
                         spec_elec_kWh_kg=res.W_elec / m_dot / 3.6e6, eta_iso_elec=res.eta_iso_elec))
    sens = pd.DataFrame(sens)
    sens.to_csv(HERE / "eta_sensitivity.csv", index=False)

    pd.set_option("display.width", 200)
    cols = ["backend", "N", "ratio", "T_d_max_C", "spec_elec_kWh_kg", "spec_elec_kWh_per_std_m3",
            "eta_iso_shaft", "eta_iso_elec", "meets_T_lim", "meets_r_max"]
    print("\n" + sweep[cols].round(4).to_string(index=False))
    print("\n" + sens.round(4).to_string(index=False))
    plot_sweep(sweep, N_auto, m_dot)
    plot_stages(res_auto)


def plot_sweep(sweep, N_auto, m_dot):
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.3))
    heos = sweep[sweep.backend == "HEOS"]
    w_iso = heos["W_iso_kW"].iloc[0] * 1e3 / m_dot / 3.6e6 / (SPEC.eta_mech * SPEC.eta_motor)
    for j, name in enumerate(["HEOS", "PR", "ideal"]):
        d = sweep[sweep.backend == name]
        label = {"HEOS": "real gas (HEOS)", "PR": "Peng–Robinson", "ideal": "ideal gas, constant cp"}[name]
        a1.plot(d.N, d.spec_elec_kWh_kg, "o-", color=SERIES[j], label=label)
        a2.plot(d.N, d.T_d_max_C, "o-", color=SERIES[j], label=label)
    a1.axhline(w_iso, color=LIMIT, ls="--", lw=1)
    a1.annotate("isothermal reversible ÷ (η_mech η_motor)", (8, w_iso), xytext=(0, 5),
                textcoords="offset points", ha="right", color=TEXT2, fontsize=9)
    a1.set(xlabel="number of stages N", ylabel="specific electric energy (kWh/kg)",
           title="Energy per kg delivered")
    a1.set_ylim(0, None)
    a2.axhline(SPEC.T_lim - 273.15, color=LIMIT, ls="--", lw=1)
    a2.annotate(f"limit {SPEC.T_lim - 273.15:.0f} °C", (8, SPEC.T_lim - 273.15), xytext=(0, 5),
                textcoords="offset points", ha="right", color=TEXT2, fontsize=9)
    a2.set_yscale("log")
    a2.set(xlabel="number of stages N", ylabel="hottest stage discharge (°C)",
           title="Hottest discharge temperature")
    for ax in (a1, a2):
        ax.axvline(N_auto, color=TEXT2, lw=1, alpha=0.4)
        ax.set_xticks(list(NS))
    a2.annotate(f"auto mode picks N = {N_auto}", (N_auto, a2.get_ylim()[1]), xytext=(4, -14),
                textcoords="offset points", color=TEXT2, fontsize=9)
    a1.legend(loc="upper right")
    fig.suptitle("Gate 1 — air, 1 atm / 20 °C → 3,500 psig (242.33 bar a); η_s 0.75, intercoolers to 30 °C, "
                 "1 % drop per cooler", fontsize=10, color=TEXT2)
    fig.tight_layout()
    fig.savefig(HERE / "sweep.png", dpi=140)
    plt.close(fig)


def plot_stages(res):
    t = res.stage_table()
    fig, (a1, a2) = plt.subplots(1, 2, figsize=(11, 4.4))
    a1.bar(t.stage, t.T_discharge_C, color=SERIES[0], width=0.6)
    a1.axhline(SPEC.T_lim - 273.15, color=LIMIT, ls="--", lw=1)
    a1.set(xlabel="stage", ylabel="discharge temperature (°C)", title="Discharge temperature per stage")
    a2.bar(t.stage - 0.17, t.W_kW * 1e3, width=0.32, color=SERIES[0], label="shaft power")
    a2.bar(t.stage + 0.17, t.Q_cooler_kW * 1e3, width=0.32, color=SERIES[1],
           label="cooler duty (last = aftercooler)")
    a2.set(xlabel="stage", ylabel="W (at 100 SLPM)", title="Power and cooler duty per stage")
    a2.legend(loc="upper center", bbox_to_anchor=(0.5, -0.16), ncol=2)
    a1.annotate(f"limit {SPEC.T_lim - 273.15:.0f} °C", (t.stage.iloc[-1], SPEC.T_lim - 273.15), xytext=(0, 4),
                textcoords="offset points", ha="right", color=TEXT2, fontsize=9)
    for ax in (a1, a2):
        ax.set_xticks(list(t.stage))
    fig.suptitle(f"Auto-picked train, N = {res.N}, equal ratio {t.ratio.iloc[0]:.3f}", fontsize=10, color=TEXT2)
    fig.tight_layout()
    fig.savefig(HERE / "stages.png", dpi=140)
    plt.close(fig)


if __name__ == "__main__":
    main()
