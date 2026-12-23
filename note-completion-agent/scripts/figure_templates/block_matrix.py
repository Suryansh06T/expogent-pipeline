#!/usr/bin/env python3
"""Block-matrix archetype (tikz)."""

from ._util import TemplateError, as_list, plain

NAME = "block-matrix"
SUMMARY = ("A grid of matrix cells with optional row and column labels; one "
           "cell may be highlighted to mark the block of interest.")
ENGINES = ("tikz",)
REQUIRED = ("cols", "rows")
DEFAULTS = {"blocks": [], "highlight": None,
            "cell_width": 1.9, "cell_height": 1.0}


def _grid(rows, cols, blocks):
    if not blocks:
        return [["" for _ in cols] for _ in rows]
    as_list(blocks, "blocks")
    if len(blocks) != len(rows):
        raise TemplateError("blocks row count must match rows")
    grid = []
    for i, row in enumerate(blocks):
        row = as_list(row, f"blocks[{i}]")
        if len(row) != len(cols):
            raise TemplateError(f"blocks[{i}] must have {len(cols)} cells")
        grid.append([plain(c) for c in row])
    return grid


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    rows = [plain(r) for r in as_list(p["rows"], "rows")]
    cols = [plain(c) for c in as_list(p["cols"], "cols")]
    if not rows or not cols:
        raise TemplateError("rows and cols must not be empty")
    grid = _grid(rows, cols, p["blocks"])
    hi = p.get("highlight")
    if hi is not None and (not isinstance(hi, list) or len(hi) != 2):
        raise TemplateError("highlight must be [row, col]")

    lines = [
        "\\begin{tikzpicture}[font=\\small]",
        "  \\matrix (M) [matrix of nodes, "
        "nodes={draw=slate, minimum width=%.3gcm, minimum height=%.3gcm, "
        "fill=paper, anchor=center, inner sep=2pt}, "
        "row sep=-\\pgflinewidth, column sep=-\\pgflinewidth] {"
        % (float(p["cell_width"]), float(p["cell_height"])),
    ]
    for i, row in enumerate(grid):
        cells = []
        for j, cell in enumerate(row):
            prefix = "|[nchighlight]| " if hi == [i, j] else ""
            cells.append(prefix + cell)
        lines.append("    " + " & ".join(cells) + " \\\\")
    lines.append("  };")

    for j, label in enumerate(cols):
        if label:
            lines.append(
                f"  \\node[above=2pt of M-1-{j + 1}, nclabel] {{{label}}};")
    for i, label in enumerate(rows):
        if label:
            lines.append(
                f"  \\node[left=4pt of M-{i + 1}-1, nclabel] {{{label}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
