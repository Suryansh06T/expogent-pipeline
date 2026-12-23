#!/usr/bin/env python3
"""Rotated coordinate-frames archetype (tikz)."""

import math

from ._util import TemplateError, number, plain, positive

NAME = "rotation-frames"
SUMMARY = ("A pair of coordinate frames with one rotated by a labelled angle, "
           "used for rotations, passive/active transformations and angular "
           "coordinates.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"angle": 30.0, "length": 2.2, "x_label": "$x$", "y_label": "$y$",
            "xprime_label": "$x'$", "yprime_label": "$y'$",
            "angle_label": "$\\theta$", "origin_label": "$O$"}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    angle = number(p["angle"], "angle")
    if not 0 < angle < 180:
        raise TemplateError("angle must be between 0 and 180 degrees")
    length = positive(p["length"], "length")
    a = math.radians(angle)
    ca, sa = math.cos(a), math.sin(a)
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\draw[ncarrow] (0,0) -- ({length:.3g},0) "
                 f"node[below, nclabel] {{{plain(p['x_label'])}}};")
    lines.append(f"  \\draw[ncarrow] (0,0) -- (0,{length:.3g}) "
                 f"node[left, nclabel] {{{plain(p['y_label'])}}};")
    lines.append(f"  \\draw[ncarrow, teal] (0,0) -- "
                 f"({length * ca:.3g},{length * sa:.3g}) "
                 f"node[right, nclabel] {{{plain(p['xprime_label'])}}};")
    lines.append(f"  \\draw[ncarrow, teal] (0,0) -- "
                 f"({-length * sa:.3g},{length * ca:.3g}) "
                 f"node[above, nclabel] {{{plain(p['yprime_label'])}}};")
    lines.append(f"  \\draw[ncarrow, plum] ({0.8:.3g},0) arc "
                 f"(0:{angle:.3g}:{0.8:.3g});")
    mid = math.radians(angle / 2)
    lines.append(f"  \\node[nclabel] at ({1.0 * math.cos(mid):.3g},"
                 f"{1.0 * math.sin(mid):.3g}) "
                 f"{{{plain(p['angle_label'])}}};")
    if plain(p["origin_label"]):
        lines.append(f"  \\node[nclabel, anchor=north east] at (0,0) "
                     f"{{{plain(p['origin_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
