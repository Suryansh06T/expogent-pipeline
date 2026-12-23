#!/usr/bin/env python3
"""Shared helpers for the deterministic figure archetype templates.

Templates receive planner-authored parameters (labels, counts, axis ranges)
and return a self-contained LaTeX snippet that compiles against
`scripts/tex/figstyle.tex`. They never call a model and never inspect a render:
a template is authored and compile-checked once, then reused verbatim, which is
what removes the per-figure vision/repair loop from the common case.
"""

import math


class TemplateError(ValueError):
    """A figure's `params` do not satisfy its template's contract."""


def require(params, *keys):
    missing = [k for k in keys if params.get(k) in (None, "")]
    if missing:
        raise TemplateError("missing required param(s): " + ", ".join(missing))


def number(value, name):
    """Coerce a JSON number to float, rejecting booleans and junk."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise TemplateError(f"{name} must be a number, got {value!r}")
    value = float(value)
    if not math.isfinite(value):
        raise TemplateError(f"{name} must be finite, got {value!r}")
    return value


def as_list(value, name):
    if not isinstance(value, list):
        raise TemplateError(f"{name} must be a list, got {type(value).__name__}")
    return value


def plain(value):
    """A label inserted raw into LaTeX (math is expected and allowed)."""
    return "" if value is None else str(value)


def coord(value):
    """Round floating-point trig noise (e.g. 1.2e-16) to a clean 0.0."""
    v = float(value)
    return 0.0 if abs(v) < 1e-9 else v


_VEC_KEYS = ("to", "dir", "at", "vec", "vector", "point")


def vec_to(entry, name="vector"):
    """The coordinate list of a vector entry, tolerating common key synonyms.

    Planner-authored params name a vector's tip inconsistently (`to`, `dir`,
    `at`, ...). Accept any of them, or a bare list, so a good template match
    is not lost to a key-name guess.
    """
    if isinstance(entry, dict):
        for key in _VEC_KEYS:
            if entry.get(key) is not None:
                return as_list(entry[key], f"{name}.{key}")
        raise TemplateError(f"{name} needs a direction key ({_VEC_KEYS[0]})")
    return as_list(entry, name)


def positive(value, name):
    """Coerce a JSON number and require it to be strictly positive."""
    v = number(value, name)
    if v <= 0:
        raise TemplateError(f"{name} must be > 0, got {value!r}")
    return v


def integer(value, name, minimum=None, maximum=None):
    """Require a JSON integer (booleans rejected) inside optional bounds."""
    if isinstance(value, bool) or not isinstance(value, int):
        raise TemplateError(f"{name} must be an integer, got {value!r}")
    if minimum is not None and value < minimum:
        raise TemplateError(f"{name} must be >= {minimum}, got {value!r}")
    if maximum is not None and value > maximum:
        raise TemplateError(f"{name} must be <= {maximum}, got {value!r}")
    return value


def boolean(value, name):
    """Require an actual JSON boolean rather than a truthy string/number."""
    if not isinstance(value, bool):
        raise TemplateError(f"{name} must be true or false, got {value!r}")
    return value


def index(value, name, length, allow_none=True):
    """Validate a zero-based sequence index, optionally allowing None."""
    if value is None and allow_none:
        return None
    return integer(value, name, minimum=0, maximum=length - 1)


def pair(value, name):
    """Validate a two-element numeric [a, b] parameter."""
    vals = as_list(value, name)
    if len(vals) != 2:
        raise TemplateError(f"{name} must be [a, b]")
    return number(vals[0], f"{name}[0]"), number(vals[1], f"{name}[1]")


def enum(value, name, choices):
    """Require a string parameter from a fixed set of choices."""
    if value not in choices:
        raise TemplateError(
            f"{name} must be one of {', '.join(map(repr, choices))}, "
            f"got {value!r}")
    return value
