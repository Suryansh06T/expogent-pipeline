#!/usr/bin/env python3
"""Shared LaTeX text-normalization for the PDF pass.

A model-written chapter may contain math notation that pdflatex cannot compile
verbatim:

  * TeX-style inline/display delimiters ``\\(...\\)`` and ``\\[...\\]``, which
    pandoc's ``markdown`` reader does not treat as math, so the control
    sequences leak into text mode (``\\Omega`` -> ``! Missing $ inserted``);
  * raw Unicode math glyphs (``Γ``, ``∂``, ``ℋ``, ``≤``, ...) in prose or in
    math, which pdflatex rejects under ``inputenc``.

This module rewrites both deterministically, per line, so the compile pre-pass
and the title-page metadata share exactly one definition. It is dependency-free
and never touches text inside fenced code blocks -- callers apply it only
outside fences.
"""

import re

# Unicode math glyph -> LaTeX command. Mapped inside math; wrapped in `$...$`
# when it appears in text mode so a control sequence never lands in text.
_UNICODE_TO_LATEX = {
    # Greek capitals
    "\u0393": r"\Gamma", "\u0394": r"\Delta", "\u0398": r"\Theta",
    "\u039b": r"\Lambda", "\u039e": r"\Xi", "\u03a0": r"\Pi",
    "\u03a3": r"\Sigma", "\u03a5": r"\Upsilon", "\u03a6": r"\Phi",
    "\u03a8": r"\Psi", "\u03a9": r"\Omega",
    # Greek lowercase
    "\u03b1": r"\alpha", "\u03b2": r"\beta", "\u03b3": r"\gamma",
    "\u03b4": r"\delta", "\u03b5": r"\varepsilon", "\u03b6": r"\zeta",
    "\u03b7": r"\eta", "\u03b8": r"\theta", "\u03b9": r"\iota",
    "\u03ba": r"\kappa", "\u03bb": r"\lambda", "\u03bc": r"\mu",
    "\u03bd": r"\nu", "\u03be": r"\xi", "\u03c0": r"\pi",
    "\u03c1": r"\rho", "\u03c3": r"\sigma", "\u03c4": r"\tau",
    "\u03c5": r"\upsilon", "\u03c6": r"\varphi", "\u03c7": r"\chi",
    "\u03c8": r"\psi", "\u03c9": r"\omega",
    # operators / relations / arrows / misc
    "\u2202": r"\partial", "\u2207": r"\nabla", "\u221e": r"\infty",
    "\u210f": r"\hbar", "\u210b": r"\mathcal{H}", "\u2112": r"\mathcal{L}",
    "\u00d7": r"\times", "\u00f7": r"\div", "\u00b7": r"\cdot",
    "\u22c5": r"\cdot", "\u00b1": r"\pm", "\u2213": r"\mp",
    "\u2217": r"\ast", "\u2218": r"\circ",
    "\u2264": r"\le", "\u2265": r"\ge", "\u2260": r"\ne",
    "\u2248": r"\approx", "\u223c": r"\sim", "\u2243": r"\simeq",
    "\u2261": r"\equiv", "\u221d": r"\propto",
    "\u2208": r"\in", "\u2209": r"\notin", "\u2282": r"\subset",
    "\u2286": r"\subseteq", "\u222a": r"\cup", "\u2229": r"\cap",
    "\u2205": r"\emptyset",
    "\u2211": r"\sum", "\u220f": r"\prod", "\u222b": r"\int",
    "\u221a": r"\surd",
    "\u27e8": r"\langle", "\u27e9": r"\rangle",
    "\u2020": r"\dagger", "\u2021": r"\ddagger",
    "\u2192": r"\to", "\u2190": r"\leftarrow",
    "\u2194": r"\leftrightarrow", "\u21d2": r"\Rightarrow",
    "\u21d4": r"\Leftrightarrow", "\u27f6": r"\longrightarrow",
    "\u27f9": r"\Longrightarrow", "\u21a6": r"\mapsto",
    "\u2026": r"\dots", "\u22ef": r"\cdots",
}

# Characters that have a correct plain-text replacement (no math needed).
_TEXT_SAFE = {
    "\u2212": "-",      # minus sign
    "\u2013": "--",     # en dash
    "\u2014": "---",    # em dash
    "\u00a0": " ",      # no-break space
    "\u2009": " ",      # thin space
    "\u200b": "",       # zero-width space
    "\u2032": "'",      # prime
    "\u2033": "''",     # double prime
    "\u201c": "``", "\u201d": "''", "\u2018": "`", "\u2019": "'",
}

# TeX math delimiters pandoc's markdown reader does not enable by default.
# The negative lookbehind stops a LaTeX line break such as `\\[2mm]` (a `\\`
# followed by an optional-spacing bracket) from being mistaken for a math
# delimiter: a delimiter backslash must not itself be preceded by a backslash.
_DELIMS = [
    (re.compile(r"(?<!\\)\\\["), "$$"),
    (re.compile(r"(?<!\\)\\\]"), "$$"),
    (re.compile(r"(?<!\\)\\\("), "$"),
    (re.compile(r"(?<!\\)\\\)"), "$"),
]


def _map_line(line):
    """Map Unicode math on one line, tracking ``$`` math state per line."""
    if not any(ch in line for ch in _UNICODE_TO_LATEX):
        return line
    out = []
    in_math = False
    i = 0
    n = len(line)
    while i < n:
        ch = line[i]
        if ch == "\\" and i + 1 < n:
            out.append(ch)
            out.append(line[i + 1])
            i += 2
            continue
        if ch == "$":
            in_math = not in_math
            out.append(ch)
            i += 1
            continue
        repl = _UNICODE_TO_LATEX.get(ch)
        if repl is None:
            out.append(ch)
        else:
            out.append(repl if in_math else "$" + repl + "$")
        i += 1
    return "".join(out)


def normalize_latex_text(text):
    """Return ``text`` with math delimiters and Unicode math made pdflatex-safe.

    Never call this on text inside a fenced code block.
    """
    for ch, repl in _TEXT_SAFE.items():
        if ch in text:
            text = text.replace(ch, repl)
    for pat, repl in _DELIMS:
        text = pat.sub(repl, text)
    return "\n".join(_map_line(line) for line in text.split("\n"))


if __name__ == "__main__":  # tiny self-check
    sample = "The \u0393 function, \u2202f/\u2202t, and \\(x \\le y\\)."
    print(normalize_latex_text(sample))
