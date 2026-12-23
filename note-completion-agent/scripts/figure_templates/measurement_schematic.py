#!/usr/bin/env python3
"""Measurement-chain schematic archetype (tikz)."""

from ._util import TemplateError, boolean, plain

NAME = "measurement-schematic"
SUMMARY = ("A state preparation, an operation box and a measurement meter on a "
           "single wire, used for measurement protocols and quantum circuits.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"state_label": "$|\\psi\\rangle$", "gate_label": "$U$",
            "meter_label": "$M$", "output_label": "outcome",
            "wire_label": "", "show_output": True}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    show_output = boolean(p["show_output"], "show_output")
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append("  \\node[nc, minimum width=0.9cm] (state) at (-2.6,0) "
                 f"{{{plain(p['state_label'])}}};")
    lines.append("  \\node[nc, minimum width=1.1cm] (gate) at (-0.3,0) "
                 f"{{{plain(p['gate_label'])}}};")
    lines.append("  \\node[nc, minimum width=1.0cm] (meter) at (2.0,0) "
                 f"{{{plain(p['meter_label'])}}};")
    lines.append("  \\draw[ncarrow] (-3.4,0) -- (state.west);")
    lines.append("  \\draw[ncarrow] (state.east) -- (gate.west);")
    lines.append("  \\draw[ncarrow] (gate.east) -- (meter.west);")
    lines.append("  \\draw[ncarrow] (meter.east) -- (3.8,0);")
    if show_output and plain(p["output_label"]):
        lines.append(f"  \\node[nclabel, above=0.25cm of meter] "
                     f"{{{plain(p['output_label'])}}};")
    if plain(p["wire_label"]):
        lines.append(f"  \\node[nclabel, below=0.25cm of gate] "
                     f"{{{plain(p['wire_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
