#!/usr/bin/env python3
"""Brillouin-zone polygon archetype (tikz)."""

from ._util import (TemplateError, as_list, boolean, number, plain,
                    require, vec_to)

NAME = "brillouin-zone"
SUMMARY = ("A filled reciprocal-space polygon (first Brillouin zone) with "
           "labelled high-symmetry points such as Gamma, X and M.")
ENGINES = ("tikz",)
REQUIRED = ("vertices",)
DEFAULTS = {"label": "", "points": [], "show_origin": True,
            "xlabel": "$k_x$", "ylabel": "$k_y$"}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    verts = as_list(p["vertices"], "vertices")
    if len(verts) < 3:
        raise TemplateError("vertices needs at least 3 [x, y] points")
    coords = []
    for i, v in enumerate(verts):
        v = as_list(v, f"vertices[{i}]")
        if len(v) != 2:
            raise TemplateError(f"vertices[{i}] must be [x, y]")
        coords.append((number(v[0], "vertex.x"), number(v[1], "vertex.y")))

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    path = " -- ".join(f"({x:.3g},{y:.3g})" for x, y in coords)
    lines.append(f"  \\fill[teal!12] {path} -- cycle;")
    lines.append(f"  \\draw[navy, thick] {path} -- cycle;")
    if plain(p["label"]):
        xs = [x for x, _ in coords]
        ys = [y for _, y in coords]
        lines.append(
            f"  \\node[nclabel, anchor=south west] at "
            f"({min(xs):.3g},{max(ys) + 0.08:.3g}) "
            f"{{{plain(p['label'])}}};")
    if boolean(p["show_origin"], "show_origin"):
        lines.append("  \\fill[slate] (0,0) circle (1.4pt);")
    for i, pt in enumerate(as_list(p["points"], "points")):
        if not isinstance(pt, dict):
            raise TemplateError(f"points[{i}] must be an object")
        at = vec_to(pt, f"points[{i}]")
        if len(at) != 2:
            raise TemplateError(f"points[{i}] must be [x, y]")
        x = number(at[0], f"points[{i}][0]")
        y = number(at[1], f"points[{i}][1]")
        label = plain(pt.get("label", ""))
        lines.append(f"  \\fill[navy] ({x:.3g},{y:.3g}) circle (1.6pt);")
        if label:
            lines.append(
                f"  \\node[nclabel, anchor=south] at ({x:.3g},{y + 0.12:.3g}) "
                f"{{{label}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
