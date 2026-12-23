#!/usr/bin/env python3
"""Lewis-dot-structure archetype (tikz).

The planner supplies the central atom, the substituents, the electron-domain
geometry and the lone-pair counts; the template places the atoms at the
canonical angles and draws bonds, lone-pair dots and formal charges. It is a
2D schematic, not a quantum-chemical calculation: geometry is chosen for
legibility, so tetrahedral centres use the usual four-corner convention.
"""

import math
import re

from ._util import (TemplateError, as_list, boolean, enum, integer, plain,
                    positive)

NAME = "lewis-structure"
SUMMARY = ("A Lewis dot structure: a central atom with substituents at a chosen "
           "geometry, single bonds, lone-pair dots on every atom and optional "
           "formal-charge labels.")
ENGINES = ("tikz",)
REQUIRED = ("central", "substituents")
DEFAULTS = {
    "geometry": "tetrahedral",
    "central_lone_pairs": 0,
    "central_charge": "",
    "radius": 1.65,
    "show_lone_pairs": True,
}

GEOMETRIES = {
    "linear": (180, 0),
    "bent": (210, 330),
    "trigonal-planar": (90, 210, 330),
    "tetrahedral": (45, 135, 225, 315),
    "trigonal-bipyramidal": (90, 210, 330, 30, 150),
}

_ELEMENT = re.compile(r"^[A-Z][a-z]?$")


def _atom(text):
    """Wrap a bare element symbol in math mode, but preserve planner LaTeX."""
    text = plain(text).strip()
    if not text:
        raise TemplateError("atom symbol must not be empty")
    if text.startswith("$") or "\\" in text or "{" in text:
        return text
    if _ELEMENT.match(text):
        return f"$\\mathrm{{{text}}}$"
    return text


def _substituents(raw):
    out = []
    for i, item in enumerate(as_list(raw, "substituents")):
        if isinstance(item, str):
            item = {"symbol": item}
        if not isinstance(item, dict):
            raise TemplateError(f"substituents[{i}] must be a string or object")
        symbol = _atom(item.get("symbol", ""))
        lone_pairs = integer(item.get("lone_pairs", 0),
                             f"substituents[{i}].lone_pairs",
                             minimum=0, maximum=4)
        charge = plain(item.get("charge", ""))
        out.append({"symbol": symbol, "lone_pairs": lone_pairs,
                    "charge": charge})
    if not out:
        raise TemplateError("substituents must not be empty")
    return out


def _angles(geometry, count):
    base = GEOMETRIES[geometry]
    if len(base) == count:
        return list(base)
    # A mismatched count is normal for a schematic (e.g. a five-coordinate
    # centre drawn in 2D); spread the substituents evenly instead of failing.
    return [90 - 360.0 * i / count for i in range(count)]


def _dot_pair(lines, cx, cy, angle):
    """Two electron dots centred on (cx, cy), perpendicular to `angle`."""
    rad = math.radians(angle)
    px, py = -math.sin(rad), math.cos(rad)
    for sign in (-1, 1):
        x = cx + sign * 0.055 * px
        y = cy + sign * 0.055 * py
        lines.append(f"  \\fill[navy] ({x:.4f},{y:.4f}) circle (0.035);")


def _lone_pairs(lines, cx, cy, angle, count, distance):
    """Draw `count` lone pairs on the outward side of an atom."""
    spreads = {
        1: (0,),
        2: (-42, 42),
        3: (-62, 0, 62),
        4: (-88, -30, 30, 88),
    }[count]
    for offset in spreads:
        rad = math.radians(angle + offset)
        x = cx + distance * math.cos(rad)
        y = cy + distance * math.sin(rad)
        _dot_pair(lines, x, y, angle + offset)


def _charge(lines, x, y, charge):
    if plain(charge):
        lines.append(
            f"  \\node[nclabel, anchor=south west, inner sep=0.5pt] at "
            f"({x + 0.12:.4f},{y + 0.10:.4f}) {{{plain(charge)}}};")


def render(params, engine="tikz"):
    if engine not in ENGINES:
        raise TemplateError(f"{NAME} only supports {ENGINES}, got {engine!r}")
    p = {**DEFAULTS, **params}
    central = _atom(p.get("central", ""))
    subs = _substituents(p["substituents"])
    geometry = enum(p["geometry"], "geometry", tuple(GEOMETRIES))
    central_pairs = integer(p["central_lone_pairs"], "central_lone_pairs",
                            minimum=0, maximum=4)
    radius = positive(p["radius"], "radius")
    show_pairs = boolean(p["show_lone_pairs"], "show_lone_pairs")
    central_charge = plain(p["central_charge"])

    angles = _angles(geometry, len(subs))
    lines = ["\\begin{tikzpicture}[font=\\small]"]

    # Bonds first, then atoms on top of the bond ends, so every bond meets a
    # clean paper-coloured label instead of running through it.
    for angle in angles:
        rad = math.radians(angle)
        x, y = radius * math.cos(rad), radius * math.sin(rad)
        lines.append(
            f"  \\draw[draw=navy, thick] (0,0) -- ({x:.4f},{y:.4f});")
    for sub, angle in zip(subs, angles):
        rad = math.radians(angle)
        x, y = radius * math.cos(rad), radius * math.sin(rad)
        lines.append(
            f"  \\node[fill=paper, inner sep=1.2pt] at ({x:.4f},{y:.4f}) "
            f"{{{sub['symbol']}}};")
        _charge(lines, x, y, sub["charge"])
        if show_pairs and sub["lone_pairs"]:
            _lone_pairs(lines, x, y, angle, sub["lone_pairs"], 0.34)

    lines.append(
        "  \\node[fill=paper, inner sep=1.2pt] at (0,0) "
        f"{{{central}}};")
    _charge(lines, 0.0, 0.0, central_charge)
    if show_pairs and central_pairs:
        # Put central lone pairs between the substituent bonds where possible.
        start = 90.0
        if len(angles) > 1:
            start = angles[0] + 180.0 / len(angles)
        for i in range(central_pairs):
            _dot_pair(lines, 0.36 * math.cos(math.radians(
                start + 360.0 * i / central_pairs)),
                0.36 * math.sin(math.radians(
                    start + 360.0 * i / central_pairs)),
                start + 360.0 * i / central_pairs)

    lines.append("\\end{tikzpicture}\n")
    return "\n".join(lines)
