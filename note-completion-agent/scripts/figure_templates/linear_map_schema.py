#!/usr/bin/env python3
"""Linear-map schematic archetype (tikz)."""

from ._util import TemplateError, plain

NAME = "linear-map-schema"
SUMMARY = ("Two vector spaces joined by a labelled linear map, with optional "
           "kernel and image annotations, used for rank-nullity and mapping "
           "schematics.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"domain": "$V$", "codomain": "$W$", "map_label": "$T$",
            "kernel_label": "", "image_label": "", "note": "",
            "domain_note": "", "codomain_note": ""}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append("  \\node[nc, minimum width=1.5cm] (V) at (-2.5,0) "
                 f"{{{plain(p['domain'])}}};")
    lines.append("  \\node[nc, minimum width=1.5cm] (W) at (2.5,0) "
                 f"{{{plain(p['codomain'])}}};")
    lines.append("  \\draw[ncarrow] (V) -- node[above, nclabel] "
                 f"{{{plain(p['map_label'])}}} (W);")
    if plain(p["kernel_label"]):
        lines.append(f"  \\node[nclabel, below=0.3cm of V] "
                     f"{{{plain(p['kernel_label'])}}};")
    if plain(p["image_label"]):
        lines.append(f"  \\node[nclabel, below=0.3cm of W] "
                     f"{{{plain(p['image_label'])}}};")
    if plain(p["domain_note"]):
        lines.append(f"  \\node[nclabel, above=0.3cm of V] "
                     f"{{{plain(p['domain_note'])}}};")
    if plain(p["codomain_note"]):
        lines.append(f"  \\node[nclabel, above=0.3cm of W] "
                     f"{{{plain(p['codomain_note'])}}};")
    if plain(p["note"]):
        lines.append(f"  \\node[nclabel] at (0,-1.2) {{{plain(p['note'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
