#!/usr/bin/env python3
"""Energy-profile archetype (pgfplots)."""

import math

from ._util import (TemplateError, as_list, index, number, plain,
                    require)

NAME = "energy-profile"
SUMMARY = ("A reaction-coordinate vs energy diagram: a smooth polyline through "
           "given (x, E) control points for reactants, transition states and "
           "intermediates, with every point marked and labelled.")
ENGINES = ("pgfplots",)
REQUIRED = ("points",)
DEFAULTS = {"xlabel": "reaction coordinate", "ylabel": "energy",
            "title": "", "highlight": None}


def _points(raw):
    pts = as_list(raw, "points")
    if len(pts) < 2:
        raise TemplateError("points needs at least two entries")
    out = []
    for i, item in enumerate(pts):
        if isinstance(item, dict):
            x = item.get("x", i)
            e = item.get("energy", item.get("y", item.get("E")))
            if e is None:
                raise TemplateError(f"points[{i}] needs an energy value")
            out.append({"x": number(x, f"points[{i}].x"),
                        "e": number(e, f"points[{i}].energy"),
                        "label": plain(item.get("label", ""))})
        elif isinstance(item, list):
            if len(item) != 2:
                raise TemplateError(f"points[{i}] must be [x, energy]")
            out.append({"x": number(item[0], f"points[{i}].x"),
                        "e": number(item[1], f"points[{i}].energy"),
                        "label": ""})
        else:
            raise TemplateError(f"points[{i}] must be an object or [x, E]")
    for i in range(1, len(out)):
        if out[i]["x"] <= out[i - 1]["x"]:
            raise TemplateError("point x coordinates must be strictly increasing")
    return out


def _smooth_points(pts, steps=6):
    """Monotone cubic interpolation that cannot overshoot a barrier."""
    n = len(pts)
    xs = [pt["x"] for pt in pts]
    es = [pt["e"] for pt in pts]
    h = [xs[i + 1] - xs[i] for i in range(n - 1)]
    delta = [(es[i + 1] - es[i]) / h[i] for i in range(n - 1)]
    slope = [0.0] * n
    slope[0], slope[-1] = delta[0], delta[-1]
    for i in range(1, n - 1):
        if delta[i - 1] * delta[i] > 0:
            w1 = 2 * h[i] + h[i - 1]
            w2 = h[i] + 2 * h[i - 1]
            slope[i] = (w1 + w2) / (w1 / delta[i - 1] + w2 / delta[i])
    for i in range(n - 1):
        if delta[i] == 0:
            slope[i] = slope[i + 1] = 0.0
            continue
        a, b = slope[i] / delta[i], slope[i + 1] / delta[i]
        scale = a * a + b * b
        if scale > 9:
            t = 3 / math.sqrt(scale)
            slope[i] = t * a * delta[i]
            slope[i + 1] = t * b * delta[i]
    out = []
    for i in range(n - 1):
        for j in range(steps):
            t = j / steps
            t2, t3 = t * t, t * t * t
            e = ((2 * t3 - 3 * t2 + 1) * es[i]
                 + (t3 - 2 * t2 + t) * h[i] * slope[i]
                 + (-2 * t3 + 3 * t2) * es[i + 1]
                 + (t3 - t2) * h[i] * slope[i + 1])
            out.append((xs[i] + t * h[i], e))
    out.append((xs[-1], es[-1]))
    return out


def render(params, engine="pgfplots"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    require(p, *REQUIRED)
    pts = _points(p["points"])
    hi = index(p["highlight"], "highlight", len(pts))

    xs = [pt["x"] for pt in pts]
    es = [pt["e"] for pt in pts]
    xmin, xmax = min(xs), max(xs)
    emin, emax = min(es), max(es)
    pad = 0.15 * (emax - emin) if emax > emin else 1.0

    opts = ["width=11cm", "height=6.5cm", "axis lines=left",
            f"xmin={xmin - 0.6:.6g}", f"xmax={xmax + 0.6:.6g}",
            f"ymin={emin - pad:.6g}", f"ymax={emax + pad:.6g}",
            "xtick=\\empty", "ytick=\\empty", "clip=false",
            f"xlabel={{{plain(p['xlabel'])}}}",
            f"ylabel={{{plain(p['ylabel'])}}}"]
    if plain(p["title"]):
        opts.append(f"title={{{plain(p['title'])}}}")

    coords = " ".join(f"({x:.6g},{e:.6g})" for x, e in _smooth_points(pts))
    body = [f"  \\addplot[teal, very thick] coordinates {{{coords}}};"]
    for i, pt in enumerate(pts):
        if hi == i:
            body.append(f"  \\addplot[only marks, mark=*, mark size=1.6pt, "
                        f"color=amber] coordinates {{({pt['x']:.6g},"
                        f"{pt['e']:.6g})}};")
        else:
            body.append(f"  \\addplot[only marks, mark=*, mark size=1.2pt, "
                        f"color=navy] coordinates {{({pt['x']:.6g},"
                        f"{pt['e']:.6g})}};")
        if pt["label"]:
            left = pts[i - 1]["e"] if i > 0 else pt["e"]
            right = pts[i + 1]["e"] if i + 1 < len(pts) else pt["e"]
            low = pt["e"] <= left and pt["e"] <= right
            anchor = "north" if low else "south"
            body.append(
                f"  \\node[nclabel, anchor={anchor}, inner sep=1pt] at "
                f"(axis cs:{pt['x']:.6g},{pt['e']:.6g}) {{{pt['label']}}};")

    return (
        "\\begin{tikzpicture}\n"
        "\\begin{axis}[" + ", ".join(opts) + "]\n"
        + "\n".join(body) + "\n"
        "\\end{axis}\n"
        "\\end{tikzpicture}\n"
    )
