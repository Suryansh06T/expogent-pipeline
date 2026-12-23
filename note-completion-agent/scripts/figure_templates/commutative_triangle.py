#!/usr/bin/env python3
"""Commutative triangle archetype (tikz-cd)."""

from ._util import TemplateError, plain, require

NAME = "commutative-triangle"
SUMMARY = ("A commutative triangle: a top object mapping to two lower objects "
           "(bl, br) with a connecting arrow along the bottom.")
ENGINES = ("tikz-cd",)
REQUIRED = ("top", "bl", "br")
DEFAULTS = {"left": "", "right": "", "bottom": "",
            "left_style": "", "right_style": "", "bottom_style": "",
            "color": ""}


def _arrow(direction, label, style, swap, color):
    opts = [direction]
    if plain(label):
        opts.append('"%s"%s' % (plain(label), "'" if swap else ""))
    if plain(color):
        opts.append(plain(color))
    if plain(style):
        opts.append(plain(style))
    return "\\arrow[" + ", ".join(opts) + "]"


def render(params, engine="tikz-cd"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    color = p["color"]
    return (
        "\\begin{tikzcd}[row sep=large, column sep=large]\n"
        f"  {plain(p['top'])} "
        f"{_arrow('dr', p['right'], p['right_style'], False, color)} "
        f"{_arrow('d', p['left'], p['left_style'], True, color)} & \\\\\n"
        f"  {plain(p['bl'])} "
        f"{_arrow('r', p['bottom'], p['bottom_style'], True, color)} "
        f"& {plain(p['br'])}\n"
        "\\end{tikzcd}\n"
    )
