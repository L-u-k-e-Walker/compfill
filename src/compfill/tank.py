"""Tank geometry and lumped wall (THEORY.md sections 5 and 7.1-7.3).

The tank is a rigid volume V. The wall is ONE temperature node with heat
capacity sum(m_j c_j) over its layers (liner, shell, wrap): no temperature
gradient through the thickness. A Biot-number check warns when that is poor.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from . import heat

# Wall specific heats, J/(kg K), with sources (THEORY 7.2, RECON 7)
WALL_MATERIALS = {
    "stainless_304": (469.0, "NIST cryogenic material properties fit at 300 K (fit range 4-300 K, ±5 %)"),
    "steel_CrMo": (469.0, "assumed equal to 304 stainless (no open source found for Cr-Mo cylinder steel)"),
    "aluminium_6061": (954.0, "NIST cryogenic material properties fit at 300 K (fit range 4-300 K, ±5 %)"),
    "Woodfield2008_Al_liner": (896.0, "derived from Woodfield et al. 2008 Table 2 as k/(rho alpha)"),
    "Woodfield2008_CFRP": (799.0, "derived from Woodfield et al. 2008 Table 2 as k/(rho alpha)"),
}


@dataclass
class WallLayer:
    """One wall layer. Give `material` (a WALL_MATERIALS key) or `cp` directly."""
    mass: float                     # kg
    material: str | None = None
    cp: float | None = None         # J/(kg K); overrides the material value
    thickness: float | None = None  # m, optional (Biot check)
    conductivity: float | None = None  # W/(m K), optional (Biot check)
    mass_source: str = "user"

    def __post_init__(self):
        if self.cp is None:
            if self.material not in WALL_MATERIALS:
                raise ValueError(f"wall layer needs cp or a material from {sorted(WALL_MATERIALS)}")
            self.cp, self.cp_source = WALL_MATERIALS[self.material]
        else:
            self.cp_source = "user"


@dataclass
class Tank:
    """Rigid tank with a lumped wall.

    Geometry: give the inner area A_in directly, or let it follow from V and
    L/D for a cylinder with flat ends:  V = pi D^2 L / 4,  A = pi D L + pi D^2 / 2.
    """
    V: float                                  # m3, internal volume
    layers: list = field(default_factory=list)  # WallLayer list
    A_in: float | None = None                 # m2
    A_out: float | None = None                # m2 (default = A_in, thin wall, assumed)
    L_over_D: float = 3.0                     # assumed, approved at Gate 0
    h_in_fill: float = heat.H_IN_FILL
    h_in_settle: float = heat.H_IN_SETTLE
    h_out: float = heat.H_OUT
    heat_model: str = "constant"              # "constant" or "woodfield2007"
    inlet_diameter: float | None = None       # m, for the correlation
    height: float | None = None               # m, characteristic height H for the correlation

    def __post_init__(self):
        if self.V <= 0:
            raise ValueError("tank volume must be positive")
        self.D = (4.0 * self.V / (math.pi * self.L_over_D)) ** (1.0 / 3.0)
        self.L = self.L_over_D * self.D
        self.area_source = "user"
        if self.A_in is None:
            self.A_in = math.pi * self.D * self.L + math.pi * self.D ** 2 / 2.0
            self.area_source = f"cylinder with flat ends, L/D = {self.L_over_D} (assumed)"
        if self.A_out is None:
            self.A_out = self.A_in
        if self.height is None:
            self.height = self.L
        if self.heat_model not in ("constant", "woodfield2007"):
            raise ValueError("heat_model must be 'constant' or 'woodfield2007'")
        if self.heat_model == "woodfield2007" and self.inlet_diameter is None:
            raise ValueError("the woodfield2007 heat model needs inlet_diameter")

    @property
    def heat_capacity(self) -> float:
        """Wall heat capacity m_w c_w = sum over layers (J/K)."""
        return sum(layer.mass * layer.cp for layer in self.layers)

    def biot_warnings(self) -> list[str]:
        """Bi = h_in t / k per layer; lumped wall is poor for Bi > 0.1 (THEORY 7.3)."""
        out = []
        for layer in self.layers:
            if layer.thickness and layer.conductivity:
                Bi = self.h_in_fill * layer.thickness / layer.conductivity
                if Bi > 0.1:
                    out.append(f"wall layer ({layer.material or 'user'}) Biot number {Bi:.2f} > 0.1: the "
                               "lumped wall overstates how fast this layer heats through")
        if not self.layers:
            out.append("tank has no wall layers: the wall has zero heat capacity")
        return out
