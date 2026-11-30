"""Verification test 6 (light version): Johnson et al. 2015 Sandia H2 fills.

The full comparison (all cases, effective h fit, plot) is studies/test6_johnson2015/run.py.
Assertions here:
  (a) EOS initial mass vs the reported one for the higher-pressure cases 4 and 5, within
      2 % (set before running: a 0.01 MPa pressure reading at 2-5 MPa and +-0.5 K are
      < 1 %). Cases 1-3 at 0.14-0.17 MPa are reported only: a few grams, where a 0.01 MPa
      reading alone is 7 %.
  (b) Regression check on case 4 (recorded after the first run, see docs/LOG.md): the
      measured maximum lies between the adiabatic model and the model with the wall held at
      room temperature and h = 500 W/(m2 K).
"""
import pytest

from compfill.data_johnson2015 import CASES, P_FINAL, T_ROOM, V_TANK
from compfill.fill import FillCase, TemperatureSupply, run_fill
from compfill.props import Fluid
from compfill.tank import Tank, WallLayer

H2 = Fluid("H2")


@pytest.mark.parametrize("case_no", [4, 5])
def test_v6a_initial_mass_from_eos(case_no):
    P0, tf, T0, Tin, mi, mf, mt, Tmax, _ = CASES[case_no]
    m0 = H2.state_PT(P0 * 1e6, T0 + 273.15).rho * V_TANK * 1e3
    assert m0 == pytest.approx(mi, rel=0.02)


def test_v6b_case4_measured_between_model_limits():
    P0, tf, T0, Tin, mi, mf, mt, Tmax, _ = CASES[4]
    m0 = H2.state_PT(P0 * 1e6, T0 + 273.15).rho * V_TANK
    ends = []
    for h, adiabatic in [(0.0, True), (500.0, False)]:
        tank = Tank(V=V_TANK, layers=[WallLayer(mass=1e6, cp=1e3)], L_over_D=2.54, h_in_fill=h)
        case = FillCase(H2, tank, TemperatureSupply(Tin + 273.15, mf / 1e3 / tf), P_target=P_FINAL,
                        P0=P0 * 1e6, T0=T0 + 273.15, Tw0=T_ROOM, T_amb=T_ROOM, adiabatic=adiabatic,
                        settle=False, n_out=10)
        ends.append(run_fill(case, stop="mass", target=m0 + mf / 1e3).end_fill.T - 273.15)
    assert ends[0] > Tmax > ends[1]
