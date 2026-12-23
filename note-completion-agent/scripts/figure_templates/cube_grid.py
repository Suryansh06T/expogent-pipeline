#!/usr/bin/env python3
"""Cubic grid / lattice archetype (tikz)."""

import math

from ._util import TemplateError, as_list, number, plain

NAME = "cube-grid"
SUMMARY = ("A regular nx-by-ny-by-nz cubic lattice drawn in isometric view, "
           "with labelled axes and an optional highlighted lattice site.")
ENGINES = ("tikz",)
REQUIRED = ()
DEFAULTS = {"nx": 2, "ny": 2, "nz": 2, "size": 1.0, "highlight": None,
            "xlabel": "$x$", "ylabel": "$y$", "zlabel": "$z$"}
_EX = (math.cos(math.radians(-30)), math.sin(math.radians(-30)))
_EY = (math.cos(math.radians(210)), math.sin(math.radians(210)))
_EZ = (0.0, 1.0)


def _p(i, j, k, s):
    return (s * (i * _EX[0] + j * _EY[0] + k * _EZ[0]),
            s * (i * _EX[1] + j * _EY[1] + k * _EZ[1]))


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    nx = int(number(p["nx"], "nx"))
    ny = int(number(p["ny"], "ny"))
    nz = int(number(p["nz"], "nz"))
    for name, val in (("nx", nx), ("ny", ny), ("nz", nz)):
        if val < 1:
            raise TemplateError(f"{name} must be >= 1")
    s = number(p["size"], "size")
    hi = p["highlight"]
    if hi is not None:
        hi = as_list(hi, "highlight")
        if len(hi) != 3 or not all(isinstance(v, int) for v in hi):
            raise TemplateError("highlight must be [i, j, k]")

    lines = ["\\begin{tikzpicture}[font=\\small]"]
    rng = [range(nx + 1), range(ny + 1), range(nz + 1)]
    # lattice bonds along each axis
    for i in rng[0]:
        for j in rng[1]:
            for k in rng[2]:
                x, y = _p(i, j, k, s)
                if i < nx:
                    x2, y2 = _p(i + 1, j, k, s)
                    lines.append(f"  \\draw[rule, thin] ({x:.3g},{y:.3g}) -- ({x2:.3g},{y2:.3g});")
                if j < ny:
                    x2, y2 = _p(i, j + 1, k, s)
                    lines.append(f"  \\draw[rule, thin] ({x:.3g},{y:.3g}) -- ({x2:.3g},{y2:.3g});")
                if k < nz:
                    x2, y2 = _p(i, j, k + 1, s)
                    lines.append(f"  \\draw[rule, thin] ({x:.3g},{y:.3g}) -- ({x2:.3g},{y2:.3g});")
    # sites
    for i in rng[0]:
        for j in rng[1]:
            for k in rng[2]:
                x, y = _p(i, j, k, s)
                if hi == [i, j, k]:
                    lines.append(f"  \\fill[amber] ({x:.3g},{y:.3g}) circle (2.1pt);")
                else:
                    lines.append(f"  \\fill[slate] ({x:.3g},{y:.3g}) circle (1.2pt);")
    # axes
    xa = _p(nx * 0.55 + 0.4, 0, 0, s)
    yb = _p(0, ny * 0.55 + 0.4, 0, s)
    zc = _p(0, 0, nz * 0.55 + 0.4, s)
    for (dx, dy), label in ((xa, p["xlabel"]), (yb, p["ylabel"]), (zc, p["zlabel"])):
        lines.append(f"  \\draw[ncarrow] (0,0) -- ({dx:.3g},{dy:.3g}) "
                     f"node[below right, nclabel] {{{plain(label)}}};")
    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
