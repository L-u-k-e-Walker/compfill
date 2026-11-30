"""Unit tests for the property layer (THEORY 2). Expected behaviour from docs/RECON.md."""
import pytest

from compfill.props import Fluid, IdealGas, PhaseError, PropertyError, State, solve_T

CASES = [("air", "HEOS"), ("N2", "HEOS"), ("H2", "HEOS"), ("He", "HEOS"), ("CH4", "HEOS"),
         ("air_mix", "HEOS"), ({"CO2": 0.9, "N2": 0.1}, "HEOS"), ({"N2": 0.5, "H2": 0.5}, "HEOS"),
         ("air_mix", "PR"), ("N2", "PR"), ("H2", "PR")]
STATES = [(1.01325e5, 250.0), (50e5, 300.0), (241e5, 350.0), (450e5, 500.0)]


@pytest.mark.parametrize("spec,backend", CASES)
def test_inverse_solves_round_trip(spec, backend):
    """T from (P,h), (P,s) and (rho,u) reproduces the PT state to 1e-7 K."""
    f = Fluid(spec, backend)
    for P, T in STATES:
        st = f.state_PT(P, T)
        guess = 0.7 * T  # a deliberately poor guess
        assert f.T_from_Ph(P, st.h, guess).T == pytest.approx(T, abs=1e-7)
        assert f.T_from_Ps(P, st.s, guess).T == pytest.approx(T, abs=1e-7)
        # (rho, u) reference from a direct DT state: a PT state carries CoolProp's own
        # density-iteration error (~1e-7 K in u for CH4 at 500 K), which is not ours to test
        ref = f.state_DT(st.rho, T)
        back = f.T_from_rhou(ref.rho, ref.u, guess)
        assert back.T == pytest.approx(T, abs=1e-7)
        assert back.P == pytest.approx(ref.P, rel=1e-9)


def test_residual_check_catches_a_jump():
    """A property with a jump has no exact root; Brent converges onto the jump and
    the residual check must refuse the answer (guards against silent wrong states)."""
    def fake(T):
        h = 1000.0 * T + (50_000.0 if T > 350.0 else 0.0)
        return State(P=1e5, T=T, rho=1.0, h=h, s=0.0, u=0.0, cp=1000.0, cv=700.0, Z=1.0)

    with pytest.raises(PropertyError, match="residual"):
        solve_T(fake, "h", 375_000.0, 300.0, 100.0, 1000.0)


def test_pure_co2_condensation_stops():
    co2 = Fluid("CO2")
    with pytest.raises(PhaseError, match="condensed"):
        co2.check_phase(co2.state_PT(60e5, 293.15), "test")
    st, warnings = co2.check_phase(co2.state_PT(50e5, 293.15), "test")  # gas below Psat = 57.3 bar
    assert st.phase == "gas" and not warnings
    st, warnings = co2.check_phase(co2.state_PT(80e5, 293.15), "test", "suction")
    assert st.phase == "supercritical_liquid" and warnings


def test_pure_co2_two_phase_tank_state_stops():
    co2 = Fluid("CO2")
    st = co2.state_DT(400.0, 293.15)  # between saturated vapour (194) and liquid (773 kg/m3)
    with pytest.raises(PhaseError, match="two-phase"):
        co2.check_phase(st, "tank")


def test_mixture_two_phase_stops():
    mix = Fluid({"CO2": 0.9, "N2": 0.1})
    with pytest.raises(PhaseError, match="two-phase"):
        mix.check_phase(mix.state_PT(40e5, 270.0), "test")


def test_mixture_dense_state_fallback_matches_stable_density():
    """Gas-imposed PT fails at 300 K / 200 bar for CO2/N2 90/10 (RECON 3.5); the
    unimposed retry must give the stable state, which the phase check confirms."""
    mix = Fluid({"CO2": 0.9, "N2": 0.1})
    st = mix.state_PT(200e5, 300.0)
    st, _ = mix.check_phase(st, "test")
    assert st.rho > 500.0


def test_air_is_never_checked_against_two_phase():
    import CoolProp.CoolProp as CP
    mix = Fluid("air_mix")
    assert mix.T_guard == pytest.approx(CP.PropsSI("Tcrit", "Oxygen") + 10.0, abs=1e-9)  # O2 has the highest Tc
    st, _ = mix.check_phase(mix.state_PT(241e5, 233.15), "test")
    assert st.phase == "gas (above guard T)"


def test_outside_validity_window_stops():
    with pytest.raises(PropertyError, match="validity range"):
        Fluid("CH4").state_PT(1e5, 700.0)  # Tmax 625 K; CoolProp would extrapolate silently
    with pytest.raises(PropertyError, match="validity range"):
        Fluid("O2").state_PT(900e5, 300.0)  # pmax 800 bar


def test_pr_keeps_working_after_many_calls():
    """A PR flash can clear the imposed phase (RECON 3.4); compfill re-imposes it."""
    f = Fluid("N2", "PR")
    for _ in range(3):
        st = f.state_PT(241e5, 293.15)
        f.T_from_Ph(241e5, st.h, 280.0)
    assert f.state_PT(241e5, 293.15).Z == pytest.approx(1.04826, abs=1e-4)  # RECON 04 b


def test_ideal_gas_relations():
    g = IdealGas("air")
    st = g.state_PT(5e5, 400.0)
    assert st.P == pytest.approx(st.rho * g.R * st.T, rel=1e-14)
    assert g.k == pytest.approx(g.cp / (g.cp - g.R))
    assert g.k == pytest.approx(1.4001, abs=1e-4)  # RECON 03: cp0(293.15 K) = 1004.46 J/kg/K
    assert g.T_from_Ps(1e5, st.s).T == pytest.approx(400.0 * (1e5 / 5e5) ** ((g.k - 1) / g.k), rel=1e-12)


def test_ideal_gas_warns_when_real_gas_would_condense():
    g = IdealGas("CO2")
    _, warnings = g.check_phase(g.state_PT(60e5, 293.15), "test")
    assert warnings and "hides condensation" in warnings[0]


def test_bad_specs_raise():
    with pytest.raises(ValueError):
        Fluid({"N2": 0.5, "O2": 0.4})
    with pytest.raises(ValueError):
        Fluid("air", backend="SRK")
