#!/usr/bin/env python3
"""Basis-and-images archetype (tikz)."""

from ._util import (TemplateError, as_list, number, plain, positive,
                    require, vec_to)

NAME = "basis-images"
SUMMARY = ("Coordinate axes showing a set of labelled basis vectors (solid) "
           "and their images under a linear map (dashed), used for change of "
           "basis and matrix-of-a-map pictures.")
ENGINES = ("tikz",)
REQUIRED = ("images",)
DEFAULTS = {"basis": [], "x_label": "$x$", "y_label": "$y$", "xlen": 2.4,
            "ylen": 2.4, "basis_legend": "", "image_legend": ""}
_COLORS = ["teal", "navy", "amber", "plum"]


def _arrows(entries, xlen, ylen, dashed, name):
    out = []
    for i, vec in enumerate(entries):
        if not isinstance(vec, dict):
            raise TemplateError(f"{name}[{i}] must be {{label, to}}")
        to = vec_to(vec, f"{name}[{i}]")
        if len(to) != 2:
            raise TemplateError(f"{name}[{i}] must be [x, y]")
        dx = number(to[0], f"{name}[{i}][0]") * xlen
        dy = number(to[1], f"{name}[{i}][1]") * ylen
        color = plain(vec.get("color") or _COLORS[i % len(_COLORS)])
        label = plain(vec.get("label", ""))
        node = f" node[midway, above, nclabel] {{{label}}}" if label else ""
        dash = ", dashed" if dashed else ""
        out.append(f"  \\draw[{color}, thick{dash}, -{{Latex[length=2.2mm]}}] "
                   f"(0,0) -- ({dx:.3g},{dy:.3g}){node};")
    return out


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    xlen = positive(p["xlen"], "xlen")
    ylen = positive(p["ylen"], "ylen")
    basis = as_list(p["basis"], "basis")
    images = as_list(p["images"], "images")
    if not images:
        raise TemplateError("images must not be empty")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\draw[ncarrow] (0,{-ylen:.3g}) -- (0,{ylen:.3g}) "
                 f"node[left, nclabel] {{{plain(p['y_label'])}}};")
    lines.append(f"  \\draw[ncarrow] ({-xlen:.3g},0) -- ({xlen:.3g},0) "
                 f"node[below, nclabel] {{{plain(p['x_label'])}}};")
    lines.extend(_arrows(basis, xlen, ylen, dashed=False, name="basis"))
    lines.extend(_arrows(images, xlen, ylen, dashed=True, name="images"))
    if plain(p["basis_legend"]):
        lines.append(f"  \\node[nclabel, anchor=west] at "
                     f"({-xlen:.3g},{ylen + 0.55:.3g}) "
                     f"{{{plain(p['basis_legend'])}}};")
    if plain(p["image_legend"]):
        lines.append(f"  \\node[nclabel, anchor=west] at "
                     f"({-xlen:.3g},{ylen + 0.25:.3g}) "
                     f"{{{plain(p['image_legend'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
