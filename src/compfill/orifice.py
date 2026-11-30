"""Real-gas isentropic nozzle / orifice flow for mode B (THEORY.md section 6.3).

From the reservoir state (P_r, T_r) the gas expands isentropically to a
throat pressure P_t. The mass flux through the throat is

    G(P_t) = rho(P_t, s0) * sqrt(2 (h0 - h(P_t, s0)))

The flow chokes at the throat pressure P* that maximises G; below P* the
throat stays at P*. So the mass flow into a tank at pressure P is

    m_dot = Cd * A * G(max(P, P*)).

Ideal-gas check: G* = P_r sqrt(k/(R T_r)) (2/(k+1))^((k+1)/(2(k-1))).
"""
from __future__ import annotations

import math

from scipy.optimize import minimize_scalar


class Orifice:
    def __init__(self, fluid, P_r, T_r, Cd, area):
        self.fluid, self.P_r, self.T_r, self.Cd, self.area = fluid, P_r, T_r, Cd, area
        st = fluid.state_PT(P_r, T_r, "reservoir")
        self.h0, self.s0 = st.h, st.s
        self._T_last = T_r
        self.P_star = self.choked_pressure()
        self.G_star = self.mass_flux(self.P_star)

    def mass_flux(self, P_t) -> float:
        """G(P_t) in kg/(m2 s) for an isentropic expansion from the reservoir to P_t."""
        if P_t >= self.P_r:
            return 0.0
        st = self.fluid.T_from_Ps(P_t, self.s0, self._T_last, where="orifice throat")
        self._T_last = st.T
        return st.rho * math.sqrt(max(2.0 * (self.h0 - st.h), 0.0))

    def choked_pressure(self) -> float:
        """Throat pressure P* that maximises G (bounded search in ln P)."""
        res = minimize_scalar(lambda x: -self.mass_flux(math.exp(x)),
                              bounds=(math.log(0.05 * self.P_r), math.log(0.999 * self.P_r)),
                              method="bounded", options={"xatol": 1e-10})
        return math.exp(res.x)

    def mass_flow(self, P_tank) -> float:
        """Mass flow (kg/s) into a tank at P_tank: choked below P*, subsonic above."""
        return self.Cd * self.area * self.mass_flux(max(P_tank, self.P_star))
