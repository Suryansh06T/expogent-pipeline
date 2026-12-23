#!/usr/bin/env python3
"""Stacked flowchart archetype (tikz)."""

from ._util import TemplateError, as_list, plain

NAME = "flowchart"
SUMMARY = ("A chain of boxed steps joined by arrows, laid out top-to-bottom or "
           "left-to-right; any step may be highlighted.")
ENGINES = ("tikz",)
REQUIRED = ("steps",)
DEFAULTS = {"direction": "down", "highlight": None}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    steps = as_list(p["steps"], "steps")
    if not steps:
        raise TemplateError("steps must not be empty")
    direction = p["direction"]
    if direction not in ("down", "right"):
        raise TemplateError("direction must be 'down' or 'right'")
    hi = p.get("highlight")
    if hi is not None and not isinstance(hi, int):
        raise TemplateError("highlight must be an integer index")
    anchor = "below=of" if direction == "down" else "right=of"

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    for i, step in enumerate(steps):
        label = step if isinstance(step, str) else plain(
            step.get("label", "") if isinstance(step, dict) else step)
        style = "nchighlight" if hi == i else "nc"
        if i == 0:
            lines.append(f"  \\node[{style}] (s0) {{{label}}};")
        else:
            lines.append(f"  \\node[{style}, {anchor} s{i - 1}] (s{i}) {{{label}}};")
    for i in range(len(steps) - 1):
        lines.append(f"  \\draw[ncarrow] (s{i}) -- (s{i + 1});")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
