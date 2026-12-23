#!/usr/bin/env python3
"""State-evolution timeline archetype (tikz)."""

from ._util import (TemplateError, as_list, boolean, plain,
                    positive, require)

NAME = "time-evolution"
SUMMARY = ("A horizontal chain of labelled states joined by operator arrows, "
           "with an optional time axis, used for unitary evolution, sequences "
           "and step-by-step transformations.")
ENGINES = ("tikz",)
REQUIRED = ("states",)
DEFAULTS = {"operators": [], "time_label": "$t$", "step": 2.4,
            "timeline": True, "time_arrow": True}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    states = as_list(p["states"], "states")
    if len(states) < 2:
        raise TemplateError("states needs at least two entries")
    operators = as_list(p["operators"], "operators")
    if len(operators) != len(states) - 1:
        raise TemplateError("operators must have exactly len(states)-1 entries")
    step = positive(p["step"], "step")
    timeline = boolean(p["timeline"], "timeline")
    time_arrow = boolean(p["time_arrow"], "time_arrow")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    for i, state in enumerate(states):
        x = i * step
        lines.append(f"  \\node[nc] (s{i}) at ({x:.3g},0) "
                     f"{{{plain(state)}}};")
    for i, op in enumerate(operators):
        lines.append(f"  \\draw[ncarrow] (s{i}.east) -- "
                     f"node[above, nclabel] {{{plain(op)}}} "
                     f"(s{i + 1}.west);")
    y = -1.25
    if timeline:
        x0 = -0.6
        x1 = (len(states) - 1) * step + 0.6
        if time_arrow:
            lines.append(f"  \\draw[ncarrow] ({x0:.3g},{y:.3g}) -- "
                         f"({x1:.3g},{y:.3g}) node[below, nclabel] "
                         f"{{{plain(p['time_label'])}}};")
        else:
            lines.append(f"  \\draw[rule, thick] ({x0:.3g},{y:.3g}) -- "
                         f"({x1:.3g},{y:.3g});")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
