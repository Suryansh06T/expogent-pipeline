#!/usr/bin/env python3
"""Potential-well curve archetype (pgfplots)."""

from ._util import TemplateError, as_list, number, plain, require

NAME = "potential-curve"
SUMMARY = ("A potential-energy curve V(x) with optional horizontal energy "
           "levels drawn as dashed lines, e.g. bound states in a well.")
ENGINES = ("pgfplots",)
REQUIRED = ("expr",)
DEFAULTS = {"domain": [-3.0, 3.0], "energy": [], "energy_label": "$E$",
            "xlabel": "$x$", "ylabel": "$V(x)$", "xmin": None, "xmax": None,
            "ymin": None, "ymax": None, "label": ""}


def render(params, engine="pgfplots"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, "expr")
    domain = as_list(p["domain"], "domain")
    if len(domain) != 2:
        raise TemplateError("domain must be [a, b]")
    lo = number(domain[0], "domain.lo")
    hi = number(domain[1], "domain.hi")
    xmin = number(p["xmin"], "xmin") if p["xmin"] is not None else lo
    xmax = number(p["xmax"], "xmax") if p["xmax"] is not None else hi

    opts = ["width=9cm", "height=6.5cm", "grid=major", "samples=160",
            f"domain={lo:.6g}:{hi:.6g}",
            f"xlabel={{{plain(p['xlabel'])}}}",
            f"ylabel={{{plain(p['ylabel'])}}}"]
    for key, val in (("xmin", p["xmin"]), ("xmax", p["xmax"]),
                     ("ymin", p["ymin"]), ("ymax", p["ymax"])):
        if val is not None:
            opts.append(f"{key}={number(val, key):.6g}")
    if plain(p["label"]):
        opts.append("legend pos=north east")

    plots = [f"  \\addplot[teal, thick]{{{plain(p['expr'])}}};"]
    if plain(p["label"]):
        plots.append(f"  \\addlegendentry{{{plain(p['label'])}}};")
    for i, e in enumerate(as_list(p["energy"], "energy")):
        ev = number(e, "energy")
        plots.append(
            f"  \\draw[slate, dashed] (axis cs:{xmin:.6g},{ev:.6g}) -- "
            f"(axis cs:{xmax:.6g},{ev:.6g}) "
            f"node[right, nclabel] {{{plain(p['energy_label'])}$_{i + 1}$}};")

    return (
        "\\begin{tikzpicture}\n"
        "\\begin{axis}[" + ", ".join(opts) + "]\n"
        + "\n".join(plots) + "\n"
        "\\end{axis}\n"
        "\\end{tikzpicture}\n"
    )
