#!/usr/bin/env python3
"""Spacetime light-cone (1+1D) archetype (tikz)."""

from ._util import (TemplateError, as_list, boolean, number, plain,
                    positive)

NAME = "spacetime-lightcone"
SUMMARY = ("A light cone in 1+1D Minkowski spacetime: t and x axes with the "
           "future and past null cones opened at the given slope, optionally "
           "with a labelled event and shaded cone interiors.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"apex": "$O$", "t_label": "$t$", "x_label": "$x$", "slope": 1.0,
            "reach": 2.2, "future_label": "", "past_label": "",
            "event": "", "event_at": [1.0, 1.6], "shade": True,
            "worldline_x": None, "worldline_label": "",
            "retarded_event": "", "retarded_at": [], "light_ray": True}


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    slope = positive(p["slope"], "slope")
    reach = positive(p["reach"], "reach")
    shade = boolean(p["shade"], "shade")
    light_ray = boolean(p["light_ray"], "light_ray")
    worldline_x = p["worldline_x"]
    if worldline_x is not None:
        worldline_x = number(worldline_x, "worldline_x")
    xmax = reach
    tmax = slope * reach
    if worldline_x is not None and abs(worldline_x) > xmax:
        raise TemplateError("worldline_x must lie within [-reach, reach]")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    lines.append(f"  \\draw[ncarrow] (0,{-tmax:.3g}) -- (0,{tmax:.3g}) "
                 f"node[right, nclabel] {{{plain(p['t_label'])}}};")
    lines.append(f"  \\draw[ncarrow] ({-xmax:.3g},0) -- ({xmax:.3g},0) "
                 f"node[below right, nclabel] {{{plain(p['x_label'])}}};")
    if shade:
        lines.append(f"  \\fill[teal!8] (0,0) -- ({xmax:.3g},{tmax:.3g}) -- "
                     f"(0,{tmax:.3g}) -- ({-xmax:.3g},{tmax:.3g}) -- cycle;")
        lines.append(f"  \\fill[plum!8] (0,0) -- ({xmax:.3g},{-tmax:.3g}) -- "
                     f"(0,{-tmax:.3g}) -- ({-xmax:.3g},{-tmax:.3g}) -- cycle;")
    lines.append(f"  \\draw[teal, thick] ({-xmax:.3g},{-tmax:.3g}) -- (0,0) -- "
                 f"({xmax:.3g},{tmax:.3g});")
    lines.append(f"  \\draw[plum, thick] ({-xmax:.3g},{tmax:.3g}) -- (0,0) -- "
                 f"({xmax:.3g},{-tmax:.3g});")
    lines.append("  \\fill[slate] (0,0) circle (0.045);")
    if plain(p["apex"]):
        lines.append(f"  \\node[nclabel, below left] at (0,0) "
                     f"{{{plain(p['apex'])}}};")
    if plain(p["future_label"]):
        lines.append(f"  \\node[nclabel, anchor=west] at ({0.5 * xmax:.3g},"
                     f"{0.75 * tmax:.3g}) {{{plain(p['future_label'])}}};")
    if plain(p["past_label"]):
        lines.append(f"  \\node[nclabel, anchor=west] at ({0.5 * xmax:.3g},"
                     f"{-0.75 * tmax:.3g}) {{{plain(p['past_label'])}}};")
    if worldline_x is not None:
        lines.append(f"  \\draw[slate, dashed] ({worldline_x:.3g},{-tmax:.3g}) -- "
                     f"({worldline_x:.3g},{tmax:.3g});")
        if plain(p["worldline_label"]):
            lines.append(f"  \\node[nclabel, anchor=south] at "
                         f"({worldline_x:.3g},{tmax:.3g}) "
                         f"{{{plain(p['worldline_label'])}}};")
    event_at = None
    if plain(p["event"]):
        at = as_list(p["event_at"], "event_at")
        if len(at) != 2:
            raise TemplateError("event_at must be [x, t]")
        event_at = (number(at[0], "event_at[0]"),
                    number(at[1], "event_at[1]"))
    if plain(p["event"]):
        ex, et = event_at
        lines.append(f"  \\fill[amber] ({ex:.3g},{et:.3g}) circle (0.05);")
        lines.append(f"  \\node[nclabel, anchor=west] at ({ex + 0.12:.3g},"
                     f"{et:.3g}) {{{plain(p['event'])}}};")
    if plain(p["retarded_event"]):
        at = as_list(p["retarded_at"], "retarded_at")
        if len(at) != 2:
            raise TemplateError("retarded_at must be [x, t]")
        rx = number(at[0], "retarded_at[0]")
        rt = number(at[1], "retarded_at[1]")
        lines.append(f"  \\fill[plum] ({rx:.3g},{rt:.3g}) circle (0.05);")
        lines.append(f"  \\node[nclabel, anchor=east] at ({rx - 0.12:.3g},"
                     f"{rt:.3g}) {{{plain(p['retarded_event'])}}};")
        if light_ray and event_at is not None:
            lines.append(f"  \\draw[amber, thick, dashed] ({rx:.3g},{rt:.3g}) -- "
                         f"({event_at[0]:.3g},{event_at[1]:.3g});")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
