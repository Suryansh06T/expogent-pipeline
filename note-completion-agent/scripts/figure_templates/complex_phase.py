#!/usr/bin/env python3
"""Complex-phase / phasor archetype (tikz)."""

import math

from ._util import TemplateError, boolean, coord, number, plain, positive

NAME = "complex-phase"
SUMMARY = ("A phasor on the complex plane with real and imaginary axes, its "
           "phase arc and optional projections, used for amplitudes, phases "
           "and interference pictures.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"angle": 45.0, "radius": 1.8, "phasor_label": "$z$",
            "real_label": "$\\mathrm{Re}$", "imag_label": "$\\mathrm{Im}$",
            "phase_label": "$\\phi$", "show_projections": True}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    angle = number(p["angle"], "angle")
    if not 0 <= angle < 360:
        raise TemplateError("angle must be in [0, 360) degrees")
    r = positive(p["radius"], "radius")
    show_proj = boolean(p["show_projections"], "show_projections")
    a = math.radians(angle)
    x, y = coord(r * math.cos(a)), coord(r * math.sin(a))
    reach = r * 1.22
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\draw[ncarrow] ({-reach:.3g},0) -- ({reach:.3g},0) "
                 f"node[below, nclabel] {{{plain(p['real_label'])}}};")
    lines.append(f"  \\draw[ncarrow] (0,{-reach:.3g}) -- (0,{reach:.3g}) "
                 f"node[left, nclabel] {{{plain(p['imag_label'])}}};")
    lines.append(f"  \\draw[slate, dashed] (0,0) circle ({r:.3g});")
    if show_proj:
        if abs(y) > 1e-9:
            lines.append(f"  \\draw[slate, dashed] ({x:.3g},{y:.3g}) -- "
                         f"({x:.3g},0);")
        if abs(x) > 1e-9 and abs(y) > 1e-9:
            lines.append(f"  \\draw[slate, dashed] ({x:.3g},{y:.3g}) -- "
                         f"(0,{y:.3g});")
    lines.append(f"  \\draw[ncarrow, teal, very thick] (0,0) -- "
                 f"({x:.3g},{y:.3g}) node[midway, above left, nclabel] "
                 f"{{{plain(p['phasor_label'])}}};")
    if angle > 1e-9:
        lines.append(f"  \\draw[ncarrow, plum] ({r * 0.42:.3g},0) arc "
                     f"(0:{angle:.3g}:{r * 0.42:.3g});")
    mid = math.radians(angle / 2)
    anchor = ", anchor=south" if angle < 1e-9 else ""
    lines.append(f"  \\node[nclabel{anchor}] at "
                 f"({r * 0.58 * math.cos(mid):.3g},"
                 f"{r * 0.58 * math.sin(mid):.3g}) "
                 f"{{{plain(p['phase_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
