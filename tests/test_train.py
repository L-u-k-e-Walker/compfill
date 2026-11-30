"""Compressor train tests, including MISSION verification tests 1, 2 and 4.

Plots go to reports/verification/ (fixture `vdir`).
"""
import math

import matplotlib.pyplot as plt
import numpy as np
import pytest

from compfill.plotstyle import SERIES, TEXT2
from compfill.props import Fluid, IdealGas
from compfill.train import (TrainSpec, auto_stages, isothermal_work, optimise_ratios, run_train,
                            scale_ratios, stage, stage_pressures, stage_polytropic)

T1 = 293.15
P1 = 101325.0


# ----------------------------------------------------------- verification 1
def test_v1a_ideal_single_isentropic_stage(vdir):
    """Ideal gas, one stage: T2s = T1 r^((k-1)/k), w_s = cp T1 (r^((k-1)/k) - 1),
    actual T2 = T1 + (T2s - T1)/eta_s, w = w_s/eta_s."""
    g = IdealGas("air")
    x = (g.k - 1) / g.k
    rs = np.linspace(1.2, 12.0, 25)
    rows = []
    for r in rs:
        for eta in (1.0, 0.75):
            spec = TrainSpec(N=1, eta=eta, f_drop=0.0, T_ac=T1)
            res = run_train(g, spec, P1, T1, P1 * r, 1.0)
            s = res.stages[0]
            T2s = T1 * r ** x
            assert s.isentropic_out.T == pytest.approx(T2s, rel=1e-9)
            assert s.discharge.T == pytest.approx(T1 + (T2s - T1) / eta, rel=1e-9)
            assert s.w_s == pytest.approx(g.cp * T1 * (r ** x - 1), rel=1e-9)
            assert s.w == pytest.approx(g.cp * T1 * (r ** x - 1) / eta, rel=1e-9)
            rows.append((r, eta, s.discharge.T))
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    for j, eta in enumerate((1.0, 0.75)):
        rr = np.array([a for a, e, _ in rows if e == eta])
        tt = np.array([t for _, e, t in rows if e == eta])
        ax.plot(rs, (T1 + (T1 * rs ** x - T1) / eta) - 273.15, color=SERIES[j], label=f"formula, η_s = {eta}")
        ax.plot(rr, tt - 273.15, "o", color=SERIES[j], mfc="none", label=f"compfill, η_s = {eta}")
    ax.set(xlabel="pressure ratio r", ylabel="discharge temperature (°C)",
           title="Test 1a: ideal-gas single stage (air, k = %.4f, 20 °C suction)" % g.k)
    ax.legend()
    fig.tight_layout()
    fig.savefig(vdir / "test1a_ideal_single_stage.png", dpi=130)
    plt.close(fig)


def test_v1b_ideal_polytropic_stage():
    """Ideal gas, polytropic efficiency: T2/T1 = r^((k-1)/(k eta_p)), and the
    equivalent isentropic efficiency (r^x - 1)/(r^(x/eta_p) - 1)."""
    g = IdealGas("air")
    x = (g.k - 1) / g.k
    for r in (1.5, 4.0, 10.0):
        for eta_p in (0.7, 0.85, 1.0):
            st = g.state_PT(P1, T1)
            out, iso = stage_polytropic(g, st, P1 * r, eta_p)
            assert out.T / T1 == pytest.approx(r ** (x / eta_p), rel=1e-8)
            eta_s = (iso.h - st.h) / (out.h - st.h)
            assert eta_s == pytest.approx((r ** x - 1) / (r ** (x / eta_p) - 1), rel=1e-8)


def test_v1c_ideal_isothermal_work():
    """Ideal gas isothermal reversible work: w_iso = R T ln(P2/P1)."""
    g = IdealGas("N2")
    for r in (2.0, 50.0, 240.0):
        w, reason = isothermal_work(g, P1, T1, P1 * r)
        assert reason is None
        assert w == pytest.approx(g.R * T1 * math.log(r), rel=1e-9)


# ----------------------------------------------------------- verification 2
@pytest.mark.parametrize("N", [2, 3, 4, 5, 6])
def test_v2_equal_ratios_minimise_work(N, vdir):
    """Ideal gas, N stages, perfect intercooling (back to T1), equal efficiencies, no
    pressure drop: a numerical optimiser over the stage ratios finds equal ratios."""
    g = IdealGas("air")
    spec = TrainSpec(N=N, eta=0.8, f_drop=0.0, T_ic=T1, T_ac=T1)
    P_out = P1 * 240.0
    ratios, res_opt = optimise_ratios(g, spec, P1, T1, P_out, 1.0)
    r_eq = 240.0 ** (1.0 / N)
    assert ratios == pytest.approx([r_eq] * N, rel=1e-4)
    res_eq = run_train(g, spec, P1, T1, P_out, 1.0)
    assert res_eq.W_shaft <= res_opt.W_shaft * (1 + 1e-9)
    if N == 2:  # picture: work vs first-stage ratio, minimum at sqrt(240)
        r1 = np.geomspace(2.0, 120.0, 200)
        W = [run_train(g, spec, P1, T1, P_out, 1.0, ratios=[a, 240.0 / a]).W_shaft / 1e3 for a in r1]
        fig, ax = plt.subplots(figsize=(6.4, 4.0))
        ax.plot(r1, W, color=SERIES[0], label="total work, 2 stages")
        ax.axvline(r_eq, color=TEXT2, ls="--", lw=1)
        ax.plot([ratios[0]], [res_opt.W_shaft / 1e3], "o", color=SERIES[1], label="optimiser result")
        ax.annotate(f"√240 = {r_eq:.2f}", (r_eq, min(W)), xytext=(6, 30), textcoords="offset points",
                    color=TEXT2)
        ax.set_xscale("log")
        ax.set(xlabel="stage-1 pressure ratio r₁ (r₂ = 240 / r₁)", ylabel="shaft work (kJ/kg)",
               title="Test 2: equal ratios minimise work\n(ideal air, 2 stages, perfect intercooling)")
        ax.legend()
        fig.tight_layout()
        fig.savefig(vdir / "test2_equal_ratio_optimum.png", dpi=130)
        plt.close(fig)


# ----------------------------------------------------------- verification 4
GASES_V4 = ["N2", "air", "H2", "CO2"]
PRESSURES_V4 = [1e3, 1e4, 1e5, 1e6, 1e7]


def _real_vs_ideal(spec, P):
    """One stage r = 1.1, eta 0.75, suction 20 °C. Ideal cp at the stage's mean T,
    so cp(T) curvature is second order and the remaining gap is the real-gas effect."""
    f = Fluid(spec)
    s = f.state_PT(P, T1)
    out, _ = stage(f, s, 1.1 * P, 0.75)
    g = IdealGas(spec, T_cp=0.5 * (T1 + out.T))
    sg = g.state_PT(P, T1)
    og, _ = stage(g, sg, 1.1 * P, 0.75)
    return s.Z - 1, out.T - og.T, (out.h - s.h) / (og.h - sg.h) - 1


@pytest.mark.parametrize("spec", GASES_V4)
def test_v4_real_gas_reduces_to_ideal_at_low_pressure(spec):
    """As P -> 0 the real gas becomes ideal: Z - 1 falls in proportion to P (second
    virial limit) and the stage results approach the ideal-gas stage."""
    z3, dT3, dw3 = _real_vs_ideal(spec, 1e3)
    z4, dT4, dw4 = _real_vs_ideal(spec, 1e4)
    assert abs(z3) < 1e-4
    assert z4 / z3 == pytest.approx(10.0, rel=0.01)        # Z - 1 proportional to P
    assert abs(dT3) < 1e-3                                  # K
    assert abs(dw3) < 5e-5                                  # relative work difference
    assert abs(dw4) > abs(dw3)                              # and it shrinks as P falls


def test_v4_plot(vdir):
    fig, ax = plt.subplots(figsize=(6.4, 4.2))
    for j, spec in enumerate(GASES_V4):
        dws = [abs(_real_vs_ideal(spec, P)[2]) for P in PRESSURES_V4]
        ax.loglog(np.array(PRESSURES_V4) / 1e5, dws, "o-", color=SERIES[j], label=spec)
    ax.set(xlabel="suction pressure (bar)", ylabel="|w_real / w_ideal − 1|",
           title="Test 4: real-gas stage work → ideal gas as P → 0\n(r = 1.1, η_s = 0.75, 20 °C)")
    ax.legend()
    fig.tight_layout()
    fig.savefig(vdir / "test4_real_to_ideal.png", dpi=130)
    plt.close(fig)


# ------------------------------------------------------------- unit tests
def test_stage_pressures_with_drops():
    ratios, idle = stage_pressures(1e5, 200e5, 3, 0.01)
    assert not idle
    assert math.prod(ratios) * 0.99 ** 3 * 1e5 == pytest.approx(200e5, rel=1e-12)
    assert len(set(round(r, 12) for r in ratios)) == 1
    ratios, idle = stage_pressures(1e5, 0.9e5, 3, 0.01)
    assert idle and ratios == [1.0, 1.0, 1.0]
    r, _ = stage_pressures(1e5, 100e5, 3, 0.0, ratios=[5.0, 4.0])
    assert r == pytest.approx([5.0, 4.0, 5.0])
    with pytest.raises(ValueError):
        stage_pressures(1e5, 100e5, 3, 0.0, ratios=[50.0, 4.0])


def test_idle_train_passes_gas_through():
    """Tank below suction pressure (THEORY 4.1): no compression, no work, coolers do not
    heat, and the isothermal reference work is zero (not an expansion's negative work)."""
    air = Fluid("air")
    tr = run_train(air, TrainSpec(N=3), 1.01325e5, 293.15, 0.5e5, 0.006)
    assert tr.idle and tr.W_shaft == 0.0 and tr.W_iso == 0.0
    assert tr.Q_ic == 0.0 and tr.Q_ac == 0.0
    assert tr.delivered.T == pytest.approx(293.15, abs=0.01)   # 20 C gas, coolers set to 30 C
    assert tr.delivered.P == pytest.approx(1.01325e5 * 0.99 ** 3, rel=1e-12)


def test_scale_ratios_keeps_equal_ratios_equal():
    r = scale_ratios([4.0, 4.0, 4.0], 1e5, 64e5, 8e5)
    assert r == pytest.approx([2.0, 2.0, 2.0])
    r = scale_ratios([8.0, 2.0], 1e5, 16e5, 4e5)  # log split 3:1 kept
    assert math.log(r[0]) / math.log(r[1]) == pytest.approx(3.0)


def test_train_energy_bookkeeping_telescopes():
    """sum(shaft work) - sum(cooler heat) = m (h_delivered - h_suction), exactly."""
    air = Fluid("air")
    res = run_train(air, TrainSpec(N=4), P1, T1, 242.33e5, 0.002)
    lhs = res.W_shaft - res.Q_ic - res.Q_ac
    rhs = res.m_dot * (res.delivered.h - res.h_suction)
    assert lhs == pytest.approx(rhs, rel=1e-10)
    assert res.delivered.P == pytest.approx(242.33e5, rel=1e-12)
    assert res.eta_s_train == pytest.approx(0.75, rel=1e-9)  # all stages 0.75
    assert 0 < res.eta_iso_shaft < 1 and res.eta_iso_elec < res.eta_iso_shaft


def test_auto_stages_picks_smallest_n_meeting_limits():
    air = Fluid("air")
    spec = TrainSpec(T_lim=423.15, r_max=4.0)
    N, res, tried = auto_stages(air, spec, P1, T1, 242.33e5, 0.002)
    assert res.T_d_max <= spec.T_lim and res.stages[0].r <= spec.r_max
    N_prev, r_prev, Td_prev = tried[-2]
    assert Td_prev > spec.T_lim or r_prev > spec.r_max
    with pytest.raises(ValueError, match="no stage count"):
        auto_stages(air, TrainSpec(T_lim=323.15), P1, T1, 242.33e5, 0.002, N_max=4)


def test_co2_intercooler_condensation_stops():
    """CO2 cooled to 20 °C at an interstage pressure above Psat (57.3 bar) and below
    Pc (73.8 bar) condenses: the train must stop with a phase message, not continue.
    Stage 1 ratio 60 -> 60.8 bar, intercooler outlet 60.2 bar at 20 °C."""
    from compfill.props import PhaseError
    co2 = Fluid("CO2")
    with pytest.raises(PhaseError, match="intercooler 1 outlet"):
        run_train(co2, TrainSpec(N=2, T_ic=293.15, T_ac=293.15, ratios=[60.0]), P1, T1, 100e5, 0.01)
