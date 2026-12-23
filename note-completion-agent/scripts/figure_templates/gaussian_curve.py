#!/usr/bin/env python3
"""Gaussian / normal distribution archetype (pgfplots)."""

from ._util import TemplateError, as_list, number, plain

NAME = "gaussian-curve"
SUMMARY = ("A normal distribution curve with mean mu and standard deviation "
           "sigma, with an optional shaded interval and a legend label.")
ENGINES = ("pgfplots",)
REQUIRED = ()
DEFAULTS = {"mu": 0.0, "sigma": 1.0, "shade": None, "xlabel": "$x$",
            "ylabel": "$p(x)$", "label": "", "domain": None, "samples": 160}


def render(params, engine="pgfplots"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    mu = number(p["mu"], "mu")
    sigma = number(p["sigma"], "sigma")
    if sigma <= 0:
        raise TemplateError("sigma must be > 0")
    samples = int(number(p["samples"], "samples"))
    if p["domain"] is not None:
        d = as_list(p["domain"], "domain")
        if len(d) != 2:
            raise TemplateError("domain must be [a, b]")
        lo, hi = number(d[0], "domain.lo"), number(d[1], "domain.hi")
    else:
        lo, hi = mu - 4 * sigma, mu + 4 * sigma
    expr = f"exp(-((x-({mu:.6g}))^2)/(2*({sigma:.6g})^2))"

    opts = ["width=9cm", "height=6cm", "grid=major", "axis lines=left",
            f"samples={samples}", f"domain={lo:.6g}:{hi:.6g}",
            f"xmin={lo:.6g}", f"xmax={hi:.6g}", "ymin=0",
            f"xlabel={{{plain(p['xlabel'])}}}",
            f"ylabel={{{plain(p['ylabel'])}}}"]
    if plain(p["label"]):
        opts.append("legend pos=north east")

    plots = []
    shade = p["shade"]
    if shade is not None:
        s = as_list(shade, "shade")
        if len(s) != 2:
            raise TemplateError("shade must be [a, b]")
        a, b = number(s[0], "shade.lo"), number(s[1], "shade.hi")
        plots.append(
            f"  \\addplot[teal!20, draw=none, domain={a:.6g}:{b:.6g}, "
            f"samples={samples}] {{{expr}}} \\closedcycle;")
    plots.append(f"  \\addplot[teal, very thick] {{{expr}}};")
    if plain(p["label"]):
        plots.append(f"  \\addlegendentry{{{plain(p['label'])}}};")

    return (
        "\\begin{tikzpicture}\n"
        "\\begin{axis}[" + ", ".join(opts) + "]\n"
        + "\n".join(plots) + "\n"
        "\\end{axis}\n"
        "\\end{tikzpicture}\n"
    )
