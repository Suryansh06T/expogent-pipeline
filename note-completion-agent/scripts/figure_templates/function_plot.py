#!/usr/bin/env python3
"""Function/data plot archetype (pgfplots)."""

from ._util import TemplateError, as_list, number, plain

NAME = "function-plot"
SUMMARY = ("A pgfplots axis with one or more curves, each given by a LaTeX "
           "expression (with a domain) or explicit coordinate points.")
ENGINES = ("pgfplots",)
REQUIRED = ("curves",)
DEFAULTS = {"xlabel": "$x$", "ylabel": "$y$", "xmin": None, "xmax": None,
            "ymin": None, "ymax": None, "title": "", "legend": True}
_COLORS = ["teal", "navy", "amber", "plum"]


def _axis_options(p):
    opts = ["width=9cm", "height=6cm", "grid=major", "axis lines=left",
            f"xlabel={{{plain(p['xlabel'])}}}",
            f"ylabel={{{plain(p['ylabel'])}}}"]
    if plain(p["title"]):
        opts.append(f"title={{{plain(p['title'])}}}")
    for key in ("xmin", "xmax", "ymin", "ymax"):
        if p[key] is not None:
            opts.append(f"{key}={number(p[key], key):.6g}")
    return opts


def render(params, engine="pgfplots"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    curves = as_list(p["curves"], "curves")
    if not curves:
        raise TemplateError("curves must not be empty")

    plots = []
    has_legend = False
    for i, curve in enumerate(curves):
        if not isinstance(curve, dict):
            raise TemplateError(f"curves[{i}] must be an object")
        color = plain(curve.get("color") or _COLORS[i % len(_COLORS)])
        style = plain(curve.get("style") or "thick")
        label = plain(curve.get("label", ""))
        opts = [color, style]
        if "points" in curve:
            pts = as_list(curve["points"], f"curves[{i}].points")
            coords = "".join(
                "({:.6g},{:.6g})".format(number(pt[0], "point.x"),
                                         number(pt[1], "point.y"))
                for pt in pts
            )
            plots.append(f"  \\addplot[{', '.join(opts)}] coordinates {{{coords}}};")
        else:
            expr = plain(curve.get("expr", ""))
            if not expr:
                raise TemplateError(f"curves[{i}] needs 'expr' or 'points'")
            domain = curve.get("domain")
            if domain is not None:
                d = as_list(domain, f"curves[{i}].domain")
                if len(d) != 2:
                    raise TemplateError(f"curves[{i}].domain must be [a, b]")
                opts.append(f"domain={number(d[0], 'domain.lo'):.6g}:"
                            f"{number(d[1], 'domain.hi'):.6g}")
            samples = curve.get("samples")
            if samples is not None:
                opts.append(f"samples={int(samples)}")
            plots.append(f"  \\addplot[{', '.join(opts)}]{{{expr}}};")
        if label and p["legend"]:
            plots.append(f"  \\addlegendentry{{{label}}}")
            has_legend = True

    axis = _axis_options(p)
    if has_legend:
        axis.append("legend pos=north east")
    return (
        "\\begin{tikzpicture}\n"
        "\\begin{axis}[" + ", ".join(axis) + "]\n"
        + "\n".join(plots) + "\n"
        "\\end{axis}\n"
        "\\end{tikzpicture}\n"
    )
