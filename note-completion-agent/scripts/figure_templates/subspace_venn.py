#!/usr/bin/env python3
"""Two-subspace Venn archetype (tikz)."""

from ._util import TemplateError, plain

NAME = "subspace-venn"
SUMMARY = ("Two overlapping regions (subspaces) with the overlap highlighted, "
           "used for sums, intersections and unions such as dim(U+W) = "
           "dim U + dim W - dim(U cap W).")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"left_label": "$U$", "right_label": "$W$", "overlap_label": "",
            "whole_label": "", "left_note": "", "right_note": ""}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append("  \\fill[amber!12] (-0.7,0) ellipse (1.35 and 1.0);")
    lines.append("  \\fill[teal!12] (0.7,0) ellipse (1.35 and 1.0);")
    lines.append("  \\begin{scope}")
    lines.append("    \\clip (-0.7,0) ellipse (1.35 and 1.0);")
    lines.append("    \\fill[teal!45] (0.7,0) ellipse (1.35 and 1.0);")
    lines.append("  \\end{scope}")
    lines.append("  \\draw[navy, thick] (-0.7,0) ellipse (1.35 and 1.0);")
    lines.append("  \\draw[navy, thick] (0.7,0) ellipse (1.35 and 1.0);")
    if plain(p["whole_label"]):
        lines.append(f"  \\node[nclabel, anchor=south] at (0,1.15) "
                     f"{{{plain(p['whole_label'])}}};")
    if plain(p["left_label"]):
        lines.append(f"  \\node[nclabel] at (-1.5,0) "
                     f"{{{plain(p['left_label'])}}};")
    if plain(p["right_label"]):
        lines.append(f"  \\node[nclabel] at (1.5,0) "
                     f"{{{plain(p['right_label'])}}};")
    if plain(p["overlap_label"]):
        lines.append(f"  \\node[nclabel] at (0,-0.05) "
                     f"{{{plain(p['overlap_label'])}}};")
    if plain(p["left_note"]):
        lines.append(f"  \\node[nclabel] at (-1.0,-1.3) "
                     f"{{{plain(p['left_note'])}}};")
    if plain(p["right_note"]):
        lines.append(f"  \\node[nclabel] at (1.0,-1.3) "
                     f"{{{plain(p['right_note'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
