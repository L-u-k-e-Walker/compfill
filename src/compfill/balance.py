"""Energy and mass balance of a fill run, and Sankey flows (THEORY.md section 8).

System: compressor + coolers + tank gas + tank wall, from the suction flange.
Over the whole run (fill + settle):

    E_elec + H_suction + Q_aw = dU_gas + dU_wall + Q_ic + Q_ac + Q_loss

    H_suction = integral of m_dot h_suction dt  (mode B / T: the entering enthalpy H_in)
    dU_gas    = U_end - U_0
    dU_wall   = m_w c_w (T_w,end - T_w,0)
    Q_aw      = heat from ambient into the wall (negative when the wall loses heat)

The closure checks bookkeeping (the code does what the equations say), not
whether the model describes a real machine.
"""
from __future__ import annotations


def close(res) -> dict:
    case, tot = res.case, res.totals
    C_w = case.tank.heat_capacity
    dU_gas = tot["U"] - res.U0
    dU_wall = C_w * (tot["Tw"] - res.Tw0)
    lhs = tot["E_elec"] + tot["H_suction"] + tot["Q_aw"]
    rhs = dU_gas + dU_wall + tot["Q_ic"] + tot["Q_ac"] + tot["Q_loss"]
    m_end = tot["m"]
    end = res.end_settle or res.end_fill
    if tot["E_elec"] > 0:
        scale, scale_name = tot["E_elec"], "electric energy"
    else:
        # No electric input (mode B / T): a reference-independent energy scale of the fill
        flow_work = tot["m_in"] * end.P / end.rho
        scale = abs(dU_gas - tot["H_in"]) + abs(dU_wall) + abs(tot["Q_aw"]) + flow_work
        scale_name = "|dU_gas - H_in| + |dU_wall| + |Q_aw| + m_in P_end/rho_end"
    u_eos = case.fluid.state_DT(end.rho, end.T, "balance check").u
    return dict(
        lhs_J=lhs, rhs_J=rhs, residual=(lhs - rhs) / scale, scale_J=scale, scale_name=scale_name,
        mass_residual=(m_end - res.m0 - tot["m_in"]) / tot["m_in"],
        U_eos_residual=(tot["U"] - m_end * u_eos) / scale,
        dU_gas_J=dU_gas, dU_wall_J=dU_wall,
        stored_vs_suction_J=dU_gas - tot["H_suction"],  # reference-independent (THEORY 8)
    )


def sankey_flows(res, totals=None) -> list[tuple[str, float, str]]:
    """Where the electric energy went, as positive flows (label, J, 'in'|'out').

    From the balance:  E_elec = Q_loss + Q_ic + Q_ac - Q_aw + dU_wall + S,
    with S = dU_gas - H_suction (stored energy relative to the suction state).
    S is usually negative: the incoming gas brought flow work (P v) and, for a
    real gas at high pressure, the molecular attraction lowers its energy; both
    end up as extra heat rejected. A negative S is drawn as an input.
    """
    tot = totals or res.totals
    C_w = res.case.tank.heat_capacity
    dU_wall = C_w * (tot["Tw"] - res.Tw0)
    S = (tot["U"] - res.U0) - tot["H_suction"]
    flows = [("electric input", tot["E_elec"], "in"),
             ("motor & mechanical losses", tot["Q_loss"], "out"),
             ("intercoolers", tot["Q_ic"], "out"),
             ("aftercooler", tot["Q_ac"], "out")]
    for label, value in [("to ambient via tank wall", -tot["Q_aw"]), ("left in tank wall", dU_wall),
                         ("stored in gas (vs suction state)", S)]:
        if value >= 0:
            flows.append((label, value, "out"))
        else:
            alt = {"to ambient via tank wall": "from ambient via tank wall",
                   "left in tank wall": "released by tank wall",
                   "stored in gas (vs suction state)": "released by the gas (flow work + real-gas)"}[label]
            flows.append((alt, -value, "in"))
    return [f for f in flows if f[1] > 0]
