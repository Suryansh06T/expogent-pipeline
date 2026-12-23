#!/usr/bin/env python3
"""Vector decomposition in a plane archetype (tikz)."""

from ._util import (TemplateError, as_list, boolean, number, plain,
                    require)

NAME = "plane-decomposition"
SUMMARY = ("A shaded plane with a vector resolved into two in-plane "
           "components, shown as a parallelogram of dashed construction lines.")
ENGINES = ("tikz",)
REQUIRED = ("vector", "components")
DEFAULTS = {"plane_label": "$P$", "vector_label": "$v$",
            "component_labels": ["$v_1$", "$v_2$"], "show_plane": True}


def _vec(raw, name):
    vals = as_list(raw, name)
    if len(vals) != 2:
        raise TemplateError(f"{name} must be [x, y]")
    return number(vals[0], f"{name}[0]"), number(vals[1], f"{name}[1]")


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    show_plane = boolean(p["show_plane"], "show_plane")
    vx, vy = _vec(p["vector"], "vector")
    components = as_list(p["components"], "components")
    if len(components) != 2:
        raise TemplateError("components must contain exactly two vectors")
    c1 = _vec(components[0], "components[0]")
    c2 = _vec(components[1], "components[1]")
    labels = as_list(p["component_labels"], "component_labels")
    if len(labels) != 2:
        raise TemplateError("component_labels must contain exactly two labels")
    if (abs(vx - (c1[0] + c2[0])) > 1e-6
            or abs(vy - (c1[1] + c2[1])) > 1e-6):
        raise TemplateError("vector must equal the sum of components")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    if show_plane:
        lines.append("  \\fill[teal!7] (-2.4,-1.0) -- (2.4,-1.0) -- "
                     "(2.7,1.0) -- (-2.1,1.0) -- cycle;")
        lines.append("  \\draw[teal!60, thick] (-2.4,-1.0) -- (2.4,-1.0) -- "
                     "(2.7,1.0) -- (-2.1,1.0) -- cycle;")
        if plain(p["plane_label"]):
            lines.append(f"  \\node[nclabel, anchor=south east] at "
                         f"(2.6,1.0) {{{plain(p['plane_label'])}}};")
    lines.append(f"  \\draw[ncarrow, teal] (0,0) -- ({c1[0]:.3g},{c1[1]:.3g}) "
                 f"node[midway, above, nclabel] {{{plain(labels[0])}}};")
    lines.append(f"  \\draw[ncarrow, amber] (0,0) -- ({c2[0]:.3g},{c2[1]:.3g}) "
                 f"node[midway, below, nclabel] {{{plain(labels[1])}}};")
    lines.append(f"  \\draw[slate, dashed] ({c1[0]:.3g},{c1[1]:.3g}) -- "
                 f"({vx:.3g},{vy:.3g});")
    lines.append(f"  \\draw[slate, dashed] ({c2[0]:.3g},{c2[1]:.3g}) -- "
                 f"({vx:.3g},{vy:.3g});")
    lines.append(f"  \\draw[ncarrow, navy, very thick] (0,0) -- "
                 f"({vx:.3g},{vy:.3g}) node[midway, above right, nclabel] "
                 f"{{{plain(p['vector_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
