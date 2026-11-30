"""Published fill measurements used for verification test 6 (docs/RECON.md section 9).

Johnson, Bozinoski, Ye, Sartor, Zheng, Yang (2015), "Thermal model development
and validation for rapid filling of high pressure hydrogen tanks", Int. J.
Hydrogen Energy 40, doi:10.1016/j.ijhydene.2015.05.157 (SAND-2015-2535J;
accepted manuscript at osti.gov/servlets/purl/1235303).

Sandia measurements: 36.9 L Type IV tank (3.8 mm HDPE liner, 23.5 mm CFRP
wrap, length 905 mm, diameter 319 mm), room at 23 °C, linear pressure ramps,
Coriolis mass flow meter. Values transcribed from Tables 1 and 2.
"""

V_TANK = 0.0369          # m3
LENGTH = 0.905           # m, outer
DIAMETER = 0.319         # m, outer
LINER_T = 0.0038         # m, HDPE
WRAP_T = 0.0235          # m, CFRP
T_ROOM = 296.15          # K (23 °C)
P_FINAL = 13.79e6        # Pa

# case: (P0 MPa, fill time s, T0 °C, avg inlet T °C, initial mass g, filled mass g,
#        total mass g, max gas T °C, note)
CASES = {
    1: (0.14, 45.0, 23.5, 23.4, 5.5, 307.2, 312.7, 87.0, ""),
    2: (0.17, 90.0, 23.2, 24.9, 5.3, 324.7, 330.0, 72.0, ""),
    3: (0.14, 90.0, 24.8, 28.8, 5.2, 323.5, 328.7, 77.0, "filled in three steps"),
    4: (2.02, 90.0, 24.9, 20.5, 59.8, 276.1, 335.9, 65.0, ""),
    5: (4.99, 90.0, 27.9, 20.3, 143.0, 196.8, 339.8, 60.0, ""),
}
