#!/usr/bin/env python3
"""Band dispersion curve archetype (pgfplots)."""

from ._util import TemplateError, as_list, number, plain

NAME = "dispersion-curve"
SUMMARY = ("One or more energy-band dispersion curves E(k) given by LaTeX "
           "expressions or coordinate points, with an optional Fermi level.")
ENGINES = ("pgfplots",)
REQUIRED = ("curves",)
DEFAULTS = {"xlabel": "$k$", "ylabel": "$E$", "fermi": None,
            "fermi_label": "$E_F$", "xmin": None, "xmax": None, "ymin": None,
            "ymax": None, "title": ""}
_COLORS = ["teal", "navy", "amber", "plum"]


def render(params, engine="pgfplots"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    curves = as_list(p["curves"], "curves")
    if not curves:
        raise TemplateError("curves must not be empty")

    opts = ["width=9cm", "height=6cm", "grid=major", "axis lines=left",
            f"xlabel={{{plain(p['xlabel'])}}}",
            f"ylabel={{{plain(p['ylabel'])}}}"]
    if plain(p["title"]):
        opts.append(f"title={{{plain(p['title'])}}}")
    for key in ("xmin", "xmax", "ymin", "ymax"):
        if p[key] is not None:
            opts.append(f"{key}={number(p[key], key):.6g}")

    plots = []
    has_legend = False
    for i, curve in enumerate(curves):
        if not isinstance(curve, dict):
            raise TemplateError(f"curves[{i}] must be an object")
        color = plain(curve.get("color") or _COLORS[i % len(_COLORS)])
        style = plain(curve.get("style") or "thick")
        label = plain(curve.get("label", ""))
        copts = [color, style]
        if "points" in curve:
            pts = as_list(curve["points"], f"curves[{i}].points")
            coords = "".join(
                "({:.6g},{:.6g})".format(number(pt[0], "point.x"),
                                         number(pt[1], "point.y"))
                for pt in pts
            )
            plots.append(f"  \\addplot[{', '.join(copts)}] coordinates {{{coords}}};")
        else:
            expr = plain(curve.get("expr", ""))
            if not expr:
                raise TemplateError(f"curves[{i}] needs 'expr' or 'points'")
            domain = curve.get("domain")
            if domain is not None:
                d = as_list(domain, f"curves[{i}].domain")
                if len(d) != 2:
                    raise TemplateError(f"curves[{i}].domain must be [a, b]")
                copts.append(f"domain={number(d[0], 'domain.lo'):.6g}:"
                             f"{number(d[1], 'domain.hi'):.6g}")
            if curve.get("samples") is not None:
                copts.append(f"samples={int(curve['samples'])}")
            plots.append(f"  \\addplot[{', '.join(copts)}]{{{expr}}};")
        if label:
            plots.append(f"  \\addlegendentry{{{label}}}")
            has_legend = True

    if p["fermi"] is not None:
        ef = number(p["fermi"], "fermi")
        lo = number(p["xmin"], "xmin") if p["xmin"] is not None else None
        hi = number(p["xmax"], "xmax") if p["xmax"] is not None else None
        if lo is None or hi is None:
            raise TemplateError("fermi requires xmin and xmax to be set")
        plots.append(
            f"  \\draw[slate, dashed] (axis cs:{lo:.6g},{ef:.6g}) -- "
            f"(axis cs:{hi:.6g},{ef:.6g}) "
            f"node[right, nclabel] {{{plain(p['fermi_label'])}}};")

    if has_legend:
        opts.append("legend pos=north east")
    return (
        "\\begin{tikzpicture}\n"
        "\\begin{axis}[" + ", ".join(opts) + "]\n"
        + "\n".join(plots) + "\n"
        "\\end{axis}\n"
        "\\end{tikzpicture}\n"
    )
