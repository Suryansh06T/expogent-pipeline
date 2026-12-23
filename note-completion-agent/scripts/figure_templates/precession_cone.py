#!/usr/bin/env python3
"""Precession-cone archetype (tikz)."""

import math

from ._util import TemplateError, number, plain, positive

NAME = "precession-cone"
SUMMARY = ("A cone about an axis with a vector on its surface and a circular "
           "precession path, used for spin precession, magnetic moments and "
           "angular momentum.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"half_angle": 28.0, "height": 3.0, "vector_label": "$\\mu$",
            "axis_label": "$B$", "path_label": "", "apex_label": ""}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    half = number(p["half_angle"], "half_angle")
    if not 0 < half < 90:
        raise TemplateError("half_angle must be in (0, 90) degrees")
    h = positive(p["height"], "height")
    rx = (h / 2.0) * math.tan(math.radians(half))
    ry = rx * 0.32
    apex = (0.0, h / 2)
    base = (0.0, -h / 2)
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\draw[teal, thick] ({apex[0]:.3g},{apex[1]:.3g}) -- "
                 f"({-rx:.3g},{base[1]:.3g});")
    lines.append(f"  \\draw[teal, thick] ({apex[0]:.3g},{apex[1]:.3g}) -- "
                 f"({rx:.3g},{base[1]:.3g});")
    lines.append(f"  \\draw[teal, thick] (0,{base[1]:.3g}) ellipse "
                 f"({rx:.3g} and {ry:.3g});")
    lines.append(f"  \\draw[slate, dashed] ({apex[0]:.3g},{apex[1]:.3g}) -- "
                 f"({base[0]:.3g},{base[1]:.3g});")
    lines.append(f"  \\draw[ncarrow, plum, very thick] ({apex[0]:.3g},"
                 f"{apex[1]:.3g}) -- ({rx:.3g},{base[1]:.3g}) "
                 f"node[midway, right, nclabel] "
                 f"{{{plain(p['vector_label'])}}};")
    lines.append(f"  \\draw[ncarrow, amber] ({rx:.3g},{base[1]:.3g}) arc "
                 f"(0:300:{rx:.3g} and {ry:.3g});")
    if plain(p["axis_label"]):
        lines.append(f"  \\node[nclabel, anchor=west] at (0.12,{apex[1]:.3g}) "
                     f"{{{plain(p['axis_label'])}}};")
    if plain(p["apex_label"]):
        lines.append(f"  \\node[nclabel, anchor=south] at (0,{apex[1] + 0.12:.3g}) "
                     f"{{{plain(p['apex_label'])}}};")
    if plain(p["path_label"]):
        lines.append(f"  \\node[nclabel, anchor=north] at ({rx + 0.15:.3g},"
                     f"{base[1] - ry:.3g}) {{{plain(p['path_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
