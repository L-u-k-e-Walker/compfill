"""Gas properties (THEORY.md section 2).

Two property models share one interface:

* ``Fluid``    real gas through CoolProp, backend "HEOS" (default) or "PR".
* ``IdealGas`` ideal gas with constant cp (THEORY 2.5).

Both answer the same questions:

* ``state_PT(P, T)``      state from pressure and temperature
* ``state_DT(rho, T)``    state from density and temperature
* ``T_from_Ph(P, h)``     temperature from pressure and enthalpy
* ``T_from_Ps(P, s)``     temperature from pressure and entropy
* ``T_from_rhou(rho, u)`` temperature from density and internal energy
* ``check_phase(state)``  stop if the state is two-phase / condensed (THEORY 2.4)

Everything is SI and per kilogram: Pa, K, kg/m3, J/kg, J/(kg K).

Why the code looks the way it does (evidence in docs/RECON.md):

* Only CoolProp's direct PT and DT inputs are used. Its other flashes can
  hang for minutes or return a wrong temperature without an error for
  mixtures. Temperatures from (P, h), (P, s) and (rho, u) are found here with
  a bracketed root finder instead, and every answer is checked.
* For mixtures and for Peng-Robinson the gas phase is imposed before every
  call (about 200x faster for mixtures). Imposing it switches off CoolProp's
  phase-stability test, so phase checks use a separate, unimposed HEOS state.
* CoolProp extrapolates silently above an equation's maximum temperature, so
  the validity window is enforced here.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, replace

import CoolProp.CoolProp as CP
from scipy.optimize import brentq

R_UNIVERSAL = 8.314462618  # J/(mol K), CODATA 2018 exact value

# Short names accepted in case files -> CoolProp fluid names
ALIASES = {
    "N2": "Nitrogen", "O2": "Oxygen", "Ar": "Argon", "CO2": "CarbonDioxide",
    "H2": "Hydrogen", "CH4": "Methane", "He": "Helium", "air": "Air",
}
# Dry air as a 3-component mixture (composition used by Lemmon et al. 2000)
AIR_MIX = {"N2": 0.7812, "O2": 0.2096, "Ar": 0.0092}

T_GUARD_MARGIN = 10.0  # K, THEORY 2.4 (assumed, approved at Gate 0)
SOLVE_XTOL = 1e-9  # K, temperature tolerance of the inverse solves
# K, temperature-equivalent residual allowed after a solve. Peng-Robinson h and s carry
# round-off noise up to ~2e-5 K-equivalent (seen in Phase 2); the smallest silent error
# found in recon was 15 K. 1e-3 K sits safely between the two.
RESIDUAL_TOL_K = 1e-3


class PropertyError(RuntimeError):
    """A property call failed or gave an answer that did not pass its check."""


class PhaseError(PropertyError):
    """A state is two-phase or condensed; the gas-only model cannot continue."""


@dataclass(frozen=True)
class State:
    """One thermodynamic state, SI units, per kg."""
    P: float      # Pa
    T: float      # K
    rho: float    # kg/m3
    h: float      # J/kg
    s: float      # J/(kg K)
    u: float      # J/kg
    cp: float     # J/(kg K)
    cv: float     # J/(kg K)
    Z: float      # compressibility factor P/(rho R T)
    phase: str = "unchecked"  # filled in by check_phase()


def parse_spec(spec):
    """Gas spec -> (list of CoolProp names, list of mole fractions, label).

    ``spec`` is a name ("N2", "air", "air_mix", "Nitrogen") or a dict of mole
    fractions {"N2": 0.79, "O2": 0.21}. Fractions must sum to 1 within 1e-6
    (they are then normalised exactly).
    """
    if isinstance(spec, str):
        if spec == "air_mix":
            spec = dict(AIR_MIX)
        else:
            name = ALIASES.get(spec, spec)
            return [name], [1.0], spec
    if not isinstance(spec, dict) or not spec:
        raise ValueError(f"gas spec must be a name or a dict of mole fractions, got {spec!r}")
    total = sum(spec.values())
    if abs(total - 1.0) > 1e-6:
        raise ValueError(f"mole fractions sum to {total}, not 1")
    if any(v <= 0 for v in spec.values()):
        raise ValueError(f"mole fractions must be positive: {spec}")
    names = [ALIASES.get(k, k) for k in spec]
    x = [v / total for v in spec.values()]
    label = "/".join(f"{k} {100 * v:.4g}%" for k, v in spec.items())
    if len(names) == 1:
        return names, [1.0], label
    return names, x, label


class Fluid:
    """Real gas through CoolProp (backend "HEOS" or "PR").

    Example
    -------
    >>> air = Fluid("air")
    >>> st = air.state_PT(101325.0, 293.15)
    """

    def __init__(self, spec, backend: str = "HEOS"):
        if backend not in ("HEOS", "PR"):
            raise ValueError(f"backend must be 'HEOS' or 'PR', got {backend!r}")
        self.spec = spec
        self.backend = backend
        self.components, self.x, self.label = parse_spec(spec)
        self.is_mixture = len(self.components) > 1
        # Impose the gas phase for mixtures (speed) and for PR (it needs it above Tc)
        self.impose_gas = self.is_mixture or backend == "PR"
        try:
            self._st = self._new_state(backend)
        except ValueError as e:
            hint = (" Peng-Robinson has no pseudo-pure air; use gas 'air_mix' (N2/O2/Ar mixture)."
                    if backend == "PR" and "AIR" in [c.upper() for c in self.components] else "")
            raise PropertyError(f"CoolProp cannot build {backend} model for {self.label}: {e}.{hint}") from e
        self.M = self._st.molar_mass()  # kg/mol
        # Specific gas constant of the equation of state itself. Each reference EOS
        # was fitted with the gas constant of its day (e.g. 8.31451 for N2, Span
        # 2000), so using CODATA here would make Z - 1 wrong by ~6e-6 at low pressure.
        self.R = self._st.gas_constant() / self.M  # J/(kg K)
        # Validity window: the tightest limits of all components (THEORY 2.2 rule 3)
        self.Tmin = max(CP.PropsSI("Tmin", c) for c in self.components)
        self.Tmax = min(CP.PropsSI("Tmax", c) for c in self.components)
        self.pmax = min(CP.PropsSI("pmax", c) for c in self.components)
        self.Tc_max = max(CP.PropsSI("Tcrit", c) for c in self.components)
        self.T_guard = self.Tc_max + T_GUARD_MARGIN
        self._free = None  # unimposed HEOS state for phase checks (created on first use)

    # ------------------------------------------------------------------ setup
    def _new_state(self, backend):
        st = CP.AbstractState(backend, "&".join(self.components))
        if self.is_mixture:
            st.set_mole_fractions(self.x)
        return st

    def __repr__(self):
        return f"Fluid({self.label!r}, backend={self.backend!r})"

    # ------------------------------------------------------------ raw calls
    def _check_window(self, T, P=None, where=""):
        if not (self.Tmin <= T <= self.Tmax):
            raise PropertyError(
                f"{where}: T = {T:.2f} K is outside the validity range of the {self.label} "
                f"equation of state ({self.Tmin:.2f}-{self.Tmax:.1f} K). CoolProp would extrapolate "
                f"silently, so compfill stops.")
        if P is not None and not (0.0 < P <= self.pmax):
            raise PropertyError(
                f"{where}: P = {P / 1e5:.4g} bar is outside the validity range of the {self.label} "
                f"equation of state (up to {self.pmax / 1e5:.0f} bar).")

    def _update(self, code, a, b, where=""):
        """One CoolProp call with the phase rules of THEORY 2.2. Returns the state object."""
        st = self._st
        if self.impose_gas:
            st.specify_phase(CP.iphase_gas)  # re-imposed every call: a PR flash can clear it
        try:
            st.update(code, a, b)
            return st
        except ValueError as e:
            first = str(e)
        if "Saturation pressure" in first and "is within" in first:
            # Pure fluid exactly on its saturation line: CoolProp refuses PT there
            raise PhaseError(f"{where}: the state ({a / 1e5:.6g} bar, {b - 273.15:.3f} °C) lies on the "
                             f"saturation line of {self.label}; compfill models single-phase gas only.")
        if self.is_mixture and self.backend == "HEOS":
            # Gas-imposed root failed (cold, dense CO2-rich states): retry this call unimposed
            st.unspecify_phase()
            try:
                st.update(code, a, b)
                return st
            except ValueError as e:
                first += f" | unimposed retry: {e}"
        raise PropertyError(f"{where}: CoolProp {self.backend} failed for {self.label} "
                            f"(inputs {a:.6g}, {b:.6g}): {first}")

    def _read(self, st) -> State:
        P, T, rho = st.p(), st.T(), st.rhomass()
        phase = "unchecked"
        if not self.impose_gas:  # only a free (unimposed) pure-fluid call reports a real phase
            phase = _PHASE_NAMES.get(st.phase(), "unknown")
        return State(P=P, T=T, rho=rho, h=st.hmass(), s=st.smass(), u=st.umass(),
                     cp=st.cpmass(), cv=st.cvmass(), Z=st.compressibility_factor(), phase=phase)

    # ------------------------------------------------------------- states
    def state_PT(self, P, T, where="state_PT") -> State:
        self._check_window(T, P, where)
        st = self._polish_density(self._update(CP.PT_INPUTS, P, T, where), P, T, self.impose_gas)
        # keep the inputs exactly
        return replace(self._read(st), P=P, T=T)

    @staticmethod
    def _polish_density(st, P, T, impose_gas):
        """Refine CoolProp's PT density with Newton steps on P(rho, T) using the direct
        DT call: rho <- rho - (P(rho, T) - P) / (dP/drho)_T.

        Why: near the boundary where the Peng-Robinson cubic changes between one and
        three real roots, CoolProp's PT density is off by up to ~1.6e-5 in pressure
        (found in Phase 2), which puts noise of ~2e-3 K into h and s. Two steps bring
        it to machine precision. HEOS densities are normally already exact; then
        nothing is done.
        """
        # After a PT call CoolProp reports the *input* P, so re-evaluate P(rho, T) directly.
        # DT is a direct evaluation, so imposing the gas phase there only skips CoolProp's slow
        # mixture phase determination (needed after an unimposed fallback call).
        if impose_gas:
            st.specify_phase(CP.iphase_gas)
        st.update(CP.DmassT_INPUTS, st.rhomass(), T)
        for _ in range(3):
            if abs(st.p() / P - 1.0) <= 1e-13:
                break
            rho = st.rhomass() - (st.p() - P) / st.first_partial_deriv(CP.iP, CP.iDmass, CP.iT)
            st.update(CP.DmassT_INPUTS, rho, T)
        return st

    def state_DT(self, rho, T, where="state_DT") -> State:
        self._check_window(T, None, where)
        st = self._read(self._update(CP.DmassT_INPUTS, rho, T, where))
        self._check_window(T, st.P, where)
        return replace(st, rho=rho, T=T)

    def cp0(self, T) -> float:
        """Ideal-gas cp (J/(kg K)) at temperature T; independent of pressure."""
        st = self._update(CP.PT_INPUTS, 1000.0, T, "cp0")
        return st.cp0mass()

    def transport(self, P, T):
        """Viscosity (Pa s) and thermal conductivity (W/(m K)) from HEOS.

        PR has no transport models in CoolProp (RECON section 8), so HEOS is
        always used here, also when PR is the thermodynamic backend.
        """
        st = self._free_state()
        if self.is_mixture:
            st.specify_phase(CP.iphase_gas)
        try:
            st.update(CP.PT_INPUTS, P, T)
            mu, lam = st.viscosity(), st.conductivity()
        except ValueError as e:
            raise PropertyError(f"transport properties failed for {self.label} at "
                                f"{P / 1e5:.4g} bar, {T:.2f} K: {e}") from e
        finally:
            st.unspecify_phase()
        return mu, lam

    # ------------------------------------------------------ inverse solves
    def T_from_Ph(self, P, h, T_guess=300.0, where="T_from_Ph") -> State:
        """State at pressure P with enthalpy h (THEORY 2.3)."""
        return self._solve(lambda T: self.state_PT(P, T, where), "h", h, T_guess, where)

    def T_from_Ps(self, P, s, T_guess=300.0, where="T_from_Ps") -> State:
        """State at pressure P with entropy s (THEORY 2.3)."""
        return self._solve(lambda T: self.state_PT(P, T, where), "s", s, T_guess, where)

    def T_from_rhou(self, rho, u, T_guess=300.0, where="T_from_rhou") -> State:
        """State at density rho with internal energy u (THEORY 2.3)."""
        return self._solve(lambda T: self.state_DT(rho, T, where), "u", u, T_guess, where)

    def _solve(self, state_at, prop, target, T_guess, where) -> State:
        return solve_T(state_at, prop, target, T_guess, self.Tmin, self.Tmax, where)

    # --------------------------------------------------------- phase check
    def _free_state(self):
        if self._free is None:
            self._free = CP.AbstractState("HEOS", "&".join(self.components))
            if self.is_mixture:
                self._free.set_mole_fractions(self.x)
        return self._free

    def check_phase(self, state: State, where="", role="") -> tuple[State, list[str]]:
        """Stop if ``state`` is two-phase or condensed (THEORY 2.4).

        Returns the state with its phase label filled in, and a list of
        warnings (for example "liquid-like" at a compressor suction).
        ``role`` = "suction" makes dense states a warning.
        """
        warnings = []
        if not self.is_mixture and self.backend == "HEOS":
            phase = state.phase if state.phase != "unchecked" else self._free_phase(state)
        elif state.T > self.T_guard:
            phase = "gas (above guard T)"
        else:
            phase = self._free_phase(state)  # unimposed HEOS PT: runs the stability test
        if phase == "twophase":
            raise PhaseError(f"{where}: the state ({_fmt(state)}) is two-phase for {self.label}. "
                             "compfill models single-phase gas only and stops here.")
        if phase == "liquid" and not self.is_mixture:
            raise PhaseError(f"{where}: the state ({_fmt(state)}) is below the critical temperature "
                             f"and above the saturation pressure: {self.label} would have condensed. "
                             "compfill models single-phase gas only and stops here.")
        if phase in ("liquid", "supercritical_liquid"):
            warnings.append(f"{where}: dense, liquid-like state ({_fmt(state)}, phase label "
                            f"'{phase}')" + (". Compressing it is pumping, outside the stage model's "
                                             "intended use." if role == "suction" else "."))
        return replace(state, phase=phase), warnings

    def _free_phase(self, state: State) -> str:
        st = self._free_state()
        st.unspecify_phase()
        try:
            st.update(CP.PT_INPUTS, state.P, state.T)
        except ValueError as e:
            raise PropertyError(f"phase check failed for {self.label} at {_fmt(state)}: {e}") from e
        phase = _PHASE_NAMES.get(st.phase(), "unknown")
        if phase != "twophase" and self.backend == "HEOS" and self.is_mixture:
            # The gas-imposed answer must be the stable one: same density as the free flash
            if abs(st.rhomass() / state.rho - 1.0) > 1e-6:
                raise PropertyError(
                    f"phase check: gas-imposed density {state.rho:.6g} kg/m3 differs from the stable "
                    f"density {st.rhomass():.6g} kg/m3 at {_fmt(state)} for {self.label}.")
        return phase


class IdealGas:
    """Ideal gas with constant cp (THEORY 2.5). Same interface as Fluid.

    P = rho R T,  h = cp T,  u = cv T,  s = cp ln(T/T0) - R ln(P/P0).
    """

    T0 = 298.15     # K, entropy reference (cancels in every difference)
    P0 = 101325.0   # Pa

    def __init__(self, spec, cp=None, T_cp=293.15):
        self.spec = spec
        self.components, self.x, self.label = parse_spec(spec)
        self.backend = "ideal"
        self.is_mixture = len(self.components) > 1
        self._real = Fluid(spec, "HEOS")  # for M, cp0 and the "would HEOS condense?" warning
        self.M = self._real.M
        self.R = self._real.R  # same gas constant as the real-gas EOS, so the low-P limits agree
        self.cp = float(cp) if cp is not None else self._real.cp0(T_cp)
        self.cp_source = "user" if cp is not None else f"CoolProp ideal-gas cp0 at {T_cp:.2f} K"
        self.cv = self.cp - self.R
        self.k = self.cp / self.cv
        self.Tmin, self.Tmax, self.pmax = 1.0, 1e5, math.inf

    def __repr__(self):
        return f"IdealGas({self.label!r}, cp={self.cp:.2f}, k={self.k:.4f})"

    def _state(self, P, T, rho) -> State:
        if not (T > 0 and P > 0):
            raise PropertyError(f"ideal gas needs T > 0 and P > 0 (got P={P}, T={T})")
        s = self.cp * math.log(T / self.T0) - self.R * math.log(P / self.P0)
        return State(P=P, T=T, rho=rho, h=self.cp * T, s=s, u=self.cv * T,
                     cp=self.cp, cv=self.cv, Z=1.0, phase="ideal gas")

    def state_PT(self, P, T, where="") -> State:
        return self._state(P, T, P / (self.R * T))

    def state_DT(self, rho, T, where="") -> State:
        return self._state(rho * self.R * T, T, rho)

    def cp0(self, T) -> float:
        return self.cp

    def transport(self, P, T):
        return self._real.transport(P, T)

    def T_from_Ph(self, P, h, T_guess=None, where="") -> State:
        return self.state_PT(P, h / self.cp, where)

    def T_from_Ps(self, P, s, T_guess=None, where="") -> State:
        T = self.T0 * math.exp((s + self.R * math.log(P / self.P0)) / self.cp)
        return self.state_PT(P, T, where)

    def T_from_rhou(self, rho, u, T_guess=None, where="") -> State:
        return self.state_DT(rho, u / self.cv, where)

    def check_phase(self, state: State, where="", role="") -> tuple[State, list[str]]:
        """Ideal gas never condenses, but warn if the real gas (HEOS) would (THEORY 2.4)."""
        warnings = []
        if self._real.Tmin <= state.T <= self._real.Tmax and state.P <= self._real.pmax:
            try:
                real = self._real.state_PT(state.P, state.T, where)
                self._real.check_phase(real, where, role)
            except PhaseError as e:
                warnings.append(f"ideal-gas mode hides condensation: {e}")
            except PropertyError:
                pass
        return state, warnings


def make_fluid(spec, backend="HEOS", **ideal_kwargs):
    """Fluid for "HEOS"/"PR", IdealGas for "ideal"."""
    if backend == "ideal":
        return IdealGas(spec, **ideal_kwargs)
    return Fluid(spec, backend)


# ---------------------------------------------------------------- helpers
def solve_T(state_at, prop, target, T_guess, Tmin, Tmax, where="") -> State:
    """Find T with state_at(T).<prop> == target; prop is 'h', 's' or 'u'.

    The property rises with T (cp > 0 at fixed P, cv > 0 at fixed rho), so the
    root is unique in one phase. The bracket starts at T_guess +/- 5 % and is
    widened only on the side where the root must be, then Brent's method
    finishes. A temperature-equivalent residual check catches wrong answers
    (relative residuals would depend on the arbitrary zero of h, s and u).
    """
    def f(T):
        return getattr(state_at(T), prop) - target

    def f_toward(T_try, T_ok):
        """Evaluate f at T_try; if that trial state is invalid (a spurious root at a
        cold, dense state, or outside the validity range), step back geometrically
        toward the last good temperature T_ok. Returns (T, f(T))."""
        last_err = None
        for _ in range(40):
            try:
                return T_try, f(T_try)
            except PropertyError as e:
                last_err = e
                T_try = math.sqrt(T_try * T_ok)
                if abs(T_try / T_ok - 1.0) < 1e-6:
                    break
        raise PropertyError(f"{where}: no valid state found while bracketing {prop} = {target:.6g} "
                            f"near T = {T_ok:.2f} K; last error: {last_err}")

    lo_lim, hi_lim = Tmin * (1 + 1e-9), Tmax
    g = min(max(T_guess if T_guess else 300.0, lo_lim), hi_lim)
    g = _first_valid(f, g, lo_lim, hi_lim, where)  # a poor guess may itself be an invalid state
    a, fa = f_toward(max(g / 1.05, lo_lim), g)
    b, fb = f_toward(min(g * 1.05, hi_lim), g)
    step = 1.05
    for _ in range(200):
        if fa <= 0.0 <= fb:
            break
        step = min(step * 1.25, 2.0)
        if fa > 0:  # property already too high at the low end: root is colder
            if a <= lo_lim:
                raise PropertyError(f"{where}: no temperature above {Tmin:.2f} K gives {prop} = "
                                    f"{target:.6g} (bracket hit the validity limit)")
            b, fb = a, fa
            a, fa = f_toward(max(a / step, lo_lim), a)
        else:       # property too low at the high end: root is hotter
            if b >= hi_lim:
                raise PropertyError(f"{where}: no temperature below {Tmax:.1f} K gives {prop} = "
                                    f"{target:.6g} (bracket hit the validity limit)")
            a, fa = b, fb
            b, fb = f_toward(min(b * step, hi_lim), b)
    else:
        raise PropertyError(f"{where}: could not bracket {prop} = {target:.6g}")
    T = brentq(f, a, b, xtol=SOLVE_XTOL, rtol=1e-15, maxiter=200)
    st = state_at(T)
    # Temperature-equivalent residual: dh/cp, T ds/cp, du/cv
    res = getattr(st, prop) - target
    res_K = abs(res) / st.cp if prop == "h" else abs(res) * T / st.cp if prop == "s" else abs(res) / st.cv
    if not res_K < RESIDUAL_TOL_K:
        raise PropertyError(f"{where}: solve for {prop} = {target:.6g} ended with a residual of "
                            f"{res_K:.3g} K-equivalent (limit {RESIDUAL_TOL_K} K)")
    return st


def _first_valid(f, g, lo, hi, where):
    """Nearest temperature to g (searching up and down alternately, x1.1 steps)
    where f can be evaluated. Used when the initial guess is an invalid state."""
    try:
        f(g)
        return g
    except PropertyError as e:
        err = e
    for k in range(1, 40):
        for T in (g * 1.1 ** k, g / 1.1 ** k):
            if lo <= T <= hi:
                try:
                    f(T)
                    return T
                except PropertyError as e:
                    err = e
    raise PropertyError(f"{where}: no valid state anywhere near the guess {g:.2f} K; last error: {err}")


def _fmt(st: State) -> str:
    return f"{st.P / 1e5:.5g} bar, {st.T - 273.15:.2f} °C"


_PHASE_NAMES = {getattr(CP, k): k.replace("iphase_", "") for k in dir(CP) if k.startswith("iphase_")}
