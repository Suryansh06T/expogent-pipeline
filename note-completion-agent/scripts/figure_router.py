#!/usr/bin/env python3
"""Deterministic figure router: template inference and fuzzy library reuse.

`figure_resolve.py` owns the I/O. This module only decides *which* cheap tier a
planned figure can use:

  - an explicit `template` (the planner's first choice);
  - an inferred template whose required parameters are already present, or a
    small safe whitelist that can render a faithful generic schematic;
  - a near-duplicate entry in the shared figure library, guarded by a high
    token-Jaccard threshold so paraphrases are reused but different figures are
    not.

No model, no network. The classifier lives in `figure_audit.py` and is imported
here, so the audit's coverage estimate and the resolver's routing cannot drift.
"""

import re

from _figure_common import jaccard, signature, token_set
from figure_audit import classify
from figure_templates import catalog, get

# A fuzzy library hit must be this similar to the planned description. The
# threshold is deliberately conservative: a wrong cached figure is worse than
# one paid note-figure call.
FUZZY_THRESHOLD = 0.82
MIN_FUZZY_TOKENS = 6

# Templates with no required parameters that still produce a faithful generic
# schematic for a clear keyword match. Keep this list short and reviewed;
# templates that need the planner's labels/counts are never auto-applied.
AUTO_SAFE = {"periodic-table"}

# A generic grid can only carry a region highlight; it cannot invent a trend,
# arrow or numeric value. Auto-route only when the prose explicitly asks for a
# highlight and contains no request the template cannot satisfy.
_AUTO_SAFE_REQUIRES = ("highlight", "shaded", "tinted")
_AUTO_SAFE_BLOCKS = ("trend", "plot", "arrow", "value", "radius",
                     "electronegativity", "ionization", "graph")


def _required(name):
    return tuple(getattr(get(name), "REQUIRED", ()))


def _supports_engine(name, engine):
    return not engine or engine in getattr(get(name), "ENGINES", ())


def _present(value):
    if value is None or value == "":
        return False
    if isinstance(value, (list, dict, tuple)) and not value:
        return False
    return True


def _params_fit(name, params):
    required = _required(name)
    return all(_present(params.get(key)) for key in required)


def auto_params(fig, template):
    """Fill only parameters that can be read unambiguously from the prose."""
    params = dict(fig.get("params") or {})
    if template != "periodic-table" or params:
        return params
    text = fig.get("description", "").lower()
    # Ignore range phrases such as "groups 1-18"; they describe the axes, not
    # the highlighted region.
    text = re.sub(r"\bgroups?\s+\d+\s*[-–]\s*\d+\b", " ", text)
    text = re.sub(r"\bperiods?\s+\d+\s*[-–]\s*\d+\b", " ", text)
    groups = sorted({int(g) for g in re.findall(r"\bgroup\s+(\d{1,2})\b", text)
                     if 1 <= int(g) <= 18})
    periods = sorted({int(p) for p in
                      re.findall(r"\bperiod\s+(\d)\b", text)
                      if 1 <= int(p) <= 7})
    if groups:
        params["highlight_groups"] = groups
    if periods:
        params["highlight_periods"] = periods
    return params


def _auto_safe(description):
    text = description.lower()
    return (any(word in text for word in _AUTO_SAFE_REQUIRES)
            and not any(word in text for word in _AUTO_SAFE_BLOCKS))


def choose_template(fig):
    """Return (template_name, params, route) or None for a free-form figure."""
    engine = fig.get("engine", "")
    description = fig.get("description", "")
    params = fig.get("params") or {}
    explicit = fig.get("template", "")
    if explicit:
        return explicit, auto_params(fig, explicit), "explicit"

    candidate = classify(description)
    if candidate != "unclassified" and _supports_engine(candidate, engine):
        if params and _params_fit(candidate, params):
            return candidate, params, "inferred"
        if not params and candidate in AUTO_SAFE and _auto_safe(description):
            inferred = auto_params(fig, candidate)
            if inferred:
                return candidate, inferred, "auto"

    if params:
        fits = []
        for item in catalog():
            name = item["name"]
            required = item["required"]
            if required and _supports_engine(name, engine) \
                    and _params_fit(name, params):
                fits.append((len(required), name))
        if fits:
            fits.sort(key=lambda pair: (-pair[0], pair[1]))
            best = [name for count, name in fits if count == fits[0][0]]
            if len(best) == 1:
                return best[0], params, "inferred"
            if candidate in best:
                return candidate, params, "inferred"

    return None


def fuzzy_library_match(libdata, fig, style, threshold=FUZZY_THRESHOLD):
    """Return (key, entry, score) for a near-duplicate library entry, or None."""
    if not libdata or not fig.get("description"):
        return None
    tokens = token_set(signature(fig["description"]))
    if len(tokens) < MIN_FUZZY_TOKENS:
        return None
    engine = fig.get("engine", "")
    best = None
    for key, entry in libdata.get("entries", {}).items():
        if entry.get("engine") != engine:
            continue
        if entry.get("figstyle_version") != style:
            continue
        other = token_set(signature(entry.get("description", "")))
        if len(other) < MIN_FUZZY_TOKENS:
            continue
        score = jaccard(tokens, other)
        if score < threshold:
            continue
        if best is None or score > best[2] or (score == best[2]
                                               and key < best[0]):
            best = (key, entry, score)
    return best
