#!/usr/bin/env python3
"""Mechanism-steps archetype (tikz)."""

from ._util import (TemplateError, as_list, enum, index, plain,
                    require)

NAME = "mechanism-steps"
SUMMARY = ("A vertical (default) or horizontal chain of boxed elementary "
           "mechanism steps, each with an optional curved-arrow annotation and "
           "a species note; any step may be highlighted.")
ENGINES = ("tikz",)
REQUIRED = ("steps",)
DEFAULTS = {"direction": "down", "highlight": None, "step_label": ""}


def _steps(raw):
    steps = as_list(raw, "steps")
    if not steps:
        raise TemplateError("steps must not be empty")
    out = []
    for i, item in enumerate(steps):
        if isinstance(item, str):
            out.append({"label": item, "note": ""})
        elif isinstance(item, dict):
            out.append({"label": plain(item.get("label", "")),
                        "note": plain(item.get("note", ""))})
        else:
            raise TemplateError(f"steps[{i}] must be a string or object")
    return out


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    steps = _steps(p["steps"])
    direction = enum(p["direction"], "direction", ("down", "right"))
    hi = index(p["highlight"], "highlight", len(steps))
    prefix = plain(p["step_label"])

    anchor = "below=of" if direction == "down" else "right=of"
    lines = ["\\begin{tikzpicture}[font=\\small, node distance=1.3cm]"]
    for i, st in enumerate(steps):
        style = "nchighlight" if hi == i else "nc"
        label = st["label"]
        if prefix:
            label = f"{prefix} {i + 1}: {label}"
        if i == 0:
            lines.append(f"  \\node[{style}] (m0) {{{label}}};")
        else:
            lines.append(f"  \\node[{style}, {anchor} m{i - 1}] (m{i}) "
                         f"{{{label}}};")
    for i in range(len(steps) - 1):
        lines.append(f"  \\draw[ncarrow] (m{i}) -- (m{i + 1});")
    # Optional curved-arrow annotation beside each step: a small electron-flow
    # arc that bulges away from the box, tagged with the step's note.
    for i, st in enumerate(steps):
        if not st["note"]:
            continue
        if direction == "down":
            lines.append(
                f"  \\draw[ncaccent, ->, >={{Latex[length=1.6mm]}}, "
                f"bend right=45] (m{i}.south east) to "
                f"node[right=4pt, nclabel, pos=0.5] {{{st['note']}}} "
                f"(m{i}.north east);")
        else:
            lines.append(
                f"  \\draw[ncaccent, ->, >={{Latex[length=1.6mm]}}, "
                f"bend right=45] (m{i}.north west) to "
                f"node[above=4pt, nclabel, pos=0.5] {{{st['note']}}} "
                f"(m{i}.north east);")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
