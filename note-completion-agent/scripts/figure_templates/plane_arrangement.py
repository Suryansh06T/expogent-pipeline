#!/usr/bin/env python3
"""Two planes meeting in a line archetype (tikz)."""

from ._util import TemplateError, as_list, boolean, plain

NAME = "plane-arrangement"
SUMMARY = ("Two planes drawn as coincident parallelograms that meet along a "
           "shared line, used for intersections of planes, sections and the "
           "geometry of two-dimensional subspaces.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"planes": ["$P_1$", "$P_2$"], "intersection_label": "",
            "shade": True}

# Shared edge A--B, with each plane swept to one side by an offset vector.
_A = (-2.0, -0.6)
_B = (2.0, -0.6)
_UP = (-0.6, 1.4)
_DOWN = (0.6, -1.4)


def _quad(base, offset):
    ax, ay = base
    ox, oy = offset
    return [(ax, ay), (ax + 4.0, ay), (ax + 4.0 + ox, ay + oy),
            (ax + ox, ay + oy)]


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    planes = as_list(p["planes"], "planes")
    if len(planes) != 2:
        raise TemplateError("planes must have exactly two labels")
    shade = boolean(p["shade"], "shade")

    upper = _quad(_A, _UP)
    lower = _quad(_A, _DOWN)
    lines = ["\\begin{tikzpicture}[font=\\small]"]
    if shade:
        lines.append("  \\fill[teal!10] "
                     + " -- ".join(f"({x:.3g},{y:.3g})" for x, y in upper)
                     + " -- cycle;")
        lines.append("  \\fill[amber!10] "
                     + " -- ".join(f"({x:.3g},{y:.3g})" for x, y in lower)
                     + " -- cycle;")
    lines.append("  \\draw[navy, thick] "
                 + " -- ".join(f"({x:.3g},{y:.3g})" for x, y in upper)
                 + " -- cycle;")
    lines.append("  \\draw[navy, thick] "
                 + " -- ".join(f"({x:.3g},{y:.3g})" for x, y in lower)
                 + " -- cycle;")
    lines.append(f"  \\draw[plum, very thick] ({_A[0]:.3g},{_A[1]:.3g}) -- "
                 f"({_B[0]:.3g},{_B[1]:.3g});")
    lines.append(f"  \\node[nclabel] at ({_A[0] + 2.0 + _UP[0] / 2:.3g},"
                 f"{_A[1] + _UP[1] / 2 + 0.15:.3g}) "
                 f"{{{plain(planes[0])}}};")
    lines.append(f"  \\node[nclabel] at ({_A[0] + 2.0 + _DOWN[0] / 2:.3g},"
                 f"{_A[1] + _DOWN[1] / 2 - 0.15:.3g}) "
                 f"{{{plain(planes[1])}}};")
    if plain(p["intersection_label"]):
        lines.append(f"  \\node[nclabel, anchor=south east] at "
                     f"({_B[0]:.3g},{_B[1]:.3g}) "
                     f"{{{plain(p['intersection_label'])}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
