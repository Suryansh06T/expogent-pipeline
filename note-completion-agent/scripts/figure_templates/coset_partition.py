#!/usr/bin/env python3
"""Coset partition archetype (tikz)."""

import math

from ._util import TemplateError, as_list, number, plain

NAME = "coset-partition"
SUMMARY = ("A group drawn as a rounded box partitioned into equal cells, one "
           "per coset, with an optional highlighted cell (a representative "
           "coset) and a whole-group label.")
ENGINES = ("tikz",)
REQUIRED = ("cells",)
DEFAULTS = {"label": "$G$", "highlight": None, "columns": None,
            "cell_width": 1.5, "cell_height": 1.0}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    cells = as_list(p["cells"], "cells")
    if not cells:
        raise TemplateError("cells must not be empty")
    cw = number(p["cell_width"], "cell_width")
    ch = number(p["cell_height"], "cell_height")
    cols = int(number(p["columns"], "columns")) if p["columns"] is not None \
        else len(cells)
    if cols < 1:
        raise TemplateError("columns must be >= 1")
    rows = int(math.ceil(len(cells) / cols))
    hi = p["highlight"]
    if hi is not None and not isinstance(hi, int):
        raise TemplateError("highlight must be an integer index")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    for i, cell in enumerate(cells):
        r, c = divmod(i, cols)
        x0, y0 = c * cw, -r * ch
        style = "nchighlight" if hi == i else "nc"
        lines.append(
            f"  \\node[{style}, minimum width={cw:.3g}cm, "
            f"minimum height={ch:.3g}cm] at ({x0 + cw / 2:.3g},"
            f"{y0 - ch / 2:.3g}) {{{plain(cell)}}};")
    top = 0.35
    bottom = -rows * ch - 0.35
    left, right = -0.25, cols * cw + 0.35
    lines.append(
        f"  \\draw[rule, rounded corners=4pt] ({left:.3g},{top:.3g}) rectangle "
        f"({right:.3g},{bottom:.3g});")
    if plain(p["label"]):
        lines.append(
            f"  \\node[nclabel, anchor=south west] at ({left:.3g},{top:.3g}) "
            f"{{{plain(p['label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
