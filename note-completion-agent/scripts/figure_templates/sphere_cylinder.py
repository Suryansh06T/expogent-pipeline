#!/usr/bin/env python3
"""Sphere / cylinder surface archetype (tikz)."""

import math

from ._util import TemplateError, number, plain, require

NAME = "sphere-cylinder"
SUMMARY = ("A sphere or cylinder surface (Gaussian surface, conductor, "
           "capacitor plate, solenoid) with an optional set of outward field "
           "arrows and an object label.")
ENGINES = ("tikz",)
REQUIRED = ("shape",)
DEFAULTS = {"label": "", "radius": 1.5, "height": 3.0, "field": False,
            "field_count": 8, "field_label": "", "field_color": "slate"}


def _sphere(r, field, count, color, lines):
    lines.append(f"  \\shade[ball color=teal!16] (0,0) circle ({r:.3g});")
    lines.append(f"  \\draw[navy, thick] (0,0) circle ({r:.3g});")
    if field:
        lo, hi = r + 0.05, r + 0.55
        for i in range(count):
            a = 2 * math.pi * i / count
            x0, y0 = lo * math.cos(a), lo * math.sin(a)
            x1, y1 = hi * math.cos(a), hi * math.sin(a)
            lines.append(
                f"  \\draw[ncarrow, draw={color}] ({x0:.3g},{y0:.3g}) -- "
                f"({x1:.3g},{y1:.3g});")


def _cylinder(r, h, field, count, color, lines):
    ry = r * 0.35
    lines.append(f"  \\draw[navy, thick] (0,{h:.3g}) ellipse ({r:.3g} and {ry:.3g});")
    lines.append(f"  \\draw[navy, thick] (0,{-h:.3g}) ellipse ({r:.3g} and {ry:.3g});")
    lines.append(f"  \\draw[navy, thick] ({-r:.3g},{h:.3g}) -- ({-r:.3g},{-h:.3g});")
    lines.append(f"  \\draw[navy, thick] ({r:.3g},{h:.3g}) -- ({r:.3g},{-h:.3g});")
    if field:
        for i in range(count):
            y = -h + (2 * h) * (i + 0.5) / count
            lines.append(
                f"  \\draw[ncarrow, draw={color}] ({-r:.3g},{y:.3g}) -- "
                f"({-r - 0.55:.3g},{y:.3g});")
            lines.append(
                f"  \\draw[ncarrow, draw={color}] ({r:.3g},{y:.3g}) -- "
                f"({r + 0.55:.3g},{y:.3g});")


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, "shape")
    shape = plain(p["shape"]).lower()
    if shape not in ("sphere", "cylinder"):
        raise TemplateError("shape must be 'sphere' or 'cylinder'")
    r = number(p["radius"], "radius")
    h = number(p["height"], "height") / 2.0
    field = bool(p["field"])
    count = int(number(p["field_count"], "field_count"))
    color = plain(p["field_color"]) or "slate"

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    if shape == "sphere":
        _sphere(r, field, count, color, lines)
        label_y = r + (0.95 if field else 0.35)
    else:
        _cylinder(r, h, field, count, color, lines)
        label_y = h + r * 0.35 + (0.95 if field else 0.35)
    if plain(p["label"]):
        lines.append(f"  \\node[nclabel] at (0,{label_y:.3g}) {{{plain(p['label'])}}};")
    if field and plain(p["field_label"]):
        lines.append(
            f"  \\node[nclabel, color={color}] at ({r + 0.9:.3g},{-h:.3g}) "
            f"{{{plain(p['field_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
