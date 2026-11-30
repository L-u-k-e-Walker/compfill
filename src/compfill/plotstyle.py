"""Shared matplotlib style for report figures (static PNGs).

Colours are the dataviz reference palette, light mode: categorical slots in
fixed order, text in ink tokens (never the series colour), recessive grid.
"""
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

SERIES = ["#2a78d6", "#eb6834", "#1baf7a", "#eda100", "#e87ba4", "#008300", "#6250d6", "#e34948"]
TEXT = "#0b0b0b"
TEXT2 = "#52514e"
GRID = "#e4e3df"
SURFACE = "#fcfcfb"
LIMIT = "#52514e"  # reference lines (limits) in secondary ink, dashed


def apply():
    plt.rcParams.update({
        "figure.facecolor": SURFACE, "axes.facecolor": SURFACE, "savefig.facecolor": SURFACE,
        "axes.edgecolor": GRID, "axes.labelcolor": TEXT2, "axes.titlecolor": TEXT,
        "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.8,
        "axes.spines.top": False, "axes.spines.right": False,
        "xtick.color": TEXT2, "ytick.color": TEXT2, "text.color": TEXT,
        "lines.linewidth": 2.0, "lines.markersize": 7, "font.size": 10,
        "axes.axisbelow": True, "axes.titlesize": 11, "axes.titleweight": "bold", "legend.frameon": False,
        "axes.prop_cycle": matplotlib.cycler(color=SERIES),
    })
