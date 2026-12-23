#!/usr/bin/env python3
"""Shared, dependency-free helpers for the figure library and figure stage.

`signature()` canonicalizes a figure `description` into an order-insensitive
bag of words so two specs that differ only in labels, values, or phrasing
collide. `reuse_key()` folds that signature together with the figure engine and
the current `figstyle` version into the stable lookup key a shared figure
library is indexed by. Bumping the style (colors, tikz styles, matplotlib
rcParams) changes every key, so stale assets can never be served silently.

Only the deterministic string/hash logic lives here -- no LLM, no network --
so `figure_audit.py`, `figure_library.py`, and `figure_resolve.py` share one
definition and cannot drift.
"""

import hashlib
import re
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
_STYLE_FILES = (SCRIPTS / "tex" / "figstyle.tex", SCRIPTS / "figstyle.py")

# Words too generic to help cluster or identify a spec; dropped before
# signature matching. Keep in sync with the style vocabulary, not the content.
STOP = {
    "a", "an", "the", "of", "to", "with", "and", "or", "in", "on", "at",
    "for", "as", "is", "are", "be", "by", "from", "into", "each", "two",
    "one", "three", "its", "their", "this", "that", "these", "those", "it",
    "them", "then", "than", "there", "here", "which", "where", "when",
    "draw", "drawn", "show", "shown", "plot", "plotted", "display",
    "label", "labelled", "labeled", "mark", "marked", "indicate",
    "figure", "diagram", "panel", "panels", "shown", "depict", "depicts",
    "sketch", "schematic", "standard", "simple", "small", "large",
    "left", "right", "top", "bottom", "above", "below", "between", "over",
    "under", "side", "sides", "row", "column", "box", "boxes",
    "using", "use", "used", "along", "across", "through", "against",
}


def signature(description):
    """Order-insensitive bag-of-words signature for a figure description.

    Numbers become `#` so the same shape with different labels/values still
    collides; LaTeX commands and punctuation are dropped; generic verbs and
    positional words are removed (see `STOP`).
    """
    text = (description or "").lower()
    text = re.sub(r"\\[a-zA-Z]+\*?", " ", text)
    text = re.sub(r"[${}\\^_~]", " ", text)
    text = re.sub(r"\d+(?:\.\d+)?", "#", text)
    text = re.sub(r"[^a-z#]+", " ", text)
    words = [w for w in text.split() if w not in STOP]
    return " ".join(sorted(words))


def figstyle_version():
    """Short content hash of the shared figure style (tex + python)."""
    hasher = hashlib.sha256()
    for path in _STYLE_FILES:
        hasher.update(path.name.encode("utf-8"))
        try:
            hasher.update(path.read_bytes())
        except OSError:
            hasher.update(b"missing")
    return hasher.hexdigest()[:12]


def reuse_key(engine, description, style_version=None):
    """Stable library key for a figure: engine + style version + signature."""
    style = style_version or figstyle_version()
    payload = f"{engine}\x00{style}\x00{signature(description)}"
    digest = hashlib.sha256(payload.encode("utf-8")).hexdigest()[:16]
    return f"{engine or 'any'}-{digest}"


def token_set(sig):
    return set(sig.split())


def jaccard(a, b):
    """Jaccard similarity of two token sets (or signature strings)."""
    if isinstance(a, str):
        a = token_set(a)
    if isinstance(b, str):
        b = token_set(b)
    union = len(a | b)
    return (len(a & b) / union) if union else 1.0
