"""Units and standard flow conversions (THEORY.md section 3).

Internally everything is SI (Pa, K, kg, s). Conversions happen only here, at
the edge where numbers come in from a case file / the app or go out to a
report.

Standard volumetric flow (SLPM, SCFM, Nm3/h) is an *amount* of gas expressed
as the volume it would occupy at agreed reference conditions. Different
industries use different references, so compfill requires the reference to
be named and prints the mass flow it implies. Decided at Gate 0: the volume
is converted with the real-gas density at the reference state.
"""
from __future__ import annotations

from dataclasses import dataclass

PSI = 6894.757293168361      # Pa per psi (1 lbf/in2, exact by definition of lbf and inch)
ATM = 101325.0               # Pa, standard atmosphere (exact)
FT3 = 0.028316846592         # m3 per cubic foot (exact)
P_ATM_DEFAULT = ATM          # atmospheric pressure used for gauge units unless given

# Absolute pressure units: factor to Pa. Gauge units add atmospheric pressure.
_P_ABS = {"Pa": 1.0, "kPa": 1e3, "MPa": 1e6, "bar": 1e5, "bara": 1e5, "psia": PSI, "psi": PSI,
          "atm": ATM}
_P_GAUGE = {"barg": 1e5, "psig": PSI, "kPag": 1e3, "MPag": 1e6}


def pressure_to_SI(value, unit, P_atm=P_ATM_DEFAULT) -> float:
    """Pressure in `unit` -> absolute Pa. Gauge units: P = P_gauge + P_atm."""
    if unit in _P_ABS:
        return value * _P_ABS[unit]
    if unit in _P_GAUGE:
        return value * _P_GAUGE[unit] + P_atm
    raise ValueError(f"unknown pressure unit {unit!r}; use one of {sorted(_P_ABS) + sorted(_P_GAUGE)}")


def pressure_from_SI(P, unit, P_atm=P_ATM_DEFAULT) -> float:
    """Absolute Pa -> pressure in `unit`."""
    if unit in _P_ABS:
        return P / _P_ABS[unit]
    if unit in _P_GAUGE:
        return (P - P_atm) / _P_GAUGE[unit]
    raise ValueError(f"unknown pressure unit {unit!r}")


def temperature_to_SI(value, unit) -> float:
    """Temperature in K, C (degC) or F (degF) -> K."""
    if unit == "K":
        return value
    if unit in ("C", "degC", "°C"):
        return value + 273.15
    if unit in ("F", "degF", "°F"):
        return (value - 32.0) * 5.0 / 9.0 + 273.15
    raise ValueError(f"unknown temperature unit {unit!r}; use K, C or F")


def temperature_from_SI(T, unit) -> float:
    if unit == "K":
        return T
    if unit in ("C", "degC", "°C"):
        return T - 273.15
    if unit in ("F", "degF", "°F"):
        return (T - 273.15) * 9.0 / 5.0 + 32.0
    raise ValueError(f"unknown temperature unit {unit!r}")


# ------------------------------------------------------- standard conditions
@dataclass(frozen=True)
class Reference:
    """Standard reference conditions for converting standard volumes."""
    name: str
    T: float      # K
    P: float      # Pa
    source: str

    def describe(self) -> str:
        return (f"{self.name}: {self.T - 273.15:.2f} °C, {self.P / 1e3:.3f} kPa "
                f"({self.source})")


REFERENCES = {
    # Default (decided at Gate 0): US industrial gas convention, 70 °F and 1 atm
    "CGA_US": Reference("CGA_US", temperature_to_SI(70.0, "F"), ATM,
                        "US industrial gases, 70 °F and 14.696 psia; CGA Handbook of Compressed "
                        "Gases as cited by Wikipedia 'Standard cubic foot' (secondary)"),
    "ISO1217": Reference("ISO1217", 293.15, 100e3, "ISO 1217:2009 Annex F, 20 °C, 100 kPa, dry"),
    "normal_DIN1343": Reference("normal_DIN1343", 273.15, ATM, "DIN 1343 'normal', 0 °C, 101.325 kPa "
                                                               "(secondary)"),
    "IUPAC_STP": Reference("IUPAC_STP", 273.15, 100e3, "IUPAC STP since 1982, 0 °C, 100 kPa (secondary)"),
    "NIST_NTP": Reference("NIST_NTP", 293.15, ATM, "NIST NTP, 20 °C, 101.325 kPa (secondary)"),
    "US_60F": Reference("US_60F", temperature_to_SI(60.0, "F"), 14.7 * PSI,
                        "CGA S-1.2-1980 §2.10 'free air', 60 °F, 14.7 psia"),
}
DEFAULT_REFERENCE = "CGA_US"


def reference(name_or_TP=DEFAULT_REFERENCE) -> Reference:
    """A preset name, or a (T in K, P in Pa) tuple for custom conditions."""
    if isinstance(name_or_TP, Reference):
        return name_or_TP
    if isinstance(name_or_TP, str):
        try:
            return REFERENCES[name_or_TP]
        except KeyError:
            raise ValueError(f"unknown reference {name_or_TP!r}; presets: {sorted(REFERENCES)}") from None
    T, P = name_or_TP
    return Reference("custom", float(T), float(P), "user")


# Volumetric flow units: factor to m3/s (volumes at the reference state)
_VFLOW = {"m3/s": 1.0, "m3/h": 1 / 3600, "L/min": 1e-3 / 60, "SLPM": 1e-3 / 60,
          "ft3/min": FT3 / 60, "SCFM": FT3 / 60, "Nm3/h": 1 / 3600, "Sm3/h": 1 / 3600}


def reference_density(fluid, ref=DEFAULT_REFERENCE) -> float:
    """Real-gas density (kg/m3) of `fluid` at the reference state (Gate 0 decision 1)."""
    r = reference(ref)
    return fluid.state_PT(r.P, r.T, f"reference density at {r.name}").rho


def std_to_mass_flow(value, unit, fluid, ref=DEFAULT_REFERENCE) -> float:
    """Standard volumetric flow -> mass flow (kg/s):  m_dot = rho_ref * V_dot_std."""
    if unit not in _VFLOW:
        raise ValueError(f"unknown volumetric flow unit {unit!r}; use one of {sorted(_VFLOW)}")
    return reference_density(fluid, ref) * value * _VFLOW[unit]


def mass_to_std_volume(mass, fluid, ref=DEFAULT_REFERENCE) -> float:
    """Mass (kg) -> standard volume (m3) at the reference state."""
    return mass / reference_density(fluid, ref)


def mass_flow_to_std(m_dot, unit, fluid, ref=DEFAULT_REFERENCE) -> float:
    """Mass flow (kg/s) -> standard volumetric flow in `unit`."""
    return m_dot / reference_density(fluid, ref) / _VFLOW[unit]
