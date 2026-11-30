"""Gas-to-wall heat transfer coefficients (THEORY.md section 7.4).

Two models for the inner coefficient h_in:

* constant     cited defaults: 500 W/(m2 K) during filling, 250 after filling,
               outer 4.5 W/(m2 K) (Woodfield, Monde, Takano 2008, "tentatively
               assumed" for H2 in Type-3 tanks).
* woodfield    mixed-convection correlation measured during charging
               (Woodfield, Monde, Mitsutake 2007, Eq. 5):
                   Nu_H = 0.56 Re_d^0.67 + 0.104 Ra_H^0.352
               and natural convection only after filling (Eq. 7, Daney 1976):
                   Nu_H = 0.104 Ra_H^0.352
               with Nu_H = h H / lambda, Re_d = 4 m_dot / (pi d mu),
               Ra_H = g beta |T_g - T_w| cp rho^2 H^3 / (mu lambda),
               properties at the bulk gas temperature.
"""
from __future__ import annotations

import math

G = 9.80665  # m/s2, standard gravity

H_IN_FILL = 500.0     # W/(m2 K)  Woodfield et al. 2008
H_IN_SETTLE = 250.0   # W/(m2 K)  Woodfield et al. 2008
H_OUT = 4.5           # W/(m2 K)  Woodfield et al. 2008
H_SOURCE = ("Woodfield, Monde, Takano 2008, J. Thermal Sci. Tech. 3(2) 241: values 'tentatively "
            "assumed' for H2 in 39-205 L Type-3 tanks; assumed transferable to other gases and tanks")

# Validity of the Woodfield 2007 charging correlation (Eq. 6a, 6b)
RA_RANGE = (3e5, 4.2e11)
RE_RANGE = (270.0, 1.2e5)


def expansion_coefficient(fluid, P, T, dT=0.05):
    """beta = -(1/rho) (d rho / d T) at constant P, central difference."""
    lo = fluid.state_PT(P, T - dT, "expansion coefficient")
    hi = fluid.state_PT(P, T + dT, "expansion coefficient")
    rho = fluid.state_PT(P, T, "expansion coefficient").rho
    return -(hi.rho - lo.rho) / (2 * dT) / rho


def rayleigh(fluid, gas, T_wall, H):
    """Ra_H = g beta |T_g - T_w| cp rho^2 H^3 / (mu lambda)."""
    mu, lam = fluid.transport(gas.P, gas.T)
    beta = expansion_coefficient(fluid, gas.P, gas.T)
    return G * beta * abs(gas.T - T_wall) * gas.cp * gas.rho ** 2 * H ** 3 / (mu * lam), mu, lam


def woodfield2007(fluid, gas, T_wall, m_dot, d, H):
    """Inner h during charging, Woodfield et al. 2007 Eq. (5).

    Returns (h in W/(m2 K), list of validity warnings).
    """
    Ra, mu, lam = rayleigh(fluid, gas, T_wall, H)
    Re = 4.0 * m_dot / (math.pi * d * mu)
    Nu = 0.56 * Re ** 0.67 + 0.104 * Ra ** 0.352
    warnings = []
    if not RA_RANGE[0] <= Ra <= RA_RANGE[1]:
        warnings.append(f"Woodfield 2007 correlation used at Ra_H = {Ra:.3g}, outside its range {RA_RANGE}")
    if not RE_RANGE[0] <= Re <= RE_RANGE[1]:
        warnings.append(f"Woodfield 2007 correlation used at Re_d = {Re:.3g}, outside its range {RE_RANGE}")
    return Nu * lam / H, warnings


def daney1976(fluid, gas, T_wall, H):
    """Inner h by natural convection only (after filling), Woodfield 2007 Eq. (7)."""
    Ra, _, lam = rayleigh(fluid, gas, T_wall, H)
    return 0.104 * Ra ** 0.352 * lam / H, []
