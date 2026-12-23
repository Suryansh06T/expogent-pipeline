#!/usr/bin/env python3
"""Mixing-chamber archetype (tikz)."""

from ._util import TemplateError, as_list, plain, positive

NAME = "mixing-chambers"
SUMMARY = ("A stirred chamber with multiple inlet streams and one outlet, used "
           "for mixing, conservation of mass and residence-time pictures.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"label": "mixer", "width": 3.0, "height": 2.0,
            "inlets": ["$A$", "$B$"], "outlet_label": "$C$",
            "stir_label": ""}
_COLORS = ("teal", "navy", "amber", "plum")


def _inlet(item, i):
    if isinstance(item, str):
        return item, "left"
    if isinstance(item, dict):
        return plain(item.get("label", "")), item.get("side", "left")
    raise TemplateError(f"inlets[{i}] must be a string or object")


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    w = positive(p["width"], "width")
    h = positive(p["height"], "height")
    inlets = as_list(p["inlets"], "inlets")
    left = []
    top = []
    for i, item in enumerate(inlets):
        label, side = _inlet(item, i)
        if side not in ("left", "top"):
            raise TemplateError("inlet side must be 'left' or 'top'")
        (left if side == "left" else top).append(label)
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\fill[teal!8] ({-w / 2:.3g},{-h / 2:.3g}) rectangle "
                 f"({w / 2:.3g},{h / 2:.3g});")
    lines.append(f"  \\draw[navy, thick] ({-w / 2:.3g},{-h / 2:.3g}) rectangle "
                 f"({w / 2:.3g},{h / 2:.3g});")
    lines.append(f"  \\node[nclabel] at (0,{-h / 2 + 0.28:.3g}) "
                 f"{{{plain(p['label'])}}};")
    left_step = min(0.5, max(0.0, h - 0.6) / max(1, len(left) - 1))
    top_step = min(0.5, max(0.0, w - 0.6) / max(1, len(top) - 1))
    for i, label in enumerate(left):
        y = (i - (len(left) - 1) / 2.0) * left_step
        lines.append(f"  \\draw[ncarrow, {_COLORS[i % len(_COLORS)]}] "
                     f"({-w / 2 - 0.9:.3g},{y:.3g}) -- ({-w / 2:.3g},{y:.3g}) "
                     f"node[midway, above, nclabel] {{{label}}};")
    for i, label in enumerate(top):
        x = (i - (len(top) - 1) / 2.0) * top_step
        lines.append(f"  \\draw[ncarrow, {_COLORS[(i + len(left)) % len(_COLORS)]}] "
                     f"({x:.3g},{h / 2 + 0.9:.3g}) -- ({x:.3g},{h / 2:.3g}) "
                     f"node[midway, right, nclabel] {{{label}}};")
    lines.append("  \\draw[ncarrow, amber] (0.32,0.1) arc (0:285:0.32);")
    if plain(p["stir_label"]):
        lines.append(f"  \\node[nclabel, anchor=west] at (0.42,0.38) "
                     f"{{{plain(p['stir_label'])}}};")
    lines.append(f"  \\draw[ncarrow, plum] ({w / 2:.3g},0) -- "
                 f"({w / 2 + 1.0:.3g},0) node[midway, above, nclabel] "
                 f"{{{plain(p['outlet_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
