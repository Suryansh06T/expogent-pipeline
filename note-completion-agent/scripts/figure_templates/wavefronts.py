#!/usr/bin/env python3
"""Concentric wavefronts archetype (tikz)."""

import math

from ._util import (TemplateError, coord, integer, plain, positive)

NAME = "wavefronts"
SUMMARY = ("Concentric circular (or spherical) wavefronts expanding from a "
           "source, with optional radial rays, used for Huygens construction, "
           "action wavefronts and radiation pictures.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"center_label": "$S$", "count": 3, "r0": 0.45, "dr": 0.6,
            "rays": 0, "ray_len": 2.0, "arc_label": ""}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    count = integer(p["count"], "count", minimum=1)
    r0 = positive(p["r0"], "r0")
    dr = positive(p["dr"], "dr")
    rays = integer(p["rays"], "rays", minimum=0)
    ray_len = positive(p["ray_len"], "ray_len")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    for i in range(count):
        r = r0 + i * dr
        style = "teal!70" if i % 2 == 0 else "navy"
        lines.append(f"  \\draw[{style}, thick] (0,0) circle ({r:.3g});")
    for i in range(rays):
        ang = 360.0 * i / rays
        x = coord(ray_len * math.cos(math.radians(ang)))
        y = coord(ray_len * math.sin(math.radians(ang)))
        lines.append(f"  \\draw[ncarrow] (0,0) -- ({x:.3g},{y:.3g});")
    lines.append("  \\fill[amber] (0,0) circle (0.05);")
    if plain(p["center_label"]):
        lines.append(f"  \\node[nclabel, below left] at (0,0) "
                     f"{{{plain(p['center_label'])}}};")
    if plain(p["arc_label"]):
        rtop = r0 + (count - 1) * dr
        lines.append(f"  \\node[nclabel, anchor=south] at (0,{rtop:.3g}) "
                     f"{{{plain(p['arc_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
