#!/usr/bin/env python3
"""Control-volume / flux-balance archetype (tikz)."""

from ._util import TemplateError, as_list, plain, positive

NAME = "control-volume"
SUMMARY = ("A labelled control volume with arrows entering and leaving across "
           "selected faces, used for mass, charge, energy and momentum "
           "balance diagrams.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"label": "$V$", "width": 3.2, "height": 2.0,
            "inflows": [], "outflows": [], "source": "", "sink": "",
            "field_label": ""}
_SIDES = ("left", "right", "top", "bottom")
_COLORS = ("teal", "navy", "amber", "plum")


def _entry(item, name):
    if isinstance(item, str):
        return {"label": item}
    if not isinstance(item, dict):
        raise TemplateError(f"{name} entries must be strings or objects")
    return item


def _draw(entries, inflow, w, h, color):
    groups = {side: [] for side in _SIDES}
    for i, item in enumerate(as_list(entries, "inflows" if inflow else "outflows")):
        entry = _entry(item, f"{'inflows' if inflow else 'outflows'}[{i}]")
        side = entry.get("side", "left")
        if side not in groups:
            raise TemplateError(f"side must be one of {_SIDES}, got {side!r}")
        groups[side].append(entry)
    lines = []
    for side, items in groups.items():
        count = len(items)
        span = max(0.0, (h if side in ("left", "right") else w) - 0.6)
        spacing = min(0.45, span / max(1, count - 1))
        for j, entry in enumerate(items):
            shift = (j - (count - 1) / 2.0) * spacing
            label = plain(entry.get("label", ""))
            tint = plain(entry.get("color") or color)
            if side in ("left", "right"):
                sx = -w / 2 if side == "left" else w / 2
                outer = sx + (-0.8 if side == "left" else 0.8)
                start, end = ((outer, shift), (sx, shift))
                if not inflow:
                    start, end = end, start
                node = f" node[above, nclabel] {{{label}}}" if label else ""
            else:
                sy = h / 2 if side == "top" else -h / 2
                outer = sy + (0.8 if side == "top" else -0.8)
                start, end = ((shift, outer), (shift, sy))
                if not inflow:
                    start, end = end, start
                node = f" node[right, nclabel] {{{label}}}" if label else ""
            lines.append(
                f"  \\draw[ncarrow, {tint}] ({start[0]:.3g},{start[1]:.3g}) -- "
                f"({end[0]:.3g},{end[1]:.3g}){node};")
    return lines


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    w = positive(p["width"], "width")
    h = positive(p["height"], "height")
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\fill[teal!8] ({-w / 2:.3g},{-h / 2:.3g}) rectangle "
                 f"({w / 2:.3g},{h / 2:.3g});")
    lines.append(f"  \\draw[navy, thick] ({-w / 2:.3g},{-h / 2:.3g}) rectangle "
                 f"({w / 2:.3g},{h / 2:.3g});")
    if plain(p["label"]):
        lines.append(f"  \\node[nclabel] at (0,0) {{{plain(p['label'])}}};")
    if plain(p["source"]):
        lines.append("  \\fill[amber] (0,0.18) circle (0.05);")
        lines.append(f"  \\node[nclabel, anchor=south] at (0,0.28) "
                     f"{{{plain(p['source'])}}};")
    if plain(p["sink"]):
        lines.append("  \\fill[slate] (0,-0.18) circle (0.05);")
        lines.append(f"  \\node[nclabel, anchor=north] at (0,-0.28) "
                     f"{{{plain(p['sink'])}}};")
    if plain(p["field_label"]):
        lines.append(f"  \\node[nclabel, anchor=south east] at "
                     f"({w / 2 - 0.1:.3g},{h / 2 + 0.05:.3g}) "
                     f"{{{plain(p['field_label'])}}};")
    lines.extend(_draw(p["inflows"], True, w, h, _COLORS[0]))
    lines.extend(_draw(p["outflows"], False, w, h, _COLORS[1]))
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
