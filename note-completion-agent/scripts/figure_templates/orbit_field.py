#!/usr/bin/env python3
"""Central orbit-field archetype (tikz)."""

import math

from ._util import TemplateError, as_list, number, plain, positive

NAME = "orbit-field"
SUMMARY = ("A central body surrounded by labelled orbits with direction arrows, "
           "used for gravitational, electrostatic and effective-potential "
           "orbit pictures.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"center_label": "$M$", "orbits": [], "center_radius": 0.28,
            "arrow_angle": 35.0}
_COLORS = ("teal", "navy", "amber", "plum")


def _orbit(item, i):
    if isinstance(item, dict):
        rx = item.get("rx", item.get("a"))
        ry = item.get("ry", item.get("b", rx))
        label = plain(item.get("label", ""))
        color = plain(item.get("color") or _COLORS[i % len(_COLORS)])
    elif isinstance(item, list) and len(item) >= 2:
        rx, ry = item[0], item[1]
        label = plain(item[2]) if len(item) > 2 else ""
        color = _COLORS[i % len(_COLORS)]
    else:
        raise TemplateError(f"orbits[{i}] must be an object or [rx, ry, label]")
    return (positive(rx, f"orbits[{i}].rx"),
            positive(ry, f"orbits[{i}].ry"), label, color)


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    cr = positive(p["center_radius"], "center_radius")
    arrow_angle = number(p["arrow_angle"], "arrow_angle")
    orbits = as_list(p["orbits"], "orbits")
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\fill[amber!18] (0,0) circle ({cr:.3g});")
    lines.append(f"  \\draw[amber!70!black, thick] (0,0) circle ({cr:.3g});")
    if plain(p["center_label"]):
        lines.append(f"  \\node[nclabel] at (0,0) "
                     f"{{{plain(p['center_label'])}}};")
    a = math.radians(arrow_angle)
    ca, sa = math.cos(a), math.sin(a)
    for i, item in enumerate(orbits):
        rx, ry, label, color = _orbit(item, i)
        lines.append(f"  \\draw[{color}, thick] (0,0) ellipse "
                     f"({rx:.3g} and {ry:.3g});")
        px, py = rx * ca, ry * sa
        tx, ty = -rx * sa, ry * ca
        norm = math.hypot(tx, ty) or 1.0
        nx, ny = tx / norm, ty / norm
        half = min(0.12, 0.2 * min(rx, ry))
        lines.append(f"  \\draw[ncarrow, {color}] ({px - half * nx:.3g},"
                     f"{py - half * ny:.3g}) -- ({px + half * nx:.3g},"
                     f"{py + half * ny:.3g});")
        if label:
            lines.append(f"  \\node[nclabel, anchor=west] at "
                         f"({rx + 0.12:.3g},0.12) {{{label}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
