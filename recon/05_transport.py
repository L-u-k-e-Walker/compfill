"""Recon 05: are viscosity and thermal conductivity available (needed for the
optional Woodfield 2007 heat transfer correlation)? HEOS and PR, pure and mixtures."""
import CoolProp.CoolProp as CP

CASES = [("HEOS", "Air", None), ("HEOS", "Nitrogen", None), ("HEOS", "Hydrogen", None),
         ("HEOS", "Helium", None), ("HEOS", "CarbonDioxide", None), ("HEOS", "Methane", None),
         ("HEOS", "Nitrogen&Oxygen&Argon", [0.7812, 0.2096, 0.0092]),
         ("HEOS", "CarbonDioxide&Nitrogen", [0.9, 0.1]), ("HEOS", "Nitrogen&Hydrogen", [0.5, 0.5]),
         ("HEOS", "Methane&Hydrogen", [0.9, 0.1]), ("PR", "Nitrogen&Oxygen&Argon", [0.7812, 0.2096, 0.0092]),
         ("PR", "Nitrogen", None)]
for be, fl, x in CASES:
    st = CP.AbstractState(be, fl)
    if x:
        st.set_mole_fractions(x)
    if x or be == "PR":
        st.specify_phase(CP.iphase_gas)
    out = []
    for P in [1e5, 200e5]:
        r = []
        try:
            st.update(CP.PT_INPUTS, P, 300.0)
        except ValueError:  # gas-imposed root failed (dense state): fall back to the unimposed flash
            st.unspecify_phase()
            st.update(CP.PT_INPUTS, P, 300.0)
            r.append("(fallback: unimposed)")
            if x or be == "PR":
                st.specify_phase(CP.iphase_gas)
        for name, fn in [("mu", st.viscosity), ("k", st.conductivity)]:
            try:
                r.append(f"{name}={fn():.4e}")
            except ValueError as e:
                r.append(f"{name}=ERR({str(e)[:45]})")
        out.append(f"P={P/1e5:.0f} bar " + " ".join(r))
    print(f"{be:4s} {fl:24s} " + " | ".join(out))
