#!/usr/bin/env python3
"""Phase-portrait archetype (pgfplots)."""

from ._util import TemplateError, as_list, number, plain

NAME = "phase-portrait"
SUMMARY = ("A phase plane with axes through the origin, one or more solution "
           "trajectories (LaTeX expressions or explicit points) and optional "
           "marked equilibrium points.")
ENGINES = ("pgfplots",)
REQUIRED = ("curves",)
DEFAULTS = {"xlabel": "$x$", "ylabel": "$\\dot{x}$", "xmin": None, "xmax": None,
            "ymin": None, "ymax": None, "equilibria": [], "title": ""}
_COLORS = ["teal", "navy", "amber", "plum"]


def _axis_options(p):
    opts = ["width=9cm", "height=7cm", "axis lines=middle", "grid=major",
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
    for i, curve in enumerate(curves):
        if not isinstance(curve, dict):
            raise TemplateError(f"curves[{i}] must be an object")
        color = plain(curve.get("color") or _COLORS[i % len(_COLORS)])
        style = plain(curve.get("style") or "thick")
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
            if curve.get("arrow"):
                opts.append("->")
            plots.append(f"  \\addplot[{', '.join(opts)}]{{{expr}}};")

    equilibria = as_list(p["equilibria"], "equilibria")
    if equilibria:
        coords = "".join(
            "({:.6g},{:.6g})".format(number(pt[0], "eq.x"),
                                     number(pt[1], "eq.y"))
            for pt in equilibria
        )
        plots.append(
            "  \\addplot[only marks, mark=*, mark size=1.5pt, color=navy] "
            f"coordinates {{{coords}}};"
        )

    return (
        "\\begin{tikzpicture}\n"
        "\\begin{axis}[" + ", ".join(_axis_options(p)) + "]\n"
        + "\n".join(plots) + "\n"
        "\\end{axis}\n"
        "\\end{tikzpicture}\n"
    )
