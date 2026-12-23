#!/usr/bin/env python3
"""Composition row archetype (tikz-cd)."""

from ._util import TemplateError, as_list, number, plain, require

NAME = "composition-row"
SUMMARY = ("A horizontal chain of composable maps A --f--> B --g--> C ... "
           "with an optional bent composite arrow, used for composition, "
           "sequences and exactness pictures.")
ENGINES = ("tikz-cd",)
REQUIRED = ("objects", "maps")
DEFAULTS = {"composite": "", "bend": 25}


def render(params, engine="tikz-cd"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    bend = number(p["bend"], "bend")
    objects = as_list(p["objects"], "objects")
    maps = as_list(p["maps"], "maps")
    if len(objects) < 2:
        raise TemplateError("objects needs at least two entries")
    if len(maps) != len(objects) - 1:
        raise TemplateError("maps must have exactly len(objects)-1 entries")
    n = len(objects) - 1

    cells = []
    for i, obj in enumerate(objects):
        cell = plain(obj)
        if i < n:
            cell += ' \\arrow[r, "' + plain(maps[i]) + '"]'
        if i == 0 and plain(p["composite"]):
            if n < 2:
                raise TemplateError("composite needs at least three objects")
            comp = plain(p["composite"])
            label = '"{%s}"' % comp if "," in comp else '"%s"' % comp
            cell += (' \\arrow[' + "r" * n + ", bend right="
                     + f"{bend:.3g}" + ", " + label + "]")
        cells.append(cell)
    body = " & ".join(cells)
    return ("\\begin{tikzcd}[row sep=large, column sep=large]\n"
            f"  {body}\n"
            "\\end{tikzcd}\n")
