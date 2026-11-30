"""Unit conversions and standard flow (THEORY 3)."""
import pytest

from compfill import units
from compfill.props import Fluid, IdealGas


def test_psig_target_of_gate_1():
    # 3,500 psig = 3,514.696 psia = 242.33 bar(a)  (Gate 0 decision 4)
    P = units.pressure_to_SI(3500.0, "psig")
    assert P == pytest.approx((3500.0 + 14.6959487755) * 6894.757293168361, rel=1e-12)
    assert P / 1e5 == pytest.approx(242.3298, abs=1e-4)
    assert units.pressure_from_SI(P, "psig") == pytest.approx(3500.0, rel=1e-12)
    assert units.pressure_from_SI(P, "barg") == pytest.approx(241.3165, abs=1e-4)


def test_temperatures():
    assert units.temperature_to_SI(70.0, "F") == pytest.approx(294.261111, abs=1e-6)
    assert units.temperature_to_SI(20.0, "C") == pytest.approx(293.15)
    assert units.temperature_from_SI(373.15, "F") == pytest.approx(212.0)


def test_default_reference_is_cga_70F():
    r = units.reference()
    assert r.name == "CGA_US" and r.T == pytest.approx(294.2611, abs=1e-4) and r.P == 101325.0


def test_standard_flow_uses_real_gas_density():
    """m_dot = rho_ref V_std with the real density (Gate 0 decision 1). For CO2 the
    real density exceeds the ideal-gas value by 1/Z (about 0.6 %, RECON 6)."""
    co2 = Fluid("CO2")
    ref = units.reference("normal_DIN1343")
    m = units.std_to_mass_flow(60.0, "SLPM", co2, ref)  # 60 SLPM = 1 L/s
    rho_ideal = ref.P / (co2.R * ref.T)  # R of the EOS itself
    Z = co2.state_PT(ref.P, ref.T).Z
    assert m == pytest.approx(1e-3 * rho_ideal / Z, rel=1e-10)
    assert 1 / Z - 1 == pytest.approx(0.0067, abs=0.001)


def test_round_trip_and_units():
    air = Fluid("air")
    m = units.std_to_mass_flow(100.0, "SCFM", air)
    assert units.mass_flow_to_std(m, "SCFM", air) == pytest.approx(100.0, rel=1e-12)
    assert units.mass_flow_to_std(m, "m3/h", air) == pytest.approx(100.0 * 0.028316846592 * 60, rel=1e-12)
    g = IdealGas("air")
    assert units.mass_to_std_volume(1.0, g, (273.15, 101325.0)) == pytest.approx(
        g.R * 273.15 / 101325.0, rel=1e-12)


def test_unknown_units_raise():
    with pytest.raises(ValueError):
        units.pressure_to_SI(1.0, "torr")
    with pytest.raises(ValueError):
        units.reference("STP")
