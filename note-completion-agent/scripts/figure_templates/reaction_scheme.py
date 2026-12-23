#!/usr/bin/env python3
"""Reaction-scheme archetype (tikz)."""

from ._util import (TemplateError, as_list, boolean, index, plain,
                    require)

NAME = "reaction-scheme"
SUMMARY = ("A chemical reaction drawn left to right: reactants joined by '+' "
           "to an arrow labelled with reagents/conditions over (and optionally "
           "below) it, then products joined by '+' with an optional extra "
           "reagent.")
ENGINES = ("tikz",)
REQUIRED = ("reactants", "products")
DEFAULTS = {"conditions": "", "conditions_below": "", "right_add": "",
            "highlight": None, "vertical": False}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    reactants = [plain(x) for x in as_list(p["reactants"], "reactants")]
    products = [plain(x) for x in as_list(p["products"], "products")]
    if not reactants or not products:
        raise TemplateError("reactants and products must not be empty")
    vertical = boolean(p["vertical"], "vertical")

    # Build the ordered species list: reactants, then products, then the
    # optional extra reagent appended to the product side by a '+'.
    species = [(lab, "reactant") for lab in reactants]
    species += [(lab, "product") for lab in products]
    if plain(p["right_add"]):
        species.append((plain(p["right_add"]), "add"))
    hi = index(p["highlight"], "highlight", len(species))

    n_react = len(reactants)
    step = 2.6
    # Column positions: a gap of one cell holds the reaction arrow.
    positions = []
    for k in range(len(species)):
        if k < n_react:
            positions.append(k)
        else:
            positions.append(k + 1)

    def style_of(i):
        return "nchighlight" if hi == i else "nc"

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    if not vertical:
        for i, (lab, _kind) in enumerate(species):
            x = positions[i] * step
            lines.append(
                f"  \\node[{style_of(i)}] (sp{i}) at ({x:.3g},0) {{{lab}}};")
        for i in range(len(species) - 1):
            # no '+' across the arrow gap (between last reactant and first
            # product); a '+' joins everything else on the same side.
            if i == n_react - 1:
                continue
            x = (positions[i] + 0.5) * step
            lines.append(f"  \\node[nclabel] at ({x:.3g},0) {{$+$}};")
        x0 = (positions[n_react - 1] + 0.5) * step
        x1 = (positions[n_react] - 0.5) * step
        _arrow(lines, x0, 0.0, x1, 0.0, plain(p["conditions"]),
               plain(p["conditions_below"]), horizontal=True)
    else:
        vstep = 1.6
        for i, (lab, _kind) in enumerate(species):
            y = -positions[i] * vstep
            lines.append(
                f"  \\node[{style_of(i)}] (sp{i}) at (0,{y:.3g}) {{{lab}}};")
        for i in range(len(species) - 1):
            if i == n_react - 1:
                continue
            y = -(positions[i] + 0.5) * vstep
            lines.append(f"  \\node[nclabel] at (0,{y:.3g}) {{$+$}};")
        y0 = -(positions[n_react - 1] + 0.5) * vstep
        y1 = -(positions[n_react] - 0.5) * vstep
        _arrow(lines, 0.0, y0, 0.0, y1, plain(p["conditions"]),
               plain(p["conditions_below"]), horizontal=False)
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)


def _arrow(lines, x0, y0, x1, y1, cond, below, horizontal):
    lines.append(f"  \\draw[ncarrow] ({x0:.3g},{y0:.3g}) -- ({x1:.3g},{y1:.3g});")
    mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if cond:
        anchor = "above" if horizontal else "right"
        lines.append(f"  \\node[nclabel, {anchor}] at ({mx:.3g},{my:.3g}) "
                     f"{{{cond}}};")
    if below:
        anchor = "below" if horizontal else "left"
        lines.append(f"  \\node[nclabel, {anchor}] at ({mx:.3g},{my:.3g}) "
                     f"{{{below}}};")
