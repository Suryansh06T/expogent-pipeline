#!/usr/bin/env python3
"""Functional-group archetype (tikz)."""

from ._util import TemplateError, boolean, plain, require

NAME = "functional-group"
SUMMARY = ("A drawn molecule fragment with one highlighted reactive atom or "
           "bond, annotated by a curly arrow toward a reagent and an optional "
           "note, used to introduce a functional group and its reactivity.")
ENGINES = ("tikz",)
REQUIRED = ("fragment", "site", "reagent")
DEFAULTS = {"note": "", "highlight": True}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    fragment = plain(p["fragment"])
    site = plain(p["site"])
    reagent = plain(p["reagent"])
    note = plain(p["note"])
    highlight = boolean(p["highlight"], "highlight")

    site_box = "nchighlight" if highlight else "nc"
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    # Fragment drawn as a boxed label on the left.
    lines.append(f"  \\node[nc] (frag) at (0,0) {{{fragment}}};")
    # The reactive site, highlighted, at mid-right of the fragment.
    lines.append(f"  \\node[{site_box}, right=0.8cm of frag] (site) {{{site}}};")
    # The reagent on the far right.
    lines.append(f"  \\node[nc, right=1.4cm of site] (reag) {{{reagent}}};")
    # A curved (curly) arrow from the site toward the reagent.
    lines.append("  \\draw[ncaccent, ->, >={Latex[length=2mm]}, "
                 "out=35, in=145] (site.east) to (reag.west);")
    if note:
        lines.append(f"  \\node[nclabel, below=2pt] at (site.south) "
                     f"{{{note}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
