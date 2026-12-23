#!/usr/bin/env python3
"""Pick the exposition figure to print on a chapter's title page.

Usage:
    python3 scripts/pick_title_figure.py <chapter.md> <stem>

Reads the fenced ```latex blocks in <chapter.md>, keeps those whose first line
is a ``% figure: <id>`` marker, and prints one of them (chosen deterministically
from the chapter stem, so a given chapter always shows the same figure while
different chapters differ) wrapped for the title page. Falls back to a small
generic diagram only when the chapter contains no figures at all.

Extracting from the chapter markdown rather than the cleaned
``.build/<stem>-figures/`` directory keeps the title figure available on any
recompile (and in temp-dir selftests) without depending on figure build
artifacts.
"""

import argparse
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _nc_common as nc

# Used only when the chapter has no fenced figure at all, so the title page is
# never left visually empty.
FALLBACK = r"""\begin{tikzpicture}[scale=1.0]
  \draw[navy!70,thick] (0,0) circle (1.15);
  \draw[teal!70,thick] (0,0) ellipse (1.15 and 0.42);
  \draw[amber!80!black,thick,-{Latex[length=2.2mm]}] (0,0) -- (0.95,0.30);
  \draw[plum!70!black,thick,-{Latex[length=2.2mm]}] (0,0) -- (0.55,0.68);
  \draw[navy!70,thick,-{Latex[length=2.2mm]}] (0,0) -- (0,1.35);
\end{tikzpicture}"""

WRAP_OPEN = (
    "\\begin{center}\n"
    "\\adjustbox{max width=0.72\\textwidth, max height=5.2cm}{%\n"
)
WRAP_CLOSE = "\n}\n\\end{center}"


def extract_figures(text):
    """Return [(id, latex-body), ...] for every marked ```latex block."""
    figures = []
    in_latex = False
    body = []
    for raw in text.splitlines():
        line = nc._dequote(raw)
        if line.startswith("```"):
            if in_latex:
                in_latex = False
                block = list(body)
                while block and not block[0].strip():
                    block.pop(0)
                if block:
                    m = nc.FIGURE_MARKER_RE.match(block[0].strip())
                    if m:
                        figures.append((m.group(1), "\n".join(block[1:])))
                body = []
            elif line[3:].strip().lower() == "latex":
                in_latex = True
                body = []
            continue
        if in_latex:
            body.append(line)
    return figures


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("chapter", help="path to the chapter markdown")
    parser.add_argument("stem", help="chapter stem, used to seed the choice")
    args = parser.parse_args(argv)

    text = Path(args.chapter).read_text(encoding="utf-8")
    figures = extract_figures(text)
    if figures:
        _figure_id, body = random.Random(args.stem).choice(figures)
        body = body.strip("\n")
    else:
        body = FALLBACK

    sys.stdout.write(WRAP_OPEN + body + WRAP_CLOSE + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
