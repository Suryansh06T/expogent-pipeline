#!/usr/bin/env python3
"""Regular-polygon symmetry archetype (tikz)."""

import math

from ._util import (TemplateError, as_list, boolean, coord, integer,
                    plain, positive)

NAME = "polygon-symmetry"
SUMMARY = ("A regular n-gon with labelled vertices plus optional reflection "
           "axes and a rotation arrow, used for symmetry groups of polygons "
           "and cyclic/dihedral actions.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"n": 6, "radius": 1.5, "labels": [], "show_labels": True,
            "axes": 0, "rotation": False, "rotation_label": ""}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    n = integer(p["n"], "n", minimum=3)
    r = positive(p["radius"], "radius")
    labels = as_list(p["labels"], "labels")
    axes = integer(p["axes"], "axes", minimum=0, maximum=n)
    show_labels = boolean(p["show_labels"], "show_labels")
    rotation = boolean(p["rotation"], "rotation")
    if labels and len(labels) != n:
        raise TemplateError("labels must have exactly n entries")

    pts = []
    for i in range(n):
        a = math.radians(90.0 + 360.0 * i / n)
        pts.append((coord(r * math.cos(a)), coord(r * math.sin(a))))

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    path = " -- ".join(f"({x:.3g},{y:.3g})" for x, y in pts)
    lines.append(f"  \\fill[teal!8] {path} -- cycle;")
    lines.append(f"  \\draw[navy, thick] {path} -- cycle;")
    for i in range(axes):
        a = math.radians(90.0 + 180.0 * i / n)
        dx, dy = coord(1.05 * r * math.cos(a)), coord(1.05 * r * math.sin(a))
        lines.append(f"  \\draw[plum, dashed] ({-dx:.3g},{-dy:.3g}) -- "
                     f"({dx:.3g},{dy:.3g});")
    for i, (x, y) in enumerate(pts):
        if not show_labels:
            continue
        label = plain(labels[i]) if labels else f"$v_{i + 1}$"
        lines.append(f"  \\node[nclabel] at ({x * 1.16:.3g},{y * 1.16:.3g}) "
                     f"{{{label}}};")
    if rotation:
        angle = 360.0 / n
        lines.append(f"  \\draw[ncarrow] ({0.62:.3g},0) arc (0:{angle:.3g}:"
                     f"{0.62:.3g});")
        mid = math.radians(angle / 2.0)
        lx = 0.62 * math.cos(mid) * 1.35
        ly = 0.62 * math.sin(mid) * 1.35
        if plain(p["rotation_label"]):
            lines.append(f"  \\node[nclabel] at ({lx:.3g},{ly:.3g}) "
                         f"{{{plain(p['rotation_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
