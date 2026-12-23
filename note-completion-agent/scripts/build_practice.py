#!/usr/bin/env python3
"""Assemble a per-subject Practice Set from chapter fragments and (optionally) compile.

Each completed chapter can carry a validated fragment
``<ROOT>/Output/<SUBJECT>/<stem>/<stem>.practice.tex`` (written by the
note-practice agent). This helper globs every fragment for one subject, orders
them by natural stem order, and writes the assembled document to the subject's
build tree at ``<ROOT>/Output/<SUBJECT>/<SUBJECT>-practice.tex`` using the
shared template and preamble in ``scripts/tex/``. Unless ``--no-compile`` is
given it then runs ``scripts/compile_cramsheet.sh`` (the generic standalone
LaTeX compiler) to produce the published PDF at
``<ROOT>/Exposition/<SUBJECT>/<SUBJECT>01.pdf``.

The document's table of contents is built from the per-chapter
``\\practiceexposition`` banners, so it doubles as the exposition-wise index
(number \\textperiodcentered\\ stem \\textperiodcentered\\ title).

This step is best-effort: a missing or invalid fragment is reported and skipped
unless ``--strict`` is passed, so a single bad chapter never blocks the practice
set for the rest of the subject.

Usage:
    python3 scripts/build_practice.py --subject QM [--root DIR] [--only SPEC]
                                      [--fragment FILE] [--out NAME]
                                      [--label STR] [--date STR] [--no-compile]
                                      [--strict] [--plan] [--force] [--describe]

Exit status: 0 on success, 1 if assembly or compilation fails (or no fragment
is found), 2 on bad arguments.
"""
import argparse
import datetime
import re
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from note_paths import _stem_key  # noqa: E402
from check_practice import check_file  # noqa: E402

TEMPLATE = SCRIPT_DIR / "tex" / "practice.tex"
PREAMBLE = SCRIPT_DIR / "tex" / "practice_preamble.tex"
COMPILE = SCRIPT_DIR / "compile_cramsheet.sh"

_LATEX_ESCAPES = {
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
    "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def latex_escape(text):
    return "".join(_LATEX_ESCAPES.get(ch, ch) for ch in text)


# A display equation starts with \[ and ends with \]. Wrapping each one keeps an
# over-wide equation from running past the box frame; short ones are untouched.
_DISPLAY_RE = re.compile(r"\\\[(.*?)\\\]", re.S)


def fit_display_math(text):
    """Wrap every ``\\[...\\]`` display so it shrinks to fit the column width."""
    def repl(match):
        inner = match.group(1).strip()
        return ("\\begin{center}\\adjustbox{max width=\\linewidth}"
                "{$\\displaystyle " + inner + "$}\\end{center}")
    return _DISPLAY_RE.sub(repl, text)


def parse_only(spec, subject):
    """Expand an --only spec into a set of stems.

    ``spec`` is a comma-separated list of tokens; a token is a full stem
    (``CM03``), a bare number (``03``), or an inclusive numeric range
    (``02-08``). Returns an empty set when ``spec`` is None.
    """
    if not spec:
        return set()
    wanted = set()
    for token in spec.split(","):
        token = token.strip()
        if not token:
            continue
        match = re.match(r"^(\d+)\s*-\s*(\d+)$", token)
        if match:
            lo, hi = int(match.group(1)), int(match.group(2))
            if lo > hi:
                lo, hi = hi, lo
            for number in range(lo, hi + 1):
                wanted.add(f"{subject}{number:02d}")
        elif re.match(r"^\d+$", token):
            wanted.add(f"{subject}{int(token):02d}")
        else:
            wanted.add(token)
    return wanted


def _selected(stem, only):
    return not only or stem in only


def discover(root, subject, only=None):
    """Return [(stem, fragment_path)] for the subject, in natural stem order."""
    out_dir = Path(root) / "Output" / subject
    if not out_dir.is_dir():
        return []
    found = {}
    for path in out_dir.glob("*/*.practice.tex"):
        stem = path.name[: -len(".practice.tex")]
        if path.parent.name == stem and _selected(stem, only):
            found[stem] = path
    return [(stem, found[stem]) for stem in sorted(found, key=_stem_key)]


def completed_chapters(root, subject, only=None):
    """Return [(stem, chapter_path)] for completed chapters, natural order."""
    out_dir = Path(root) / "Output" / subject
    if not out_dir.is_dir():
        return []
    rows = []
    for entry in out_dir.iterdir():
        if entry.is_dir() and _selected(entry.name, only):
            chapter = entry / f"{entry.name}.completed.md"
            if chapter.is_file():
                rows.append((entry.name, chapter))
    return sorted(rows, key=lambda row: _stem_key(row[0]))


def plan(root, subject, only=None, force=False):
    """Return [(stem, chapter, fragment, status)] for the standalone command.

    status is `missing`, `stale` (fragment older than its chapter), `fresh`, or
    `force` when the caller wants every fragment regenerated.
    """
    rows = []
    for stem, chapter in completed_chapters(root, subject, only):
        fragment = chapter.parent / f"{stem}.practice.tex"
        if force:
            status = "force"
        elif not fragment.is_file():
            status = "missing"
        elif fragment.stat().st_mtime < chapter.stat().st_mtime:
            status = "stale"
        else:
            status = "fresh"
        rows.append((stem, chapter, fragment, status))
    return rows


def render(root, subject, label, date, tex_name=None):
    template = TEMPLATE.read_text(encoding="utf-8")
    preamble = PREAMBLE.read_text(encoding="utf-8")
    out_dir = Path(root) / "Output" / subject
    out_dir.mkdir(parents=True, exist_ok=True)
    out_tex = out_dir / (tex_name or f"{subject}-practice.tex")
    return out_tex, (template
                     .replace("%%PRACTICE_PREAMBLE%%", preamble)
                     .replace("%%PRACTICE_SUBJECT%%", latex_escape(subject))
                     .replace("%%PRACTICE_LABEL%%", latex_escape(label))
                     .replace("%%PRACTICE_DATE%%", latex_escape(date)))


def published_pdf(root, subject, name=None):
    """The published Practice Set PDF path.

    Defaults to ``Exposition/<SUBJECT>/<SUBJECT>01.pdf``; ``name`` overrides
    the filename, which a subject whose chapters start at 01 (e.g. QC) needs so
    the practice set does not overwrite ``<SUBJECT>01.pdf``.
    """
    return Path(root) / "Exposition" / subject / (name or f"{subject}01.pdf")


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--subject", required=True,
                    help="subject folder under Output/ and Exposition/ (e.g. QM)")
    ap.add_argument("--root", default=".",
                    help="workspace root holding Output/ and Exposition/ "
                         "(default: current directory)")
    ap.add_argument("--only", default=None,
                    help="restrict to a comma-separated list of stems, bare "
                         "numbers, or inclusive ranges (e.g. 02-08)")
    ap.add_argument("--fragment", default=None,
                    help="assemble this one fragment (e.g. a curated end-sem "
                         "set) instead of globbing Output/<SUBJECT>/*/")
    ap.add_argument("--out", default=None,
                    help="published PDF filename under Exposition/<SUBJECT>/ "
                         "(default: <SUBJECT>01.pdf)")
    ap.add_argument("--tex-name", default=None,
                    help="assembled .tex filename under Output/<SUBJECT>/ "
                         "(default: <SUBJECT>-practice.tex)")
    ap.add_argument("--label", default="Practice Set",
                    help="set label printed in the header and on the cover "
                         "(default: 'Practice Set')")
    ap.add_argument("--date", default=None,
                    help="date line for the cover (default: today)")
    ap.add_argument("--no-compile", action="store_true",
                    help="write the .tex but do not run the PDF compiler")
    ap.add_argument("--strict", action="store_true",
                    help="fail on any missing or invalid fragment")
    ap.add_argument("--max-questions", type=int, default=10,
                    help="per-fragment question cap when validating "
                         "(default 10; raise it for a curated end-sem set)")
    ap.add_argument("--plan", action="store_true",
                    help="list completed chapters and fragment freshness, "
                         "then exit (for the standalone /practice command)")
    ap.add_argument("--force", action="store_true",
                    help="with --plan, mark every chapter as needing regeneration")
    ap.add_argument("--describe", action="store_true",
                    help="list the fragments that would be assembled, then exit")
    args = ap.parse_args(argv)

    root = Path(args.root).expanduser().resolve()
    if not (root / "Output").is_dir():
        print(f"ERROR: {root} does not look like a workspace root "
              f"(no Output/ directory)", file=sys.stderr)
        return 2

    only = parse_only(args.only, args.subject)
    if args.out and (Path(args.out).name != args.out
                     or not args.out.lower().endswith(".pdf")):
        print("ERROR: --out must be a bare .pdf filename (no directories)",
              file=sys.stderr)
        return 2
    if args.tex_name and (Path(args.tex_name).name != args.tex_name
                          or not args.tex_name.endswith(".tex")):
        print("ERROR: --tex-name must be a bare .tex filename (no directories)",
              file=sys.stderr)
        return 2

    if args.plan:
        rows = plan(root, args.subject, only=only, force=args.force)
        for stem, chapter, fragment, status in rows:
            print(f"STEM={stem}\tCHAPTER={chapter}\t"
                  f"FRAGMENT={fragment}\tSTATUS={status}")
        pending = sum(1 for *_, status in rows if status != "fresh")
        print(f"PENDING={pending}/{len(rows)}")
        return 0

    if args.fragment:
        fragment = Path(args.fragment).expanduser().resolve()
        if not fragment.is_file():
            print(f"ERROR: fragment not found: {fragment}", file=sys.stderr)
            return 1
        stem = (fragment.name[: -len(".practice.tex")]
                if fragment.name.endswith(".practice.tex") else fragment.stem)
        chapters = [(stem, fragment)]
    else:
        chapters = discover(root, args.subject, only=only)
    if args.describe:
        for stem, path in chapters:
            print(f"{stem}\t{path}")
        print(f"{len(chapters)} fragment(s) for {args.subject}")
        return 0

    if not chapters:
        print(f"ERROR: no .practice.tex fragments under "
              f"{root / 'Output' / args.subject}", file=sys.stderr)
        return 1

    bodies = []
    failures = 0
    for stem, path in chapters:
        ok, messages = check_file(path, max_questions=args.max_questions)
        for message in messages:
            print(f"{stem}: {message}", file=sys.stderr)
        if not ok:
            failures += 1
            if args.strict:
                print(f"ERROR: {stem} fragment invalid (strict)", file=sys.stderr)
                return 1
            continue
        bodies.append(path.read_text(encoding="utf-8").strip())

    if not bodies:
        print("ERROR: every fragment was invalid", file=sys.stderr)
        return 1

    date = args.date or datetime.date.today().strftime("%B %-d, %Y")
    out_tex, document = render(root, args.subject, args.label, date,
                               tex_name=args.tex_name)
    body = "\n\n".join(bodies)
    document = document.replace("%%PRACTICE_BODY%%", fit_display_math(body))
    out_tex.write_text(document, encoding="utf-8")
    print(f"Wrote {out_tex} ({len(bodies)} exposition(s))")
    if failures:
        print(f"WARNING: skipped {failures} invalid fragment(s)")

    if args.no_compile:
        return 0

    pdf = published_pdf(root, args.subject, args.out)
    proc = subprocess.run([
        "bash", str(COMPILE), str(out_tex),
        "--tex-dir", str(out_tex.parent),
        "--pdf-dir", str(pdf.parent),
        "--pdf-name", pdf.name,
    ])
    if proc.returncode != 0:
        print(f"ERROR: practice-set compilation failed for {args.subject}",
              file=sys.stderr)
        return 1
    print(f"Wrote {pdf}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
