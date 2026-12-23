#!/usr/bin/env python3
"""Bounded-region / boundary archetype (tikz)."""

import math

from ._util import TemplateError, integer, plain, positive, require

NAME = "boundary-region"
SUMMARY = ("A shaded bounded region (rectangle, circle or ellipse) with an "
           "optional set of outward normal arrows, used for flux, divergence "
           "and circulation pictures.")
ENGINES = ("tikz",)
REQUIRED = ("shape",)
DEFAULTS = {"label": "$S$", "boundary_label": "", "width": 2.6, "height": 1.7,
            "radius": 1.4, "normals": 0, "normal_label": "", "normal_len": 0.5}


def _normal(shape, a, w, h, r):
    cx, cy = math.cos(a), math.sin(a)
    if shape == "circle":
        return (r * cx, r * cy), (cx, cy)
    if shape == "ellipse":
        ax, by = w / 2.0, h / 2.0
        nx, ny = cx / ax, cy / by
        norm = math.hypot(nx, ny) or 1.0
        return (ax * cx, by * cy), (nx / norm, ny / norm)
    # rectangle: ray from the origin to the edge, axis-aligned outward normal
    ax, by = w / 2.0, h / 2.0
    tx = ax / abs(cx) if cx else float("inf")
    ty = by / abs(cy) if cy else float("inf")
    if tx <= ty:
        return (tx * cx, tx * cy), (1.0 if cx > 0 else -1.0, 0.0)
    return (ty * cx, ty * cy), (0.0, 1.0 if cy > 0 else -1.0)


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, "shape")
    shape = plain(p["shape"]).lower()
    if shape not in ("rectangle", "circle", "ellipse"):
        raise TemplateError("shape must be 'rectangle', 'circle' or 'ellipse'")
    w = positive(p["width"], "width")
    h = positive(p["height"], "height")
    r = positive(p["radius"], "radius")
    nlen = positive(p["normal_len"], "normal_len")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    if shape == "circle":
        lines.append(f"  \\fill[teal!10] (0,0) circle ({r:.3g});")
        lines.append(f"  \\draw[navy, thick] (0,0) circle ({r:.3g});")
    elif shape == "ellipse":
        lines.append(f"  \\fill[teal!10] (0,0) ellipse ({w / 2:.3g} and {h / 2:.3g});")
        lines.append(f"  \\draw[navy, thick] (0,0) ellipse ({w / 2:.3g} and {h / 2:.3g});")
    else:
        lines.append(
            f"  \\fill[teal!10] ({-w / 2:.3g},{-h / 2:.3g}) rectangle "
            f"({w / 2:.3g},{h / 2:.3g});")
        lines.append(
            f"  \\draw[navy, thick] ({-w / 2:.3g},{-h / 2:.3g}) rectangle "
            f"({w / 2:.3g},{h / 2:.3g});")

    if plain(p["label"]):
        lines.append(f"  \\node[nclabel] at (0,0) {{{plain(p['label'])}}};")
    if plain(p["boundary_label"]):
        bx = r if shape == "circle" else w / 2
        by = r if shape == "circle" else h / 2
        lines.append(
            f"  \\node[nclabel, anchor=west] at ({bx + 0.15:.3g},"
            f"{by + 0.1:.3g}) {{{plain(p['boundary_label'])}}};")

    count = integer(p["normals"], "normals", minimum=0)
    for i in range(count):
        a = 2 * math.pi * (i + 0.25) / count
        (px, py), (nx, ny) = _normal(shape, a, w, h, r)
        lines.append(
            f"  \\draw[ncarrow] ({px:.3g},{py:.3g}) -- "
            f"({px + nlen * nx:.3g},{py + nlen * ny:.3g});")
    if count and plain(p["normal_label"]):
        nx = r if shape == "circle" else w / 2
        lines.append(
            f"  \\node[nclabel, anchor=west] at ({nx + nlen + 0.2:.3g},0) "
            f"{{{plain(p['normal_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
