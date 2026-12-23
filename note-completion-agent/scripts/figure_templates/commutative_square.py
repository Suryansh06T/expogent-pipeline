#!/usr/bin/env python3
"""Commutative square archetype (tikz-cd)."""

from ._util import TemplateError, plain, require

NAME = "commutative-square"
SUMMARY = ("A commutative square: four corner objects (tl, tr, bl, br) linked "
           "by four labelled arrows (top, right, bottom, left).")
ENGINES = ("tikz-cd",)
REQUIRED = ("tl", "tr", "bl", "br")
DEFAULTS = {"top": "", "right": "", "bottom": "", "left": "",
            "top_style": "", "right_style": "", "bottom_style": "",
            "left_style": "", "color": ""}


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

    def a(direction, key, style_key, swap):
        return _arrow(direction, p[key], p[style_key], swap, color)

    return (
        "\\begin{tikzcd}[row sep=large, column sep=large]\n"
        f"  {plain(p['tl'])} {a('r', 'top', 'top_style', False)} "
        f"{a('d', 'left', 'left_style', True)} & "
        f"{plain(p['tr'])} {a('d', 'right', 'right_style', False)} \\\\\n"
        f"  {plain(p['bl'])} {a('r', 'bottom', 'bottom_style', True)} "
        f"& {plain(p['br'])}\n"
        "\\end{tikzcd}\n"
    )
