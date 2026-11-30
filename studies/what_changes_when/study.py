"""What changes when: one knob at a time, up and down from a base case.

For every knob the expected direction of change of each output is written down
BEFORE running (field `pred`). The run then measures the real direction. If a
prediction turns out wrong, it stays in the table as it was, and the knob gets a
`revised` prediction plus a `lesson` explaining the physics; the test
(tests/test_what_changes_when.py) checks the measured directions against the
revised predictions, and the table shows both.

Base case: air (CoolProp HEOS), compressor fill (mode A) from 1 atm, 20 C at 300 SLPM,
7 stages, isentropic efficiency 0.75, into a 50 L tank with a 60 kg steel wall,
1 atm -> 242.33 bar (3,500 psig) end-of-fill, then the settle phase. This is the
Gate 2 fill (studies/gate2_air_fill) with the stage count fixed at 7, so that only the
knob being studied changes. Rows that study the automatic stage count use a base with
stages: auto (which also picks 7 here).

Run:  conda run -n fill python studies/what_changes_when/study.py
Writes results.csv and table.md next to this file and refreshes the table in
docs/WHAT_CHANGES_WHEN.md. Exit code 1 if any measured direction disagrees with the
(revised) prediction.
"""
from __future__ import annotations

import copy
import math
import multiprocessing
import sys
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path

import pandas as pd

from compfill import case as case_mod
from compfill import runner

HERE = Path(__file__).resolve().parent
DOC = HERE.parents[1] / "docs" / "WHAT_CHANGES_WHEN.md"

BASE = {
    "name": "what-changes-when base",
    "gas": "air", "backend": "HEOS", "reference": "CGA_US", "mode": "A",
    "compressor": {"suction_pressure": "1 atm", "suction_temperature": "20 C", "flow": "300 SLPM",
                   "stages": 7, "efficiency": 0.75, "efficiency_type": "isentropic",
                   "eta_mech": 0.95, "eta_motor": 0.92, "intercooler_outlet": "30 C",
                   "aftercooler_outlet": "30 C", "cooler_pressure_drop": 0.01,
                   "discharge_limit": "150 C", "max_ratio": 4.0},
    "tank": {"volume": "50 L", "L_over_D": 3,
             "wall": [{"material": "steel_CrMo", "mass": "60 kg", "cp": 469.0, "mass_source": "assumed"}],
             "initial_pressure": "1 atm", "initial_temperature": "20 C"},
    "heat_transfer": {"h_in_fill": 500.0, "h_in_settle": 250.0, "h_out": 4.5},
    "ambient_temperature": "20 C",
    "fill": {"target_pressure": "242.33 bar", "target_is": "end_of_fill", "settle": True,
             "settle_max": "48 h", "rtol": 1e-7, "n_out": 60},
}
AUTO = {"compressor.stages": "auto"}   # edits that turn BASE into the auto-stage base

# outputs: key -> (column heading, unit, kind) ; kind "rel" compares relative change,
# "abs" compares the change in kelvin (temperatures)
OUTPUTS = {
    "t_fill": ("fill time", "min", "rel"),
    "e_spec": ("specific electric energy", "kWh/kg", "rel"),
    "T_d": ("hottest stage discharge", "°C", "abs"),
    "T_g": ("peak tank gas temperature", "°C", "abs"),
    "P_set": ("settled pressure", "bar", "rel"),
    "m": ("final gas mass", "kg", "rel"),
    "t_settle": ("settle time", "h", "rel"),
}
TOL_REL = 1e-3     # |relative change| below 0.1 % counts as "no change" (0)
TOL_ABS = 0.05     # K, the same for temperatures

# --------------------------------------------------------------------- knobs
UP, DOWN, ALT = "up", "down", "alt"


@dataclass
class Knob:
    key: str                      # short id
    label: str                    # what is changed
    variants: dict                # "up"/"down"/"alt" -> {path: value}
    shown: dict                   # "base"/"up"/"down"/"alt" -> text for the table
    pred: dict                    # variant -> {output: "+", "-", "0" or "?"}; "?" = no prediction
    why: str                      # the physics behind the prediction, in plain words
    auto: bool = False            # compare against the auto-stage base
    revised: dict = field(default_factory=dict)   # variant -> {output: dir} after a wrong prediction
    lesson: str = ""              # why the original prediction was wrong

    def expected(self, variant):
        p = dict(self.pred[variant])
        p.update(self.revised.get(variant, {}))
        return p


def opp(p):
    """The opposite prediction (for the 'down' step of a monotonic knob)."""
    return {k: {"+": "-", "-": "+"}.get(v, v) for k, v in p.items()}


WORK_LESSON = (
    "I expected a hotter tank to cost more work per kilogram, because a hotter tank reaches each "
    "pressure with fewer kilograms. The run showed the opposite. What sets the work per kilogram is "
    "the shape of the pressure path: at what fraction of the final pressure each kilogram goes in. "
    "Every fill starts at 20 °C and ends at the same 242 bar; a tank that ends hotter has risen "
    "further in temperature during the fill, so its early kilograms went in at a smaller fraction of "
    "the final pressure. Averaged over the added mass, P/P_end is 0.462 with a 30 kg wall, 0.464 in "
    "the base and 0.469 with a 120 kg wall, in the same order as the work per kilogram (0.1806, "
    "0.1812, 0.1819 kWh/kg). The effects are a few tenths of a percent.")

TANK0 = dict(t_fill="0", T_g="0", P_set="0", m="0", t_settle="0")   # tank side untouched

KNOBS = [
    Knob("flow", "compressor flow",
         {UP: {"compressor.flow": "450 SLPM"}, DOWN: {"compressor.flow": "200 SLPM"}},
         {"base": "300 SLPM", UP: "450 SLPM", DOWN: "200 SLPM"},
         {UP: (p := dict(t_fill="-", e_spec="+", T_d="0", T_g="+", P_set="-", m="-", t_settle="+")),
          DOWN: opp(p)},
         "Faster filling leaves less time for the gas to hand its heat to the wall, so the gas ends "
         "hotter. Hot gas reaches the target pressure with fewer kilograms, so the tank holds less "
         "and settles lower. The hottest discharge depends only on the stage ratios at the end "
         "pressure, so it does not move. The work per kilogram barely moves (below 0.1 %): see the "
         "lesson on work per kilogram below.",
         revised={UP: {"e_spec": "0"}, DOWN: {"e_spec": "0"}},
         lesson=WORK_LESSON + " With a faster fill the gas is hotter early and late, so the shape "
         "hardly changes and the change stays below 0.1 %."),
    Knob("P_suction", "suction pressure",
         {UP: {"compressor.suction_pressure": "1.5 bar"}, DOWN: {"compressor.suction_pressure": "0.8 bar"}},
         {"base": "1 atm", UP: "1.5 bar", DOWN: "0.8 bar"},
         {UP: (p := dict(e_spec="-", T_d="-", **TANK0)), DOWN: opp(p)},
         "A higher suction pressure means a smaller overall pressure ratio, so each of the 7 stages "
         "has a smaller ratio: less work and cooler discharges. The flow is set in standard litres, "
         "which is a fixed mass flow, and the gas leaves the aftercooler at 30 °C whatever the "
         "suction pressure, so the tank sees the same gas. (Strictly: with 1.5 bar suction the tank "
         "starts below the suction pressure, so for the first moments the compressor idles and gas "
         "flows straight through at 20 °C (THEORY 4.1). The effect on the tank is about 0.002 %.)"),
    Knob("T_suction", "suction temperature",
         {UP: {"compressor.suction_temperature": "40 C"}, DOWN: {"compressor.suction_temperature": "10 C"}},
         {"base": "20 C", UP: "40 C", DOWN: "10 C"},
         {UP: dict(e_spec="+", T_d="+", **TANK0), DOWN: dict(e_spec="-", T_d="0", **TANK0)},
         "Only stage 1 breathes the inlet gas; stages 2 to 7 take gas from the intercoolers at 30 °C. "
         "Work per kilogram scales with the absolute suction temperature, so stage 1 costs more when "
         "the inlet is warmer. At 40 °C stage 1 becomes the hottest stage. At 10 °C it gets cooler, but "
         "it was not the hottest stage to begin with (the others start from 30 °C), so the hottest "
         "discharge does not change."),
    Knob("N", "number of stages",
         {UP: {"compressor.stages": 8}, DOWN: {"compressor.stages": 6}},
         {"base": "7", UP: "8", DOWN: "6"},
         {UP: (p := dict(e_spec="-", T_d="-", **TANK0)), DOWN: opp(p)},
         "More stages means a smaller ratio per stage and more intercooling in between: the process "
         "gets closer to the isothermal ideal, so less work and cooler discharges. The tank side is "
         "unchanged because the gas still leaves the aftercooler at 30 °C."),
    Knob("eta", "isentropic efficiency",
         {UP: {"compressor.efficiency": 0.85}, DOWN: {"compressor.efficiency": 0.65}},
         {"base": "0.75", UP: "0.85", DOWN: "0.65"},
         {UP: (p := dict(e_spec="-", T_d="-", **TANK0)), DOWN: opp(p)},
         "Efficiency is the ideal (isentropic) work divided by the actual work. The extra work of an "
         "inefficient stage ends up as heat in the gas, so a better stage needs less work and "
         "discharges cooler gas."),
    Knob("eta_type", "efficiency type",
         {ALT: {"compressor.efficiency_type": "polytropic"}},
         {"base": "isentropic 0.75", ALT: "polytropic 0.75"},
         {ALT: dict(e_spec="+", T_d="+", **TANK0)},
         "A polytropic efficiency describes each tiny step of the compression. Over a whole stage the "
         "small losses heat the gas, and hotter gas is harder to compress further, so the same number "
         "as a polytropic efficiency means a lower isentropic efficiency (THEORY 4.2)."),
    Knob("eta_mech", "mechanical efficiency",
         {UP: {"compressor.eta_mech": 0.98}, DOWN: {"compressor.eta_mech": 0.90}},
         {"base": "0.95", UP: "0.98", DOWN: "0.90"},
         {UP: (p := dict(e_spec="-", T_d="0", **TANK0)), DOWN: opp(p)},
         "Mechanical losses (friction in bearings and seals) sit between the motor and the gas. They "
         "raise the electricity needed but do not touch the gas, so temperatures do not change."),
    Knob("eta_motor", "motor efficiency",
         {UP: {"compressor.eta_motor": 0.96}, DOWN: {"compressor.eta_motor": 0.88}},
         {"base": "0.92", UP: "0.96", DOWN: "0.88"},
         {UP: (p := dict(e_spec="-", T_d="0", **TANK0)), DOWN: opp(p)},
         "Same as mechanical efficiency: electric losses in the motor, outside the gas."),
    Knob("T_ic", "intercooler outlet temperature",
         {UP: {"compressor.intercooler_outlet": "40 C"}, DOWN: {"compressor.intercooler_outlet": "20 C"}},
         {"base": "30 C", UP: "40 C", DOWN: "20 C"},
         {UP: (p := dict(e_spec="+", T_d="+", **TANK0)), DOWN: opp(p)},
         "Warmer intercooler outlets mean warmer suction for stages 2 to 7. Work per kilogram and "
         "discharge temperature both scale with the absolute suction temperature."),
    Knob("T_ac", "aftercooler outlet temperature",
         {UP: {"compressor.aftercooler_outlet": "40 C"}, DOWN: {"compressor.aftercooler_outlet": "20 C"}},
         {"base": "30 C", UP: "40 C", DOWN: "20 C"},
         {UP: (p := dict(t_fill="-", e_spec="+", T_d="0", T_g="+", P_set="-", m="-", t_settle="+")),
          DOWN: opp(p)},
         "The aftercooler sets the temperature of the gas entering the tank. Warmer gas in means a "
         "warmer tank, which reaches the target pressure with fewer kilograms (shorter fill, less "
         "gas, lower settled pressure). The stages themselves are unaffected; the work per kilogram "
         "falls slightly because the tank warms more over the fill (see the lesson on work per "
         "kilogram).",
         revised={UP: {"e_spec": "-"}, DOWN: {"e_spec": "+"}},
         lesson=WORK_LESSON),
    Knob("f_drop", "cooler pressure drop",
         {UP: {"compressor.cooler_pressure_drop": 0.03}, DOWN: {"compressor.cooler_pressure_drop": 0.0}},
         {"base": "1 %", UP: "3 %", DOWN: "0"},
         {UP: (p := dict(e_spec="+", T_d="+", **TANK0)), DOWN: opp(p)},
         "Pressure lost in each cooler has to be made up by the stages, so the ratio per stage is a "
         "little higher: a little more work and slightly hotter discharges."),
    Knob("T_lim", "discharge temperature limit (stages: auto)",
         {UP: {"compressor.discharge_limit": "200 C"}, DOWN: {"compressor.discharge_limit": "120 C"}},
         {"base": "150 C (auto: 7 stages)", UP: "200 C", DOWN: "120 C"},
         {UP: (p := dict(e_spec="+", T_d="+", **TANK0)), DOWN: opp(p)},
         "In auto mode the tool picks the fewest stages that keep every discharge under the limit. A "
         "looser limit allows fewer stages, each with a bigger ratio: more work, hotter discharges. "
         "This is a step function: the stage count only changes when the limit crosses a threshold.",
         auto=True),
    Knob("r_max", "maximum ratio per stage (stages: auto)",
         {UP: {"compressor.max_ratio": 6.0}, DOWN: {"compressor.max_ratio": 3.0}},
         {"base": "4 (auto: 7 stages)", UP: "6", DOWN: "3"},
         {UP: dict(e_spec="0", T_d="0", **TANK0), DOWN: dict(e_spec="0", T_d="0", **TANK0)},
         "Auto mode honours both the temperature limit and the maximum ratio. For air to 242 bar the "
         "150 °C limit already forces 7 stages (ratio about 2.2), far below a maximum ratio of 3, 4 or "
         "6, so changing the maximum ratio does nothing here. It matters for gases or limits where the "
         "temperature limit is loose.", auto=True),
    Knob("V", "tank volume (same wall)",
         {UP: {"tank.volume": "75 L"}, DOWN: {"tank.volume": "35 L"}},
         {"base": "50 L", UP: "75 L", DOWN: "35 L"},
         {UP: (p := dict(t_fill="+", e_spec="+", T_d="0", T_g="+", P_set="-", m="+", t_settle="+")),
          DOWN: opp(p)},
         "A bigger tank at the same flow takes longer to fill and holds more gas. The wall (60 kg) is "
         "kept, so each kilogram of gas has less wall to warm up and the gas runs hotter, which lowers "
         "the settled pressure and (see the lesson on work per kilogram) slightly lowers the work per "
         "kilogram. The settle is shorter: the tank's surface area grows with its volume (the area "
         "follows from V and L/D), while the heat to be stored barely grows because the 60 kg wall "
         "holds most of it.",
         revised={UP: {"e_spec": "-", "t_settle": "-"}, DOWN: {"e_spec": "+", "t_settle": "+"}},
         lesson=WORK_LESSON + " Settle time: I expected more gas per square metre of wall to cool "
         "more slowly. But the area for heat loss grows with the volume (75 L has 31 % more area than "
         "50 L) while the heat capacity of gas plus wall grows only 11 %, because the fixed 60 kg wall "
         "dominates it. The cooling time constant (heat capacity / (h × area)) gets shorter."),
    Knob("P0", "initial tank pressure",
         {UP: {"tank.initial_pressure": "50 bar"}, DOWN: {"tank.initial_pressure": "0.1 bar"}},
         {"base": "1 atm", UP: "50 bar", DOWN: "0.1 bar"},
         {UP: (p := dict(t_fill="-", e_spec="+", T_d="0", T_g="-", P_set="+", m="+", t_settle="-")),
          DOWN: opp(p)},
         "Gas already in the tank is a cushion: the incoming gas compresses it, but there is less "
         "incoming gas to push and do work on, so the tank heats less (the classic result: an "
         "evacuated tank gets hottest). Less heating means more gas at the end. Every kilogram added "
         "goes into a tank that is already at higher pressure, so the work per kilogram added rises. "
         "Going down from 1 atm to 0.1 bar removes almost no cushion, so the gas mass, settled pressure "
         "and settle time change by less than 0.1 %.",
         revised={DOWN: {"P_set": "0", "m": "0", "t_settle": "0"}},
         lesson="Going down to 0.1 bar, I predicted small but visible opposite changes. The gas mass "
         "and settled pressure do move the expected way (-0.03 %), but 0.9 bar of cushion is too small "
         "to clear the 0.1 % threshold."),
    Knob("T0", "initial tank and wall temperature",
         {UP: {"tank.initial_temperature": "35 C"}, DOWN: {"tank.initial_temperature": "5 C"}},
         {"base": "20 C", UP: "35 C", DOWN: "5 C"},
         {UP: (p := dict(t_fill="-", e_spec="+", T_d="0", T_g="+", P_set="-", m="-", t_settle="+")),
          DOWN: opp(p)},
         "The wall starts at the initial gas temperature unless told otherwise. A warm tank and wall "
         "absorb less of the compression heat, so the gas ends hotter: less gas at the target pressure "
         "and a lower settled pressure."),
    Knob("wall_mass", "wall mass",
         {UP: {"tank.wall.0.mass": "120 kg"}, DOWN: {"tank.wall.0.mass": "30 kg"}},
         {"base": "60 kg", UP: "120 kg", DOWN: "30 kg"},
         {UP: (p := dict(t_fill="+", e_spec="-", T_d="0", T_g="-", P_set="+", m="+", t_settle="+")),
          DOWN: opp(p)},
         "The wall is a heat sponge. A heavier wall soaks up more of the heat of compression, so the "
         "gas stays cooler and more of it fits at the target pressure. A heavier wall also stores "
         "more heat and takes longer to return to ambient. The work per kilogram rises slightly (see "
         "the lesson on work per kilogram).",
         revised={UP: {"e_spec": "+"}, DOWN: {"e_spec": "-"}},
         lesson=WORK_LESSON),
    Knob("wall_cp", "wall specific heat",
         {UP: {"tank.wall.0.cp": 900.0}, DOWN: {"tank.wall.0.cp": 300.0}},
         {"base": "469 J/(kg K)", UP: "900", DOWN: "300"},
         {UP: (p := dict(t_fill="+", e_spec="-", T_d="0", T_g="-", P_set="+", m="+", t_settle="+")),
          DOWN: opp(p)},
         "Only the product mass × specific heat (the wall's heat capacity) enters the model, so this "
         "behaves exactly like the wall mass.",
         revised={UP: {"e_spec": "+"}, DOWN: {"e_spec": "-"}},
         lesson=WORK_LESSON),
    Knob("h_in_fill", "inner heat transfer coefficient during the fill",
         {UP: {"heat_transfer.h_in_fill": 1000.0}, DOWN: {"heat_transfer.h_in_fill": 250.0}},
         {"base": "500 W/(m² K)", UP: "1000", DOWN: "250"},
         {UP: (p := dict(t_fill="+", e_spec="-", T_d="0", T_g="-", P_set="+", m="+", t_settle="?")),
          DOWN: opp(p)},
         "A higher inner coefficient moves heat from the gas into the wall faster: cooler gas, more "
         "gas at the target pressure. No prediction for the settle time: the gas starts the settle "
         "cooler but the wall starts it hotter, and the slow step is the wall losing heat to the air. "
         "The work per kilogram changes by less than 0.1 %.",
         revised={UP: {"e_spec": "0"}, DOWN: {"e_spec": "0"}},
         lesson="I predicted the work per kilogram would follow the gas temperature. It moves by only "
         "-0.01 % (doubling) and +0.02 % (halving): at 500 W/(m² K) the gas already sits close to the "
         "wall temperature all through the fill, so the coefficient hardly changes the pressure path "
         "(the peak gas temperature moves by 0.4 K). Changes this small have no meaningful direction."),
    Knob("h_in_settle", "inner heat transfer coefficient after the fill",
         {UP: {"heat_transfer.h_in_settle": 500.0}, DOWN: {"heat_transfer.h_in_settle": 125.0}},
         {"base": "250 W/(m² K)", UP: "500", DOWN: "125"},
         {UP: (p := dict(t_fill="0", e_spec="0", T_d="0", T_g="0", P_set="0", m="0", t_settle="-")),
          DOWN: opp(p)},
         "This coefficient only acts after the fill, so the fill is untouched. The settled pressure is "
         "the pressure once the gas is back at ambient, which depends only on the mass, so it does not "
         "move either. Only the time to get there changes, and only a little: the slow step is the "
         "outside of the wall losing heat to still air (4.5 W/(m² K)), not the gas warming the wall.",
         revised={UP: {"t_settle": "0"}},
         lesson="I predicted a shorter settle with a doubled inside coefficient. It is shorter, but "
         "only by 0.08 %, below the 0.1 % threshold: the outside coefficient is about 50 times smaller "
         "and controls the settle (halving the inside coefficient does lengthen it by 0.17 %)."),
    Knob("h_out", "outer heat transfer coefficient",
         {UP: {"heat_transfer.h_out": 9.0}, DOWN: {"heat_transfer.h_out": 2.25}},
         {"base": "4.5 W/(m² K)", UP: "9", DOWN: "2.25"},
         {UP: (p := dict(t_fill="+", e_spec="-", T_d="0", T_g="-", P_set="+", m="+", t_settle="-")),
          DOWN: opp(p)},
         "The outside of the tank loses heat to still air slowly. Doubling that helps a little during "
         "the fill (slightly cooler gas, slightly more gas) and a lot during the settle, where it is "
         "the bottleneck. The work per kilogram rises slightly with more cooling (see the lesson on "
         "work per kilogram).",
         revised={UP: {"e_spec": "+"}, DOWN: {"e_spec": "0"}},
         lesson=WORK_LESSON + " Halving the outside coefficient moves the work per kilogram by only "
         "-0.08 %, under the 0.1 % threshold."),
    Knob("T_amb", "ambient temperature (tank starts at 20 C)",
         {UP: {"ambient_temperature": "30 C"}, DOWN: {"ambient_temperature": "10 C"}},
         {"base": "20 C", UP: "30 C", DOWN: "10 C"},
         {UP: (p := dict(t_fill="-", e_spec="+", T_d="0", T_g="+", P_set="+", m="-", t_settle="-")),
          DOWN: opp(p)},
         "The suction, intercoolers and starting tank temperature are fixed, so ambient only acts "
         "through the wall's loss to the air. Warmer air takes less heat out, so the gas runs a little "
         "hotter and the tank holds a little less. But the settled pressure is the pressure at ambient, "
         "and 10 K warmer ambient raises it by about 3 %, which outweighs the smaller mass. The gas has "
         "less far to cool, so the settle is shorter. The work per kilogram changes by less than 0.1 %.",
         revised={UP: {"e_spec": "0"}, DOWN: {"e_spec": "0"}},
         lesson="I predicted a small rise in work per kilogram with warmer air (hotter tank). By the "
         "lesson on work per kilogram it actually falls slightly, but only by 0.05 %, under the "
         "threshold."),
    Knob("P_target", "target pressure",
         {UP: {"fill.target_pressure": "300 bar"}, DOWN: {"fill.target_pressure": "200 bar"}},
         {"base": "242.33 bar", UP: "300 bar", DOWN: "200 bar"},
         {UP: (p := dict(t_fill="+", e_spec="+", T_d="+", T_g="+", P_set="+", m="+", t_settle="+")),
          DOWN: opp(p)},
         "A higher target means more gas, a longer fill, bigger stage ratios (with 7 stages fixed), so "
         "hotter discharges and more work per kilogram, and more compression heating in the tank."),
    Knob("gas", "gas",
         {ALT: {"gas": "Ar"}},
         {"base": "air", ALT: "argon"},
         {ALT: dict(t_fill="-", e_spec="-", T_d="+", T_g="+", P_set="-", m="+", t_settle="+")},
         "Argon is monatomic: its heat capacity ratio k is 1.67 against 1.40 for air, so compression "
         "heats it much more (an ideal adiabatic fill ends at k × T_in): much hotter discharges. The "
         "tank gets only a little hotter (+3 K), because the steel wall takes most of the heat. 300 "
         "SLPM is about the same number of molecules per second for both gases. At 242 bar argon is "
         "much closer to an ideal gas than air (Z = 0.99 against 1.08 at 50 °C), so more molecules "
         "fit before the target pressure: the fill is longer. Argon atoms are 1.38 times heavier, so "
         "the tank holds far more kilograms, and the work per kilogram is lower (work per molecule is "
         "higher, but each kilogram has fewer molecules). Argon also stores less heat per kilogram "
         "(cv about 340 against 760 J/(kg K) in the full tank), so the settle is shorter.",
         revised={ALT: {"t_fill": "+", "t_settle": "-"}},
         lesson="I predicted a shorter fill because argon heats more. Two things beat that: the steel "
         "wall keeps the tank only 3 K hotter, and argon at 242 bar is nearly ideal (Z = 0.99) while "
         "air is not (Z = 1.08), so about 7 % more molecules fit. I also expected a longer settle from "
         "the hotter tank, but the heat capacity of the argon in the tank is about a third smaller than "
         "air's, so it cools faster."),
    Knob("backend_PR", "property model",
         {ALT: {"backend": "PR", "gas": "air_mix"}},
         {"base": "HEOS", ALT: "Peng-Robinson (air as N2/O2/Ar mixture)"},
         {ALT: dict(t_fill="+", e_spec="?", T_d="?", T_g="?", P_set="?", m="+", t_settle="?")},
         "Peng-Robinson is a simpler equation of state. At Gate 2 it put about 2.7 % more air in the "
         "same tank at the same pressure, so the fill should take longer. CoolProp's Peng-Robinson has "
         "no pseudo-pure air, so this row also switches to air as a N2/O2/Ar mixture. No prediction "
         "for the rest; the table shows how far the models disagree."),
    Knob("backend_ideal", "property model",
         {ALT: {"backend": "ideal"}},
         {"base": "HEOS", ALT: "ideal gas"},
         {ALT: dict(t_fill="+", e_spec="?", T_d="?", T_g="?", P_set="?", m="+", t_settle="?")},
         "Real air at 242 bar is harder to squeeze than an ideal gas (Z ≈ 1.08 at the end of the "
         "fill), so the ideal-gas model should put more gas in the tank and take longer. No prediction "
         "for the rest; the table shows the size of real-gas effects."),
    Knob("mode_B", "fill mode",
         {ALT: {"mode": "B", "reservoir": {"pressure": "300 bar", "temperature": "20 C", "flow": "@base_mass_flow"}}},
         {"base": "compressor (A)", ALT: "300 bar, 20 °C reservoir, same mass flow (B)"},
         {ALT: dict(t_fill="+", e_spec="?", T_d="?", T_g="-", P_set="+", m="+", t_settle="-")},
         "Without a compressor there is no work and no discharge temperature (shown as —). The "
         "reservoir gas has the enthalpy of air at 300 bar and 20 °C. Air cools when it is throttled "
         "from that pressure (Joule-Thomson), so that enthalpy is lower than the enthalpy of the "
         "compressor's gas at 30 °C and the low tank pressure of the early fill. Same mass flow, less "
         "energy in: a cooler tank that takes more gas. Cascade fills get hot in practice because they "
         "are fast, not because of the source."),
    Knob("adiabatic", "adiabatic fill switch",
         {ALT: {"fill.adiabatic": True}},
         {"base": "off", ALT: "on (no gas-wall heat flow during the fill)"},
         {ALT: dict(t_fill="-", e_spec="+", T_d="0", T_g="+", P_set="-", m="-", t_settle="+")},
         "With no heat flow to the wall the gas keeps all the heat of the fill: much hotter, far less "
         "gas at the target pressure. The settle is shorter, not longer: the heat that has to "
         "leave comes mostly from the work of pushing gas into the tank, which scales with the mass "
         "added, and the adiabatic fill adds 26 % less gas. In the first minute of the settle the "
         "small mass of hot gas dumps its heat into the cold wall.",
         revised={ALT: {"t_settle": "-"}},
         lesson="I predicted a longer settle because the gas ends 103 K hotter. But hot is not the "
         "same as a lot of heat: the gas holds little heat compared with the 60 kg wall, and the total "
         "heat to shed scales with the mass added (the flow work, roughly R × T per kilogram), which "
         "is 26 % smaller. Once the gas has warmed the cold wall, gas and wall sit closer to ambient "
         "than in the base case and finish sooner."),
    Knob("rtol", "solver tolerance",
         {ALT: {"fill.rtol": 1e-9}},
         {"base": "1e-7", ALT: "1e-9"},
         {ALT: dict(t_fill="0", e_spec="0", T_d="0", T_g="0", P_set="0", m="0", t_settle="0")},
         "A numerical setting, not physics: a tighter tolerance must not change any answer."),
]


# ------------------------------------------------------------------- running
def _set(cfg, path, value):
    parts = path.split(".")
    node = cfg
    for p in parts[:-1]:
        node = node[int(p)] if isinstance(node, list) else node.setdefault(p, {})
    last = parts[-1]
    if isinstance(node, list):
        node[int(last)] = value
    else:
        node[last] = value


def make_cfg(edits, base_mass_flow=None):
    cfg = copy.deepcopy(BASE)
    for path, value in edits.items():
        if isinstance(value, dict):
            value = {k: (f"{base_mass_flow * 1e3:.9g} g/s" if v == "@base_mass_flow" else v)
                     for k, v in value.items()}
        _set(cfg, path, value)
    if cfg["mode"] == "B":
        cfg.pop("compressor")
    return cfg


def outputs(rr):
    f = rr.fill
    s = f.series
    tf = f.totals_fill
    fill = s[s.phase == "fill"]
    settle = s[s.phase == "settle"]
    comp = tf["E_elec"] > 0
    return dict(
        t_fill=f.t_fill / 60,
        e_spec=tf["E_elec"] / 3.6e6 / tf["m_in"] if comp else math.nan,
        T_d=f.T_d_max - 273.15 if comp else math.nan,
        T_g=max(fill.T_C.max(), f.end_fill.T - 273.15),
        P_set=f.P_settled_inf / 1e5,
        m=f.m_end,
        t_settle=(settle.t_s.iloc[-1] - settle.t_s.iloc[0]) / 3600 if len(settle) else math.nan,
        N=float(rr.fill.case.supply.N_used) if comp else math.nan,
    )


def run_cfg(cfg):
    return outputs(runner.run(case_mod.build(cfg)))


def jobs():
    """[(knob key, variant, cfg)] including the two bases."""
    base_mdot = case_mod.build(BASE).fill_case.supply.m_dot
    out = [("base", "base", make_cfg({})), ("base_auto", "base", make_cfg(AUTO))]
    for k in KNOBS:
        for v, edits in k.variants.items():
            out.append((k.key, v, make_cfg({**(AUTO if k.auto else {}), **edits}, base_mdot)))
    return out


def _run_job(job):
    key, variant, cfg = job
    return key, variant, run_cfg(cfg)


def direction(base, new, kind):
    if math.isnan(base) or math.isnan(new):
        return "n/a"
    d = new - base
    small = abs(d) < TOL_ABS if kind == "abs" else abs(d) < TOL_REL * abs(base)
    return "0" if small else ("+" if d > 0 else "-")


def run_all(workers=8):
    js = jobs()
    # "spawn" workers start fresh (same on Linux and Windows; fork is unsafe in threaded parents)
    with ProcessPoolExecutor(max_workers=workers, mp_context=multiprocessing.get_context("spawn")) as ex:
        res = {(k, v): o for k, v, o in ex.map(_run_job, js)}
    rows = []
    knobs = {k.key: k for k in KNOBS}
    for (key, variant), o in res.items():
        if key.startswith("base"):
            continue
        kn = knobs[key]
        b = res[("base_auto" if kn.auto else "base", "base")]
        for out, (_, unit, kind) in OUTPUTS.items():
            found = direction(b[out], o[out], kind)
            pred, exp = kn.pred[variant].get(out, "?"), kn.expected(variant).get(out, "?")
            rows.append(dict(knob=key, variant=variant, output=out, base=b[out], value=o[out],
                             change=(o[out] - b[out]) if kind == "abs" else (o[out] / b[out] - 1),
                             change_kind="K" if kind == "abs" else "relative",
                             found=found, predicted=pred, expected=exp,
                             agrees=(exp == "?" or found == "n/a" or found == exp),
                             N_base=b["N"], N=o["N"]))
    return pd.DataFrame(rows), res


# ------------------------------------------------------------------- tables
ARROW = {"+": "▲", "-": "▼", "0": "≈", "n/a": "—"}


def _num(r):
    if r.change_kind == "K":
        return f"{r.change:+.1f} K"
    c = 100 * r.change
    return f"{c:+.0f} %" if abs(c) >= 10 else f"{c:+.1f} %" if abs(c) >= 1 else f"{c:+.2f} %"


def _cell(r):
    """'▲ +12 % ✓': measured direction, size, and whether the original prediction held."""
    if r.found == "n/a":
        return "—"
    tiny = abs(r.change) < (0.01 if r.change_kind == "K" else 1e-4)
    text = "≈" if r.found == "0" and tiny else f"{ARROW[r.found]} {_num(r)}"
    if r.predicted != "?":
        text += " ✓" if r.predicted == r.found else f" ✗ (predicted {ARROW[r.predicted]})"
    return text


def markdown_table(df, res):
    knobs = {k.key: k for k in KNOBS}
    head = ["knob", "change"] + [f"{h} ({u})" if u else h for h, u, _ in OUTPUTS.values()]
    b = res[("base", "base")]
    lines = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    lines.append("| **base case** | — | " + " | ".join(
        f"{b[o]:.4g}" for o in OUTPUTS) + " |")
    for k in KNOBS:
        for v in k.variants:
            sub = df[(df.knob == k.key) & (df.variant == v)].set_index("output")
            ch = f"{k.shown['base']} → {k.shown[v]}"
            if k.auto:
                n0, n1 = int(sub.N_base.iloc[0]), int(sub.N.iloc[0])
                ch += f" (stages {n0} → {n1})" if n1 != n0 else " (stages unchanged)"
            lines.append(f"| {k.label} | {ch} | " + " | ".join(_cell(sub.loc[o]) for o in OUTPUTS) + " |")
    return "\n".join(lines)


def lessons_md():
    """The shared work-per-kilogram lesson once, then each knob's own lesson."""
    shared = [k.label for k in KNOBS if k.lesson.startswith(WORK_LESSON)]
    out = [f"- **Work per kilogram** ({', '.join(shared)}): {WORK_LESSON}"] if shared else []
    for k in KNOBS:
        rest = k.lesson[len(WORK_LESSON):].strip() if k.lesson.startswith(WORK_LESSON) else k.lesson
        if rest:
            out.append(f"- **{k.label}**: {rest}")
    return "\n".join(out) if out else "None: every prediction held."


def why_md():
    return "\n".join(f"- **{k.label}** ({' / '.join(k.shown[v] for v in k.variants)}): {k.why}" for k in KNOBS)


def refresh_doc(table, lessons, why):
    if not DOC.exists():
        return
    text = DOC.read_text()
    for tag, body in (("table", table), ("lessons", lessons), ("why", why)):
        a, b = f"<!-- {tag} start -->", f"<!-- {tag} end -->"
        if a in text and b in text:
            text = text.split(a)[0] + a + "\n" + body + "\n" + b + text.split(b, 1)[1]
    DOC.write_text(text)


def main(argv=None):
    """Run everything. With --check, write nothing: only report and set the exit code
    (used by tests/test_what_changes_when.py)."""
    check_only = "--check" in (sys.argv[1:] if argv is None else argv)
    df, res = run_all()
    table = markdown_table(df, res)
    if not check_only:
        df.to_csv(HERE / "results.csv", index=False)
        (HERE / "table.md").write_text(table + "\n")
        refresh_doc(table, lessons_md(), why_md())
        print(table)
    n_variants = sum(len(k.variants) for k in KNOBS)
    complete = len(df) == n_variants * len(OUTPUTS)
    bad = df[~df.agrees]
    wrong_original = df[(df.predicted != "?") & (df.found != "n/a") & (df.predicted != df.found)]
    knobs = {k.key: k for k in KNOBS}
    no_lesson = sorted(k for k in wrong_original.knob.unique() if not knobs[k].lesson)
    print(f"\n{len(df)} output changes; original predictions wrong: {len(wrong_original)}; "
          f"disagreeing with the (revised) expectation: {len(bad)}")
    if len(bad):
        print(bad[["knob", "variant", "output", "change", "found", "expected"]].to_string())
    if no_lesson:
        print("wrong predictions without a lesson:", ", ".join(no_lesson))
    if not complete:
        print("missing results")
    return 1 if (len(bad) or no_lesson or not complete) else 0


if __name__ == "__main__":
    sys.exit(main())
