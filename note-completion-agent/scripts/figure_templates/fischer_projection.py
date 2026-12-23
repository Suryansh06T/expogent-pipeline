#!/usr/bin/env python3
"""Fischer-projection archetype (tikz)."""

from ._util import TemplateError, plain, positive, require

NAME = "fischer-projection"
SUMMARY = ("A Fischer projection cross: a vertical bond (top to bottom) and a "
           "horizontal bond (left to right) meeting at a central carbon, each "
           "arm labelled with a substituent.")
ENGINES = ("tikz",)
REQUIRED = ("top", "bottom", "left", "right")
DEFAULTS = {"center": "$\\mathrm{C}$", "arm": 1.4, "vertical_style": "navy",
            "horizontal_style": "navy"}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    arm = positive(p["arm"], "arm")
    vs = plain(p["vertical_style"]) + ", thick"
    hs = plain(p["horizontal_style"]) + ", thick"

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\draw[{vs}] (0,{arm:.3g}) -- (0,{-arm:.3g});")
    lines.append(f"  \\draw[{hs}] ({-arm:.3g},0) -- ({arm:.3g},0);")
    lines.append(f"  \\node[inner sep=1pt] (c) at (0,0) "
                 f"{{{plain(p['center'])}}};")
    lab = "font=\\small, color=slate"
    lines.append(f"  \\node[{lab}, above=2pt] at (0,{arm:.3g}) "
                 f"{{{plain(p['top'])}}};")
    lines.append(f"  \\node[{lab}, below=2pt] at (0,{-arm:.3g}) "
                 f"{{{plain(p['bottom'])}}};")
    lines.append(f"  \\node[{lab}, left=2pt] at ({-arm:.3g},0) "
                 f"{{{plain(p['left'])}}};")
    lines.append(f"  \\node[{lab}, right=2pt] at ({arm:.3g},0) "
                 f"{{{plain(p['right'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
