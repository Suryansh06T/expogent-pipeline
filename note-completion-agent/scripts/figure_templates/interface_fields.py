#!/usr/bin/env python3
"""Interface field-vector archetype (tikz)."""

from ._util import (TemplateError, as_list, boolean, number, plain, positive,
                    vec_to)

NAME = "interface-fields"
SUMMARY = ("Two media separated by an interface with field vectors drawn in "
           "each medium, used for normal/tangential components and boundary "
           "conditions on fields.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"upper_label": "$n_1$", "lower_label": "$n_2$",
            "interface_label": "", "normal_label": "",
            "tangent_label": "", "upper_fields": [], "lower_fields": [],
            "width": 4.2, "height": 1.7, "show_normal": True}
_COLORS = ("teal", "navy", "amber", "plum")


def _fields(entries, name):
    out = []
    for i, entry in enumerate(as_list(entries, name)):
        if isinstance(entry, dict):
            origin = entry.get("from", [0.0, 0.0])
            tip = vec_to(entry, f"{name}[{i}]")
            label = plain(entry.get("label", ""))
            color = plain(entry.get("color") or _COLORS[i % len(_COLORS)])
        elif isinstance(entry, list) and len(entry) == 4:
            origin = entry[:2]
            tip = entry[2:]
            label, color = "", _COLORS[i % len(_COLORS)]
        else:
            raise TemplateError(
                f"{name}[{i}] must be an object or [x, y, dx, dy]")
        if len(origin) != 2:
            raise TemplateError(f"{name}[{i}].from must be [x, y]")
        if len(tip) != 2:
            raise TemplateError(f"{name}[{i}].to must be [x, y]")
        ox, oy = (number(origin[0], f"{name}[{i}].from.x"),
                  number(origin[1], f"{name}[{i}].from.y"))
        dx, dy = (number(tip[0], f"{name}[{i}].to.x"),
                  number(tip[1], f"{name}[{i}].to.y"))
        out.append((ox, oy, dx, dy, label, color))
    return out


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    w = positive(p["width"], "width")
    h = positive(p["height"], "height")
    show_normal = boolean(p["show_normal"], "show_normal")
    half = w / 2.0
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\fill[teal!7] ({-half:.3g},0) rectangle ({half:.3g},"
                 f"{h:.3g});")
    lines.append(f"  \\fill[amber!7] ({-half:.3g},{-h:.3g}) rectangle "
                 f"({half:.3g},0);")
    lines.append(f"  \\draw[navy, thick] ({-half:.3g},0) -- ({half:.3g},0);")
    if show_normal:
        lines.append(f"  \\draw[slate, dashed] (0,{-h - 0.25:.3g}) -- "
                     f"(0,{h + 0.25:.3g});")
    for ox, oy, dx, dy, label, color in _fields(p["upper_fields"],
                                                "upper_fields"):
        anchor = "above" if dy >= 0 else "below"
        node = f" node[midway, {anchor}, nclabel] {{{label}}}" if label else ""
        lines.append(f"  \\draw[ncarrow, {color}] ({ox:.3g},{oy:.3g}) -- "
                     f"({ox + dx:.3g},{oy + dy:.3g}){node};")
    for ox, oy, dx, dy, label, color in _fields(p["lower_fields"],
                                                "lower_fields"):
        anchor = "above" if dy >= 0 else "below"
        node = f" node[midway, {anchor}, nclabel] {{{label}}}" if label else ""
        lines.append(f"  \\draw[ncarrow, {color}] ({ox:.3g},{oy:.3g}) -- "
                     f"({ox + dx:.3g},{oy + dy:.3g}){node};")
    if plain(p["upper_label"]):
        lines.append(f"  \\node[nclabel, anchor=south west] at "
                     f"({-half + 0.12:.3g},{h - 0.05:.3g}) "
                     f"{{{plain(p['upper_label'])}}};")
    if plain(p["lower_label"]):
        lines.append(f"  \\node[nclabel, anchor=north west] at "
                     f"({-half + 0.12:.3g},{-h + 0.05:.3g}) "
                     f"{{{plain(p['lower_label'])}}};")
    if plain(p["interface_label"]):
        lines.append(f"  \\node[nclabel, anchor=south east] at "
                     f"({half - 0.1:.3g},0.06) "
                     f"{{{plain(p['interface_label'])}}};")
    if show_normal and plain(p["normal_label"]):
        lines.append(f"  \\node[nclabel, anchor=south] at (0,{h + 0.25:.3g}) "
                     f"{{{plain(p['normal_label'])}}};")
    if plain(p["tangent_label"]):
        lines.append(f"  \\node[nclabel, anchor=west] at ({half + 0.08:.3g},"
                     f"{-h - 0.18:.3g}) {{{plain(p['tangent_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
