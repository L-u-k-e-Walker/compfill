"""Tank fill tests, including MISSION verification tests 3 and 5 (test 6 in test_johnson2015.py)."""
import math

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pytest

from compfill import heat, units
from compfill.balance import sankey_flows
from compfill.fill import (CompressorSupply, FillCase, ReservoirSupply, TemperatureSupply, overfill,
                           run_fill)
from compfill.orifice import Orifice
from compfill.plotstyle import SERIES, TEXT2
from compfill.props import Fluid, IdealGas, PhaseError
from compfill.tank import Tank, WallLayer
from compfill.train import TrainSpec

T_IN = 293.15


def steel_tank(V=0.050, mass=60.0):
    return Tank(V=V, layers=[WallLayer(mass=mass, material="steel_CrMo", mass_source="assumed")])


# ----------------------------------------------------------- verification 3
def _adiabatic_ideal_fill(m0_ratio, g, T_r=T_IN):
    """Constant-enthalpy ideal-gas source (mode B, fixed flow), adiabatic, from a nearly
    evacuated tank to 200 bar."""
    V, P_end = 0.010, 200e5
    m_end_guess = P_end * V / (g.R * g.k * T_r)
    P0 = m0_ratio * m_end_guess * g.R * T_r / V
    case = FillCase(g, Tank(V=V, layers=[WallLayer(mass=1.0, cp=500.0)]),
                    ReservoirSupply(P_r=1000e5, T_r=T_r, m_dot=0.01), P_target=P_end, P0=P0, T0=T_r,
                    adiabatic=True, settle=False, n_out=20)
    return run_fill(case)


def test_v3_adiabatic_fill_reaches_k_times_T_in(vdir):
    """Mass and energy: m u_end = m0 cv T0 + (m - m0) cp T_in, so
    T_end = (m0 T0 + (m - m0) k T_in)/m  ->  k T_in as m0 -> 0."""
    g = IdealGas("air")
    ratios = [1e-1, 1e-2, 1e-3, 1e-4, 1e-6]
    T_ends = []
    for q in ratios:
        r = _adiabatic_ideal_fill(q, g)
        m, m0 = r.m_end, r.m0
        exact = (m0 * T_IN + (m - m0) * g.k * T_IN) / m
        assert r.end_fill.T == pytest.approx(exact, rel=1e-7)
        assert r.end_fill.P == pytest.approx(200e5, rel=1e-6)
        T_ends.append(r.end_fill.T)
    assert T_ends[-1] == pytest.approx(g.k * T_IN, rel=1e-5)
    fig, ax = plt.subplots(figsize=(6.4, 4.0))
    ax.semilogx(ratios, np.array(T_ends) / T_IN, "o-", color=SERIES[0], label="compfill, adiabatic fill")
    ax.axhline(g.k, color=TEXT2, ls="--", lw=1)
    ax.annotate(f"k = {g.k:.4f}", (ratios[-1], g.k), xytext=(0, 6), textcoords="offset points", color=TEXT2)
    ax.set(xlabel="initial mass / final mass", ylabel="T_end / T_in",
           title="Test 3: adiabatic fill from a constant-enthalpy source\n(ideal air, T_end → k T_in as the tank starts empty)")
    ax.invert_xaxis()
    ax.legend(loc="lower left")
    fig.tight_layout()
    fig.savefig(vdir / "test3_adiabatic_fill.png", dpi=130)
    plt.close(fig)


def test_v3b_ideal_orifice_matches_compressible_flow_formula():
    g = IdealGas("N2")
    k, R, P0, T0 = g.k, g.R, 300e5, 300.0
    o = Orifice(g, P0, T0, Cd=1.0, area=1.0)
    G_star = P0 * math.sqrt(k / (R * T0)) * (2 / (k + 1)) ** ((k + 1) / (2 * (k - 1)))
    assert o.P_star == pytest.approx(P0 * (2 / (k + 1)) ** (k / (k - 1)), rel=1e-5)
    assert o.G_star == pytest.approx(G_star, rel=1e-9)
    p = 0.9  # subsonic
    G_sub = P0 * math.sqrt(2 * k / ((k - 1) * R * T0) * (p ** (2 / k) - p ** ((k + 1) / k)))
    assert o.mass_flow(p * P0) == pytest.approx(G_sub, rel=1e-9)
    assert o.mass_flow(0.1 * P0) == pytest.approx(G_star, rel=1e-9)  # choked: independent of tank P


# ----------------------------------------------------------- verification 5
def _check_conservation(res):
    b = res.balance
    assert abs(b["residual"]) < 0.005          # MISSION: < 0.5 %
    assert abs(b["mass_residual"]) < 1e-9
    assert abs(b["U_eos_residual"]) < 1e-6
    return b


def test_v5_conservation_mode_A_air():
    air = Fluid("air")
    m = units.std_to_mass_flow(300.0, "SLPM", air)
    case = FillCase(air, steel_tank(), CompressorSupply(101325.0, T_IN, m), P_target=242.33e5,
                    P0=101325.0, T0=T_IN)
    res = run_fill(case)
    _check_conservation(res)
    assert case.supply.N_used == 7                   # as in the Gate 1 sweep
    assert res.end_settle.T == pytest.approx(case.T_amb, abs=case.settle_tol + 1e-6)
    # Settled pressure is the constant-density state at ambient (exact asymptote)
    assert res.P_settled_inf == pytest.approx(Fluid("air").state_DT(res.end_fill.rho, case.T_amb).P)
    assert res.end_settle.P == pytest.approx(res.P_settled_inf, rel=2e-3)
    # Sankey inputs equal outputs
    flows = sankey_flows(res)
    tin = sum(v for _, v, d in flows if d == "in")
    tout = sum(v for _, v, d in flows if d == "out")
    assert tin == pytest.approx(tout, rel=1e-9)


def test_v5_conservation_mode_B_orifice_N2():
    n2 = Fluid("N2")
    case = FillCase(n2, steel_tank(V=0.020, mass=25.0),
                    ReservoirSupply(P_r=300e5, T_r=T_IN, Cd=0.8, area=math.pi * 0.0005 ** 2),
                    P_target=200e5, P0=1e5, T0=T_IN)
    res = run_fill(case)
    _check_conservation(res)
    assert res.end_fill.T > T_IN + 20  # classic hot fill


def test_v5_conservation_temperature_supply_H2_woodfield():
    h2 = Fluid("H2")
    tank = Tank(V=0.0369, layers=[WallLayer(mass=10.0, material="Woodfield2008_CFRP")],
                heat_model="woodfield2007", inlet_diameter=0.004)
    case = FillCase(h2, tank, TemperatureSupply(T_supply=T_IN, m_dot=0.004), P_target=13.79e6,
                    P0=1e5, T0=T_IN, t_settle_max=3600.0)
    res = run_fill(case)
    _check_conservation(res)


def test_v5_overfill_settles_to_target():
    """Overfill: fill to the mass that gives the target at ambient; settling then returns
    the target pressure (THEORY 6.5)."""
    air = Fluid("air")
    m = units.std_to_mass_flow(300.0, "SLPM", air)
    case = FillCase(air, steel_tank(), CompressorSupply(101325.0, T_IN, m), P_target=242.33e5,
                    P0=101325.0, T0=T_IN)
    res = overfill(case)
    _check_conservation(res)
    assert res.P_settled_inf == pytest.approx(242.33e5, rel=1e-6)
    assert res.end_fill.P > 242.33e5


def test_v5_heos_vs_pr_report(vdir):
    """Reported, not pass/fail: the same mode-A fill with HEOS and PR for air and N2."""
    rows = []
    for gas, models in [("air", [("air", "HEOS"), ("air_mix", "HEOS"), ("air_mix", "PR")]),
                        ("N2", [("N2", "HEOS"), ("N2", "PR")])]:
        for spec, backend in models:
            fl = Fluid(spec, backend)
            m = 0.006  # kg/s, same mass flow for every model
            case = FillCase(fl, steel_tank(), CompressorSupply(101325.0, T_IN, m, N=7), P_target=242.33e5,
                            P0=101325.0, T0=T_IN, n_out=40)
            res = run_fill(case)
            _check_conservation(res)
            rows.append(dict(gas=gas, model=f"{spec} {backend}", t_fill_min=res.t_fill / 60,
                             m_end_kg=res.m_end, T_end_C=res.end_fill.T - 273.15, Z_end=res.end_fill.Z,
                             P_settled_bar=res.P_settled_inf / 1e5,
                             E_elec_kWh=res.totals_fill["E_elec"] / 3.6e6,
                             spec_kWh_kg=res.totals_fill["E_elec"] / 3.6e6 / res.totals_fill["m_in"],
                             T_d_max_C=res.T_d_max - 273.15))
    df = pd.DataFrame(rows)
    df.to_csv(vdir / "test5_heos_vs_pr.csv", index=False)
    heos = df[df.model == "air HEOS"].iloc[0]
    pr = df[df.model == "air_mix PR"].iloc[0]
    assert abs(pr.m_end_kg / heos.m_end_kg - 1) < 0.10  # sanity only; the size is the result


# ------------------------------------------------------------- unit tests
def test_mode_B_target_above_reservoir_rejected():
    n2 = Fluid("N2")
    case = FillCase(n2, steel_tank(), ReservoirSupply(P_r=200e5, T_r=T_IN, m_dot=0.01), P_target=250e5,
                    P0=1e5, T0=T_IN)
    with pytest.raises(ValueError, match="below the reservoir"):
        run_fill(case)


def test_co2_fill_condensing_in_tank_stops():
    """CO2 filled at 20 °C: the tank reaches the saturation pressure (57.3 bar) and
    condenses; the run must stop with a phase message."""
    co2 = Fluid("CO2")
    case = FillCase(co2, steel_tank(V=0.010, mass=15.0), TemperatureSupply(T_supply=T_IN, m_dot=0.01),
                    P_target=70e5, P0=1e5, T0=T_IN, T_amb=T_IN)
    with pytest.raises(PhaseError):
        run_fill(case)


def test_woodfield_correlation_formula():
    """Eq. (5) evaluated by hand from the same properties."""
    n2 = Fluid("N2")
    gas = n2.state_PT(50e5, 330.0)
    T_w, m_dot, d, H = 300.0, 0.01, 0.004, 0.5
    h, warnings = heat.woodfield2007(n2, gas, T_w, m_dot, d, H)
    mu, lam = n2.transport(gas.P, gas.T)
    beta = heat.expansion_coefficient(n2, gas.P, gas.T)
    Re = 4 * m_dot / (math.pi * d * mu)
    Ra = 9.80665 * beta * 30.0 * gas.cp * gas.rho ** 2 * H ** 3 / (mu * lam)
    assert h == pytest.approx((0.56 * Re ** 0.67 + 0.104 * Ra ** 0.352) * lam / H, rel=1e-12)
    assert any("outside its range" in w for w in warnings) == (not (3e5 <= Ra <= 4.2e11 and 270 <= Re <= 1.2e5))
    assert 0.9 * gas.T ** -1 < beta < 1.1 * gas.T ** -1  # near-ideal gas: beta ~ 1/T


def test_tank_geometry_and_presets():
    t = steel_tank(V=0.050)
    assert math.pi * t.D ** 2 / 4 * t.L == pytest.approx(0.050)
    assert t.A_in == pytest.approx(math.pi * t.D * t.L + math.pi * t.D ** 2 / 2)
    assert t.heat_capacity == pytest.approx(60.0 * 469.0)
    with pytest.raises(ValueError):
        WallLayer(mass=1.0, material="unobtainium")
