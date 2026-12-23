#!/usr/bin/env python3
"""Rectangular commuting-diagram grid archetype (tikz)."""

from ._util import TemplateError, as_list, plain, positive, require

NAME = "commutative-grid"
SUMMARY = ("A rectangular grid of objects with horizontal and vertical arrows "
           "and optional diagonal composites, used for commuting diagrams "
           "larger than a single square.")
ENGINES = ("tikz",)
REQUIRED = ("nodes",)
DEFAULTS = {"h_labels": [], "v_labels": [], "diagonal": "",
            "column_sep": 3.0, "row_sep": 2.0}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    rows = as_list(p["nodes"], "nodes")
    if not rows or not all(isinstance(row, list) for row in rows):
        raise TemplateError("nodes must be a non-empty list of rows")
    nrows, ncols = len(rows), len(rows[0])
    if ncols < 2 or not all(len(row) == ncols for row in rows):
        raise TemplateError("nodes must be a rectangular grid with >= 2 columns")
    if nrows < 2:
        raise TemplateError("nodes needs at least two rows")

    hlabels = as_list(p["h_labels"], "h_labels")
    if not hlabels:
        hlabels = [[""] * (ncols - 1) for _ in range(nrows)]
    if (len(hlabels) != nrows
            or any(not isinstance(row, list) or len(row) != ncols - 1
                   for row in hlabels)):
        raise TemplateError("h_labels must be rows x (columns-1)")

    vlabels = as_list(p["v_labels"], "v_labels")
    if not vlabels:
        vlabels = [[""] * ncols for _ in range(nrows - 1)]
    if (len(vlabels) != nrows - 1
            or any(not isinstance(row, list) or len(row) != ncols
                   for row in vlabels)):
        raise TemplateError("v_labels must be (rows-1) x columns")

    csep = positive(p["column_sep"], "column_sep")
    rsep = positive(p["row_sep"], "row_sep")
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    for r, row in enumerate(rows):
        for c, node in enumerate(row):
            lines.append(f"  \\node[nc] (n{r}{c}) at ({c * csep:.3g},"
                         f"{-r * rsep:.3g}) {{{plain(node)}}};")
    for r in range(nrows):
        for c in range(ncols - 1):
            label = plain(hlabels[r][c])
            node = f" node[above, nclabel] {{{label}}}" if label else ""
            lines.append(f"  \\draw[ncarrow] (n{r}{c}.east) --{node} "
                         f"(n{r}{c + 1}.west);")
    for r in range(nrows - 1):
        for c in range(ncols):
            label = plain(vlabels[r][c])
            node = f" node[right, nclabel] {{{label}}}" if label else ""
            lines.append(f"  \\draw[ncarrow] (n{r}{c}.south) --{node} "
                         f"(n{r + 1}{c}.north);")
    if plain(p["diagonal"]):
        lines.append(f"  \\draw[ncarrow, teal, bend right=18] (n00.south east) "
                     f"-- node[midway, nclabel] {{{plain(p['diagonal'])}}} "
                     f"(n{nrows - 1}{ncols - 1}.north west);")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
