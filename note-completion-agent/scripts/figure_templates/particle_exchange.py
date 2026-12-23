#!/usr/bin/env python3
"""Particle-exchange diagram archetype (tikz)."""

from ._util import TemplateError, boolean, plain, positive

NAME = "particle-exchange"
SUMMARY = ("Two fermion lines joined by a curved exchanged particle and labelled "
           "external legs, used for scattering and interaction diagrams.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"in_label": "$p$", "out_label": "$p'$",
            "exchange_label": "$\\gamma$", "time_label": "$t$",
            "separation": 1.0, "show_time": True}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    sep = positive(p["separation"], "separation")
    show_time = boolean(p["show_time"], "show_time")
    x1, x2 = -0.65, 0.65
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\draw[ncarrow] (-2.8,{sep:.3g}) -- ({2.8}, {sep:.3g});")
    lines.append(f"  \\draw[ncarrow] (-2.8,{-sep:.3g}) -- ({2.8}, {-sep:.3g});")
    if plain(p["in_label"]):
        lines.append(f"  \\node[nclabel, above] at (-1.75,{sep:.3g}) "
                     f"{{{plain(p['in_label'])}}};")
    if plain(p["out_label"]):
        lines.append(f"  \\node[nclabel, above] at (1.75,{sep:.3g}) "
                     f"{{{plain(p['out_label'])}}};")
    lines.append(f"  \\fill[navy] ({x1:.3g},{sep:.3g}) circle (0.055);")
    lines.append(f"  \\fill[navy] ({x2:.3g},{sep:.3g}) circle (0.055);")
    lines.append(f"  \\fill[navy] ({x1:.3g},{-sep:.3g}) circle (0.055);")
    lines.append(f"  \\fill[navy] ({x2:.3g},{-sep:.3g}) circle (0.055);")
    lines.append(f"  \\draw[plum, thick] ({x1:.3g},{-sep:.3g}) .. controls "
                 f"({x1:.3g},0) and ({x2:.3g},0) .. ({x2:.3g},{sep:.3g}) "
                 f"node[midway, right, nclabel] "
                 f"{{{plain(p['exchange_label'])}}};")
    if show_time and plain(p["time_label"]):
        lines.append(f"  \\draw[ncarrow] (-3.0,{-sep - 0.65:.3g}) -- "
                     f"(-3.0,{sep + 0.65:.3g}) node[right, nclabel] "
                     f"{{{plain(p['time_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
