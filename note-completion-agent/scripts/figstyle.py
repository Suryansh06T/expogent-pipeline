#!/usr/bin/env python3
"""Shared matplotlib styling for the "python" figure engine.

Mirrors scripts/tex/figstyle.tex: the same palette hex values and a coherent
default look (paper background, slate rules/grid, navy text). A figure script
imports this and calls apply() before drawing, then save() to emit either a
LaTeX-native pgf picture (default) or a raster/vector image fallback.

Keep PALETTE in sync with the \\definecolor values in tex/figstyle.tex.
"""
import matplotlib

# Force a headless backend: figure scripts run inside the pipeline with no
# display, and the interactive default (qtagg) would abort on import/use.
matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402

PALETTE = {
    "navy": "#1B2A4A",
    "teal": "#0E6E6E",
    "amber": "#9A6A0A",
    "slate": "#3D4759",
    "plum": "#5B3A62",
    "paper": "#FCFBF8",
    "rule": "#D8D2C4",
}


def apply():
    """Set the shared rcParams. Call once before creating any figure."""
    plt.rcParams.update({
        "figure.facecolor": PALETTE["paper"],
        "savefig.facecolor": PALETTE["paper"],
        "axes.facecolor": PALETTE["paper"],
        "axes.edgecolor": PALETTE["slate"],
        "axes.labelcolor": PALETTE["navy"],
        "axes.titlecolor": PALETTE["navy"],
        "axes.titlesize": 11,
        "axes.labelsize": 10,
        "axes.linewidth": 0.9,
        "axes.grid": True,
        "grid.color": PALETTE["rule"],
        "grid.linewidth": 0.6,
        "xtick.color": PALETTE["slate"],
        "ytick.color": PALETTE["slate"],
        "text.color": PALETTE["navy"],
        "font.size": 10,
        "legend.frameon": False,
        "figure.autolayout": True,
        # LaTeX-native output: let the surrounding document supply the fonts.
        "pgf.texsystem": "pdflatex",
        "pgf.rcfonts": True,
        "pgf.preamble": r"\usepackage{amsmath,amssymb}",
    })


def save(fig, path):
    """Save `fig` to `path`; `.pgf` emits a pure-LaTeX picture, else an image."""
    path = str(path)
    if path.endswith(".pgf"):
        fig.savefig(path)
    elif path.endswith(".pdf"):
        fig.savefig(path, bbox_inches="tight")
    else:
        fig.savefig(path, dpi=200, bbox_inches="tight")
