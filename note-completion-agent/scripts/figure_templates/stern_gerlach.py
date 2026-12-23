#!/usr/bin/env python3
"""Stern-Gerlach beam-splitting archetype (tikz)."""

from ._util import TemplateError, plain, positive

NAME = "stern-gerlach"
SUMMARY = ("A beam passing through a two-pole magnet and splitting into two "
           "spots on a detector screen, used for spin measurement and "
           "Stern-Gerlach experiments.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"source_label": "oven", "magnet_label": "magnet",
            "up_label": "$+\\hbar/2$", "down_label": "$-\\hbar/2$",
            "screen_label": "screen", "split": 1.1}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    split = positive(p["split"], "split")
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\draw[ncarrow] (-3.8,0) -- (-2.7,0) "
                 f"node[midway, above, nclabel] "
                 f"{{{plain(p['source_label'])}}};")
    lines.append("  \\fill[slate!12] (-2.6,-0.95) rectangle (-1.1,-0.6);")
    lines.append("  \\fill[slate!12] (-2.6,0.6) rectangle (-1.1,0.95);")
    lines.append(f"  \\node[nclabel, anchor=south] at (-1.85,1.0) "
                 f"{{{plain(p['magnet_label'])}}};")
    lines.append("  \\draw[ncarrow] (-2.7,0) -- (-0.4,0);")
    lines.append(f"  \\draw[ncarrow, teal] (-0.4,0) -- (1.9,{split:.3g}) "
                 f"node[midway, above, nclabel] "
                 f"{{{plain(p['up_label'])}}};")
    lines.append(f"  \\draw[ncarrow, plum] (-0.4,0) -- (1.9,{-split:.3g}) "
                 f"node[midway, below, nclabel] "
                 f"{{{plain(p['down_label'])}}};")
    lines.append(f"  \\draw[navy, thick] (2.05,{-split - 0.45:.3g}) -- "
                 f"(2.05,{split + 0.45:.3g});")
    lines.append(f"  \\fill[teal] (2.05,{split:.3g}) circle (0.06);")
    lines.append(f"  \\fill[plum] (2.05,{-split:.3g}) circle (0.06);")
    lines.append(f"  \\node[nclabel, anchor=west] at (2.18,"
                 f"{split + 0.35:.3g}) {{{plain(p['screen_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
