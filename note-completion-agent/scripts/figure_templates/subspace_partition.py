#!/usr/bin/env python3
"""Subspace / direct-sum partition archetype (tikz)."""

import math

from ._util import TemplateError, as_list, number, plain

NAME = "subspace-partition"
SUMMARY = ("A vector space drawn as a box split into labelled subspaces, e.g. "
           "a direct sum V = W1 (+) W2 or a decomposition into a subspace and "
           "its orthogonal complement.")
ENGINES = ("tikz",)
REQUIRED = ("parts",)
DEFAULTS = {"whole_label": "", "highlight": None, "columns": None,
            "cell_width": 2.0, "cell_height": 1.4}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    parts = as_list(p["parts"], "parts")
    if not parts:
        raise TemplateError("parts must not be empty")
    cw = number(p["cell_width"], "cell_width")
    ch = number(p["cell_height"], "cell_height")
    cols = int(number(p["columns"], "columns")) if p["columns"] is not None \
        else (len(parts) if len(parts) <= 2 else int(math.ceil(math.sqrt(len(parts)))))
    if cols < 1:
        raise TemplateError("columns must be >= 1")
    rows = int(math.ceil(len(parts) / cols))
    hi = p["highlight"]
    if hi is not None and not isinstance(hi, int):
        raise TemplateError("highlight must be an integer index")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    for i, part in enumerate(parts):
        r, c = divmod(i, cols)
        x0, y0 = c * cw, -r * ch
        style = "nchighlight" if hi == i else "nc"
        lines.append(
            f"  \\node[{style}, minimum width={cw:.3g}cm, "
            f"minimum height={ch:.3g}cm] at ({x0 + cw / 2:.3g},"
            f"{y0 - ch / 2:.3g}) {{{plain(part)}}};")
    top, bottom = 0.35, -rows * ch - 0.35
    left, right = -0.25, cols * cw + 0.35
    lines.append(
        f"  \\draw[rule, rounded corners=4pt] ({left:.3g},{top:.3g}) rectangle "
        f"({right:.3g},{bottom:.3g});")
    if plain(p["whole_label"]):
        lines.append(
            f"  \\node[nclabel, anchor=south west] at ({left:.3g},{top:.3g}) "
            f"{{{plain(p['whole_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
