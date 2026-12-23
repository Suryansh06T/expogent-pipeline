#!/usr/bin/env python3
"""Degenerate eigenspace archetype (tikz)."""

from ._util import TemplateError, as_list, boolean, plain

NAME = "degenerate-subspace"
SUMMARY = ("A plane through the origin carrying two independent eigenvectors "
           "and a normal direction, used to picture a degenerate eigenspace "
           "and its multiplicity.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"plane_label": "$E_\\lambda$", "vector_labels": ["$v_1$", "$v_2$"],
            "normal_label": "$n$", "multiplicity_label":
            "$\\dim E_\\lambda=2$", "shade": True}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    labels = as_list(p["vector_labels"], "vector_labels")
    if len(labels) != 2:
        raise TemplateError("vector_labels must contain exactly two labels")
    shade = boolean(p["shade"], "shade")
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    if shade:
        lines.append("  \\fill[teal!9] (-2.5,-0.9) -- (2.3,-1.1) -- "
                     "(2.6,0.9) -- (-2.2,1.1) -- cycle;")
    lines.append("  \\draw[teal!65, thick] (-2.5,-0.9) -- (2.3,-1.1) -- "
                 "(2.6,0.9) -- (-2.2,1.1) -- cycle;")
    lines.append("  \\draw[ncarrow, navy, very thick] (0,0) -- (1.9,0.25) "
                 f"node[below right, nclabel] {{{plain(labels[0])}}};")
    lines.append("  \\draw[ncarrow, amber, very thick] (0,0) -- (0.55,0.9) "
                 f"node[above right, nclabel] {{{plain(labels[1])}}};")
    lines.append("  \\draw[ncarrow, plum, dashed] (0,0) -- (0,1.8) "
                 f"node[right, nclabel] {{{plain(p['normal_label'])}}};")
    if plain(p["plane_label"]):
        lines.append(f"  \\node[nclabel, anchor=south east] at (2.5,0.95) "
                     f"{{{plain(p['plane_label'])}}};")
    if plain(p["multiplicity_label"]):
        lines.append(f"  \\node[nclabel, anchor=north] at (0,-1.35) "
                     f"{{{plain(p['multiplicity_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
