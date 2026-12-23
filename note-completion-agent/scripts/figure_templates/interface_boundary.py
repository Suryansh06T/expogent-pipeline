#!/usr/bin/env python3
"""Interface / boundary archetype (tikz)."""

import math

from ._util import (TemplateError, boolean, number, plain, positive)

NAME = "interface-boundary"
SUMMARY = ("Two media separated by an interface, with an incident ray, the "
           "surface normal and optional reflected/transmitted rays, used for "
           "reflection, refraction and boundary-condition pictures.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"upper_label": "$n_1$", "lower_label": "$n_2$",
            "interface_label": "", "normal_label": "",
            "incident_label": "$k_i$", "reflected_label": "$k_r$",
            "transmitted_label": "$k_t$", "angle": 30.0,
            "transmit_angle": 20.0, "width": 4.0, "length": 1.6,
            "show_reflected": True, "show_transmitted": True,
            "show_normal": True}


def _pt(angle, length, sign_y, sign_x=1.0):
    a = math.radians(angle)
    return (sign_x * length * math.sin(a),
            sign_y * length * math.cos(a))


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    w = positive(p["width"], "width")
    length = positive(p["length"], "length")
    angle = number(p["angle"], "angle")
    tangle = number(p["transmit_angle"], "transmit_angle")
    if not 0 <= angle < 90:
        raise TemplateError("angle must be in [0, 90) degrees")
    if not 0 <= tangle < 90:
        raise TemplateError("transmit_angle must be in [0, 90) degrees")
    show_normal = boolean(p["show_normal"], "show_normal")
    show_reflected = boolean(p["show_reflected"], "show_reflected")
    show_transmitted = boolean(p["show_transmitted"], "show_transmitted")
    half = w / 2.0

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\fill[teal!7] ({-half:.3g},0) rectangle ({half:.3g},"
                 f"{length + 0.5:.3g});")
    lines.append(f"  \\fill[amber!7] ({-half:.3g},{-length - 0.5:.3g}) "
                 f"rectangle ({half:.3g},0);")
    lines.append(f"  \\draw[navy, thick] ({-half:.3g},0) -- ({half:.3g},0);")
    if show_normal:
        lines.append(f"  \\draw[slate, dashed] (0,{-length - 0.3:.3g}) -- "
                     f"(0,{length + 0.3:.3g});")
        if plain(p["normal_label"]):
            lines.append(f"  \\node[nclabel, anchor=south] at (0,"
                         f"{length + 0.3:.3g}) {{{plain(p['normal_label'])}}};")

    ix, iy = _pt(angle, length, 1.0, -1.0)
    lines.append(f"  \\draw[ncarrow] ({ix:.3g},{iy:.3g}) -- (0,0) "
                 f"node[midway, above left, nclabel] "
                 f"{{{plain(p['incident_label'])}}};")
    if show_reflected:
        rx, ry = _pt(angle, length, 1.0, 1.0)
        lines.append(f"  \\draw[ncarrow] (0,0) -- ({rx:.3g},{ry:.3g}) "
                     f"node[midway, above right, nclabel] "
                     f"{{{plain(p['reflected_label'])}}};")
    if show_transmitted:
        tx, ty = _pt(tangle, length, -1.0, 1.0)
        lines.append(f"  \\draw[ncarrow] (0,0) -- ({tx:.3g},{ty:.3g}) "
                     f"node[midway, below right, nclabel] "
                     f"{{{plain(p['transmitted_label'])}}};")

    if plain(p["upper_label"]):
        lines.append(f"  \\node[nclabel, anchor=north west] at "
                     f"({-half + 0.1:.3g},{length + 0.4:.3g}) "
                     f"{{{plain(p['upper_label'])}}};")
    if plain(p["lower_label"]):
        lines.append(f"  \\node[nclabel, anchor=south west] at "
                     f"({-half + 0.1:.3g},{-length - 0.4:.3g}) "
                     f"{{{plain(p['lower_label'])}}};")
    if plain(p["interface_label"]):
        lines.append(f"  \\node[nclabel, anchor=south east] at "
                     f"({half - 0.1:.3g},0.05) "
                     f"{{{plain(p['interface_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
