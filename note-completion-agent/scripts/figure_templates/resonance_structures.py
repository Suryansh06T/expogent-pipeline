#!/usr/bin/env python3
"""Resonance-structures archetype (tikz)."""

from ._util import (TemplateError, as_list, boolean, index, plain,
                    require)

NAME = "resonance-structures"
SUMMARY = ("A row of two to four resonance structures joined by long "
           "double-headed resonance arrows, each with an optional caption and "
           "any one highlighted.")
ENGINES = ("tikz",)
REQUIRED = ("structures",)
DEFAULTS = {"captions": [], "highlight": None, "arrow_label": "",
            "boxed": True}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    structures = [plain(x) for x in as_list(p["structures"], "structures")]
    if not 2 <= len(structures) <= 4:
        raise TemplateError("structures needs between 2 and 4 entries")
    captions = [plain(x) for x in as_list(p["captions"], "captions")]
    if captions and len(captions) != len(structures):
        raise TemplateError("captions must match structures in length")
    hi = index(p["highlight"], "highlight", len(structures))
    boxed = boolean(p["boxed"], "boxed")
    arrow_label = plain(p["arrow_label"])

    arrow_opts = "{Latex[length=2mm]}-{Latex[length=2mm]}"
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    cell = 4.4
    for i, lab in enumerate(structures):
        x = i * cell
        style = "nchighlight" if hi == i else ("nc" if boxed else "")
        node = f"\\node[{style}] (r{i}) at ({x:.3g},0) {{{lab}}};" if boxed \
            else f"\\node (r{i}) at ({x:.3g},0) {{{lab}}};"
        lines.append("  " + node)
        if captions and captions[i]:
            lines.append(f"  \\node[nclabel, below=4pt] at ({x:.3g},-0.9) "
                         f"{{{captions[i]}}};")
    for i in range(len(structures) - 1):
        x0 = i * cell + 1.5
        x1 = (i + 1) * cell - 1.5
        mid = f"({(x0 + x1) / 2:.3g},0)"
        lines.append(
            f"  \\draw[ncaccent, {arrow_opts}] "
            f"({x0:.3g},0) -- ({x1:.3g},0);")
        if arrow_label:
            lines.append(f"  \\node[nclabel, above=1pt] at {mid} "
                         f"{{{arrow_label}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
