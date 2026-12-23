#!/usr/bin/env python3
"""Periodic-table schematic archetype (tikz).

The template draws the familiar 18-column / 7-period grid, optionally tinting
whole groups or periods and labelling selected cells. It is deliberately a
schematic: the planner supplies the cells that matter for the exposition, while
everything else stays a neutral grid so the highlighted region reads first.
"""

from ._util import (TemplateError, as_list, boolean, integer, plain)

NAME = "periodic-table"
SUMMARY = ("An 18-column, 7-period periodic-table grid with optional highlighted "
           "groups/periods/cells and per-cell labels; useful for locating a block, "
           "group, or family without reproducing every element.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {
    "highlight_groups": [],
    "highlight_periods": [],
    "highlight_cells": [],
    "cells": [],
    "group_labels": True,
    "period_labels": True,
    "title": "",
}

GROUP_MAX = 18
PERIOD_MAX = 7


def _groups(raw, name):
    out = []
    for i, group in enumerate(as_list(raw, name)):
        out.append(integer(group, f"{name}[{i}]", minimum=1,
                           maximum=GROUP_MAX))
    return out


def _periods(raw, name):
    out = []
    for i, period in enumerate(as_list(raw, name)):
        out.append(integer(period, f"{name}[{i}]", minimum=1,
                           maximum=PERIOD_MAX))
    return out


def _cells(raw, name):
    out = []
    for i, item in enumerate(as_list(raw, name)):
        if not isinstance(item, dict):
            raise TemplateError(f"{name}[{i}] must be an object")
        group = integer(item.get("group"), f"{name}[{i}].group",
                        minimum=1, maximum=GROUP_MAX)
        period = integer(item.get("period"), f"{name}[{i}].period",
                         minimum=1, maximum=PERIOD_MAX)
        label = plain(item.get("label", ""))
        out.append({"group": group, "period": period, "label": label})
    return out


def _highlight_cells(raw, name):
    out = []
    for i, item in enumerate(as_list(raw, name)):
        if isinstance(item, dict):
            group = item.get("group")
            period = item.get("period")
        else:
            values = as_list(item, f"{name}[{i}]")
            if len(values) != 2:
                raise TemplateError(f"{name}[{i}] must be [group, period]")
            group, period = values
        out.append((integer(group, f"{name}[{i}].group", minimum=1,
                            maximum=GROUP_MAX),
                    integer(period, f"{name}[{i}].period", minimum=1,
                            maximum=PERIOD_MAX)))
    return out


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    groups = _groups(p["highlight_groups"], "highlight_groups")
    periods = _periods(p["highlight_periods"], "highlight_periods")
    cells = _cells(p["cells"], "cells")
    hcells = _highlight_cells(p["highlight_cells"], "highlight_cells")
    group_labels = boolean(p["group_labels"], "group_labels")
    period_labels = boolean(p["period_labels"], "period_labels")
    title = plain(p["title"])

    lines = ["\\begin{tikzpicture}[font=\\scriptsize]"]
    if title:
        lines.append(f"  \\node[nclabel] at (9,0.85) {{{title}}};")

    # Tint whole rows/columns first, then individual cells, then draw the grid
    # on top so the rule lines stay crisp.
    for period in periods:
        lines.append(f"  \\fill[teal!10] (0,{1 - period}) rectangle (18,{-period});")
    for group in groups:
        lines.append(f"  \\fill[amber!14] ({group - 1},-7) rectangle ({group},0);")
    for group, period in hcells:
        lines.append(
            f"  \\fill[amber!28] ({group - 1},{1 - period}) "
            f"rectangle ({group},{-period});")

    for group in range(1, GROUP_MAX + 1):
        for period in range(1, PERIOD_MAX + 1):
            lines.append(
                f"  \\draw[rule] ({group - 1},{1 - period}) "
                f"rectangle ++(1,-1);")

    if group_labels:
        for group in range(1, GROUP_MAX + 1):
            lines.append(
                f"  \\node[nclabel] at ({group - 0.5},0.28) {{{group}}};")
    if period_labels:
        for period in range(1, PERIOD_MAX + 1):
            lines.append(
                f"  \\node[nclabel] at (-0.38,{0.5 - period}) {{{period}}};")

    for cell in cells:
        if cell["label"]:
            lines.append(
                f"  \\node[font=\\tiny, align=center] at "
                f"({cell['group'] - 0.5},{0.5 - cell['period']}) "
                f"{{{cell['label']}}};")

    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
