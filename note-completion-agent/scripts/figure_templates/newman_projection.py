#!/usr/bin/env python3
"""Newman-projection archetype (tikz)."""

import math

from ._util import (TemplateError, as_list, coord, index, number,
                    plain, positive, require)

NAME = "newman-projection"
SUMMARY = ("A Newman projection looking down a C-C bond: a front carbon as a "
           "filled circle with three bonds and a rear carbon as a larger open "
           "circle with three bonds at a relative twist angle.")
ENGINES = ("tikz",)
REQUIRED = ("front", "back")
DEFAULTS = {"angle": 0.0, "highlight_front": None, "highlight_back": None,
            "label": "", "front_r": 1.5, "back_r": 2.1}


def _three(raw, name):
    vals = [plain(x) for x in as_list(raw, name)]
    if len(vals) != 3:
        raise TemplateError(f"{name} must have exactly three labels")
    return vals


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    front = _three(p["front"], "front")
    back = _three(p["back"], "back")
    angle = number(p["angle"], "angle")
    fr = positive(p["front_r"], "front_r")
    br = positive(p["back_r"], "back_r")
    if br <= fr:
        raise TemplateError("need 0 < front_r < back_r")
    hf = index(p["highlight_front"], "highlight_front", 3)
    hb = index(p["highlight_back"], "highlight_back", 3)

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    # Back carbon: larger open circle, angle offset.
    lines.append(f"  \\draw[slate, thick] (0,0) circle ({br:.3g});")
    # Front carbon: smaller filled circle.
    lines.append(f"  \\fill[navy] (0,0) circle ({fr:.3g});")
    for i in range(3):
        # front bonds at 90, 210, 330 degrees
        a = math.radians(90 + 120 * i)
        x0 = coord(fr * math.cos(a))
        y0 = coord(fr * math.sin(a))
        x1 = coord((fr + 0.7) * math.cos(a))
        y1 = coord((fr + 0.7) * math.sin(a))
        col = "amber" if hf == i else "navy"
        lines.append(f"  \\draw[{col}, thick] ({x0:.3g},{y0:.3g}) -- "
                     f"({x1:.3g},{y1:.3g});")
        lx = coord((fr + 1.0) * math.cos(a))
        ly = coord((fr + 1.0) * math.sin(a))
        lines.append(f"  \\node[{col}, font=\\small] at ({lx:.3g},{ly:.3g}) "
                     f"{{{front[i]}}};")
    for i in range(3):
        # back bonds at angle offset, drawn from the rim outward
        a = math.radians(90 + 120 * i + angle)
        x0 = coord(br * math.cos(a))
        y0 = coord(br * math.sin(a))
        x1 = coord((br + 0.75) * math.cos(a))
        y1 = coord((br + 0.75) * math.sin(a))
        col = "amber" if hb == i else "slate"
        lines.append(f"  \\draw[{col}, thick] ({x0:.3g},{y0:.3g}) -- "
                     f"({x1:.3g},{y1:.3g});")
        lx = coord((br + 1.15) * math.cos(a))
        ly = coord((br + 1.15) * math.sin(a))
        lines.append(f"  \\node[{col}, font=\\small] at ({lx:.3g},{ly:.3g}) "
                     f"{{{back[i]}}};")
    if plain(p["label"]):
        lines.append(f"  \\node[nclabel, below=2pt] at (0,{-br - 0.9:.3g}) "
                     f"{{{plain(p['label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
