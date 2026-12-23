#!/usr/bin/env python3
"""Labelled coordinate axes archetype (tikz)."""

import math

from ._util import (TemplateError, as_list, integer, number, plain,
                    positive, vec_to)

NAME = "coordinate-axes"
SUMMARY = ("A pair (or triad) of labelled coordinate axes through the origin "
           "with an optional set of labelled vectors, e.g. a basis.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"dim": 2, "xlabel": "$x$", "ylabel": "$y$", "zlabel": "$z$",
            "xlen": 2.6, "ylen": 2.2, "zlen": 1.9, "vectors": [],
            "points": [], "origin_label": ""}
_COLORS = ["teal", "navy", "amber", "plum"]


def _project(v, xlen, ylen, zlen):
    vx = number(v[0], "vector.x")
    vy = number(v[1], "vector.y") if len(v) > 1 else 0.0
    vz = number(v[2], "vector.z") if len(v) > 2 else 0.0
    dx = vx * xlen + vz * zlen * math.cos(math.radians(210))
    dy = vy * ylen + vz * zlen * math.sin(math.radians(210))
    return dx, dy


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    dim = integer(p["dim"], "dim", minimum=2, maximum=3)
    xlen = positive(p["xlen"], "xlen")
    ylen = positive(p["ylen"], "ylen")
    zlen = positive(p["zlen"], "zlen")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\draw[ncarrow] (0,0) -- ({xlen:.3g},0) "
                 f"node[below, nclabel] {{{plain(p['xlabel'])}}};")
    lines.append(f"  \\draw[ncarrow] (0,0) -- (0,{ylen:.3g}) "
                 f"node[left, nclabel] {{{plain(p['ylabel'])}}};")
    if dim == 3:
        zx = zlen * math.cos(math.radians(210))
        zy = zlen * math.sin(math.radians(210))
        lines.append(f"  \\draw[ncarrow] (0,0) -- ({zx:.3g},{zy:.3g}) "
                     f"node[below left, nclabel] {{{plain(p['zlabel'])}}};")
    if plain(p["origin_label"]):
        lines.append(f"  \\node[nclabel, anchor=north east] at (0,0) "
                     f"{{{plain(p['origin_label'])}}};")

    for i, vec in enumerate(as_list(p["vectors"], "vectors")):
        if isinstance(vec, dict):
            label = plain(vec.get("label", ""))
            to = vec_to(vec, f"vectors[{i}]")
            color = plain(vec.get("color") or _COLORS[i % len(_COLORS)])
        else:
            label, to, color = "", as_list(vec, f"vectors[{i}]"), \
                _COLORS[i % len(_COLORS)]
        dx, dy = _project(to, xlen, ylen, zlen)
        node = f" node[midway, above, nclabel] {{{label}}}" if label else ""
        lines.append(f"  \\draw[{color}, thick, -{{Latex[length=2.2mm]}}] "
                     f"(0,0) -- ({dx:.3g},{dy:.3g}){node};")

    for i, point in enumerate(as_list(p["points"], "points")):
        if isinstance(point, dict):
            at = vec_to(point, f"points[{i}]")
            label = plain(point.get("label", ""))
            color = plain(point.get("color") or _COLORS[i % len(_COLORS)])
        else:
            at, label, color = as_list(point, f"points[{i}]"), "", \
                _COLORS[i % len(_COLORS)]
        px, py = _project(at, xlen, ylen, zlen)
        lines.append(f"  \\fill[{color}] ({px:.3g},{py:.3g}) circle (0.045);")
        if label:
            lines.append(f"  \\node[nclabel, above right] at "
                         f"({px:.3g},{py:.3g}) {{{label}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
