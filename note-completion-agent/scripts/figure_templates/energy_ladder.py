#!/usr/bin/env python3
"""Vertical energy-ladder archetype (tikz)."""

from ._util import TemplateError, as_list, number, plain

NAME = "energy-ladder"
SUMMARY = ("A vertical energy axis with horizontal levels; each level may carry "
           "a label and be highlighted, with optional transition arrows.")
ENGINES = ("tikz",)
REQUIRED = ("levels",)
DEFAULTS = {"axis_label": "$E$", "width": 2.0, "highlight": None,
            "transitions": [], "level_style": "slate"}


def _levels(raw):
    levels = as_list(raw, "levels")
    if not levels:
        raise TemplateError("levels must not be empty")
    specs = []
    for i, item in enumerate(levels):
        if isinstance(item, str):
            specs.append({"label": item, "y": float(i)})
        elif isinstance(item, dict):
            y = item.get("y", float(i))
            specs.append({"label": plain(item.get("label", "")),
                          "y": number(y, f"levels[{i}].y")})
        else:
            raise TemplateError(f"levels[{i}] must be a string or object")
    return specs


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    levels = _levels(p["levels"])
    width = number(p["width"], "width")
    ys = [lv["y"] for lv in levels]
    ymin, ymax = min(ys), max(ys)
    hi = p.get("highlight")
    if hi is not None and not isinstance(hi, int):
        raise TemplateError("highlight must be an integer index")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(
        f"  \\draw[ncarrow] (0,{ymin - 0.4:.3g}) -- (0,{ymax + 0.6:.3g}) "
        f"node[left, nclabel] {{{plain(p['axis_label'])}}};"
    )
    for i, lv in enumerate(levels):
        style = "ncaccent" if hi == i else plain(p["level_style"]) + ", thick"
        lines.append(
            f"  \\draw[{style}] (0,{lv['y']:.3g}) -- ({width:.3g},{lv['y']:.3g})"
            f" node[right, nclabel] {{{lv['label']}}};"
        )
    for j, tr in enumerate(as_list(p["transitions"], "transitions")):
        if not isinstance(tr, dict):
            raise TemplateError(f"transitions[{j}] must be an object")
        try:
            y0 = levels[int(tr["from"])]["y"]
            y1 = levels[int(tr["to"])]["y"]
        except (KeyError, IndexError, ValueError, TypeError) as exc:
            raise TemplateError(f"transitions[{j}] has a bad from/to index") from exc
        label = plain(tr.get("label", ""))
        mid = f" node[midway, right, nclabel] {{{label}}}" if label else ""
        lines.append(
            f"  \\draw[ncarrow] ({width - 0.5:.3g},{y0:.3g}) -- "
            f"({width - 0.5:.3g},{y1:.3g}){mid};"
        )
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
