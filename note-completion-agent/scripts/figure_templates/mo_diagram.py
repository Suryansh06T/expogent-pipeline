#!/usr/bin/env python3
"""Molecular-orbital diagram archetype (tikz).

Three level columns (left AO, central MO, right AO) with optional electron
occupancies, labels and dashed correlation lines. The template is a schematic:
the planner chooses the level heights, so the drawing reflects the intended
ordering rather than inventing one.
"""

from ._util import (TemplateError, as_list, boolean, index, integer, number,
                    plain, require)

NAME = "mo-diagram"
SUMMARY = ("A molecular-orbital diagram: left/right atomic-orbital levels and a "
           "central molecular-orbital column, each level labelled and with an "
           "optional electron occupancy; dashed links show AO-to-MO mixing.")
ENGINES = ("tikz",)
REQUIRED = ("middle",)
DEFAULTS = {
    "left": [],
    "right": [],
    "links": [],
    "left_title": "AO",
    "middle_title": "MO",
    "right_title": "AO",
    "title": "",
    "axis_label": "$E$",
    "highlight": None,
}

SIDES = ("left", "middle", "right")
XPOS = {"left": -2.6, "middle": 0.0, "right": 2.6}


def _levels(raw, name):
    out = []
    for i, item in enumerate(as_list(raw, name)):
        if isinstance(item, str):
            label, y, electrons, highlight = item, float(i), 0, False
        elif isinstance(item, dict):
            label = plain(item.get("label", "")).strip()
            if not label:
                raise TemplateError(f"{name}[{i}] needs a label")
            y = number(item.get("y", float(i)), f"{name}[{i}].y")
            electrons = integer(item.get("electrons", 0),
                                f"{name}[{i}].electrons",
                                minimum=0, maximum=2)
            highlight = boolean(item.get("highlight", False),
                                f"{name}[{i}].highlight")
        else:
            raise TemplateError(f"{name}[{i}] must be a string or object")
        out.append({"label": label, "y": y, "electrons": electrons,
                    "highlight": highlight})
    return out


def _find(levels, side, label):
    sides = (side,) if side else SIDES
    for candidate in sides:
        if candidate not in levels:
            raise TemplateError(f"unknown link side {candidate!r}")
        for level in levels[candidate]:
            if level["label"] == label:
                return candidate, level
    where = side or "any column"
    raise TemplateError(f"link endpoint {label!r} not found in {where}")


def _links(raw, levels):
    out = []
    for i, item in enumerate(as_list(raw, "links")):
        if isinstance(item, dict):
            start_label = plain(item.get("from", ""))
            end_label = plain(item.get("to", ""))
            start_side = item.get("from_side")
            end_side = item.get("to_side")
        else:
            values = as_list(item, f"links[{i}]")
            if len(values) != 2:
                raise TemplateError(f"links[{i}] must be [from, to]")
            start_label, end_label = plain(values[0]), plain(values[1])
            start_side = end_side = None
        if not start_label or not end_label:
            raise TemplateError(f"links[{i}] needs both endpoints")
        start_side, start = _find(levels, start_side, start_label)
        end_side, end = _find(levels, end_side, end_label)
        out.append({"from_side": start_side, "from": start,
                    "to_side": end_side, "to": end})
    return out


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    levels = {side: _levels(p[side], side) for side in SIDES}
    if not any(levels.values()):
        raise TemplateError("at least one level is required")
    links = _links(p["links"], levels)

    all_levels = [level for side in SIDES for level in levels[side]]
    ymin = min(level["y"] for level in all_levels)
    ymax = max(level["y"] for level in all_levels)
    hi = index(p["highlight"], "highlight", len(all_levels))

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    title = plain(p["title"])
    if title:
        lines.append(f"  \\node[nclabel] at (0,{ymax + 0.9:.4f}) {{{title}}};")

    for side, text in (("left", p["left_title"]),
                       ("middle", p["middle_title"]),
                       ("right", p["right_title"])):
        if levels[side] and plain(text):
            lines.append(
                f"  \\node[nclabel] at ({XPOS[side]:.4f},"
                f"{ymax + 0.45:.4f}) {{{plain(text)}}};")

    lines.append(
        f"  \\draw[ncarrow] (-3.8,{ymin - 0.45:.4f}) -- "
        f"(-3.8,{ymax + 0.45:.4f}) "
        f"node[above] {{{plain(p['axis_label'])}}};")

    for link in links:
        start = link["from"]
        end = link["to"]
        lines.append(
            f"  \\draw[draw=rule, dashed, thick] "
            f"({XPOS[link['from_side']]:.4f},{start['y']:.4f}) -- "
            f"({XPOS[link['to_side']]:.4f},{end['y']:.4f});")

    flat_index = 0
    for side in SIDES:
        for level in levels[side]:
            x = XPOS[side]
            color = "amber" if hi == flat_index or level["highlight"] else "navy"
            lines.append(
                f"  \\draw[draw={color}, thick] ({x - 0.72:.4f},"
                f"{level['y']:.4f}) -- ({x + 0.72:.4f},{level['y']:.4f});")
            lines.append(
                f"  \\node[nclabel, anchor=south, inner sep=1.2pt] at "
                f"({x:.4f},{level['y'] + 0.02:.4f}) {{{level['label']}}};")
            if level["electrons"] == 2:
                lines.append(
                    f"  \\node[font=\\scriptsize, anchor=north, "
                    f"inner sep=0.8pt] at ({x:.4f},{level['y'] - 0.02:.4f}) "
                    f"{{$\\uparrow\\downarrow$}};")
            elif level["electrons"] == 1:
                lines.append(
                    f"  \\node[font=\\scriptsize, anchor=north, "
                    f"inner sep=0.8pt] at ({x:.4f},{level['y'] - 0.02:.4f}) "
                    f"{{$\\uparrow$}};")
            flat_index += 1

    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
