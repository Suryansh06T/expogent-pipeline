#!/usr/bin/env python3
"""System-bath coupling archetype (tikz)."""

from ._util import TemplateError, number, plain

NAME = "reservoir-bath"
SUMMARY = ("A small system box coupled to a large reservoir/bath box by one "
           "or two exchange arrows, with an optional coupling label.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"system_label": "System", "bath_label": "Reservoir",
            "coupling": "", "bidirectional": True, "system_width": 1.8,
            "bath_width": 2.4, "gap": 1.6, "label": ""}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    sw = number(p["system_width"], "system_width")
    bw = number(p["bath_width"], "bath_width")
    gap = number(p["gap"], "gap")
    x_sys = -(gap + sw) / 2.0
    x_bath = (gap + bw) / 2.0

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(
        f"  \\node[nc, minimum width={sw:.3g}cm, minimum height=1.1cm] (sys) "
        f"at ({x_sys:.3g},0) {{{plain(p['system_label'])}}};")
    lines.append(
        f"  \\node[nc, minimum width={bw:.3g}cm, minimum height=1.6cm] (bath) "
        f"at ({x_bath:.3g},0) {{{plain(p['bath_label'])}}};")
    if p["bidirectional"]:
        lines.append("  \\draw[ncarrow] ([yshift=4pt]sys.east) -- ([yshift=4pt]bath.west);")
        lines.append("  \\draw[ncarrow] ([yshift=-4pt]bath.west) -- ([yshift=-4pt]sys.east);")
    else:
        lines.append("  \\draw[ncarrow] (sys.east) -- (bath.west);")
    if plain(p["coupling"]):
        lines.append(
            f"  \\node[nclabel] at ({(x_sys + sw / 2 + x_bath - bw / 2) / 2:.3g},0.75) "
            f"{{{plain(p['coupling'])}}};")
    if plain(p["label"]):
        lines.append(f"  \\node[nclabel] at (0,-1.5) {{{plain(p['label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
