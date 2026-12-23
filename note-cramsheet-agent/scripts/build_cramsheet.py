#!/usr/bin/env python3
"""Assemble a per-subject Cramsheet from chapter fragments and (optionally) compile.

The pipeline produces two layers of fragment:

* per-chapter extraction fragments
  ``<ROOT>/Output/<SUBJECT>/<stem>/<stem>.cram.tex`` (written by note-cram), and
* one curated subject body
  ``<ROOT>/Output/<SUBJECT>/<SUBJECT>-curated.cram.tex`` (written by
  note-cram-curator, which deduplicates and re-chunks the chapter fragments).

This helper validates them, orders the expositions by natural stem order, and
writes the assembled document to
``<ROOT>/Output/<SUBJECT>/<SUBJECT>-cramsheet.tex`` using the shared template and
preamble in ``scripts/tex/``. When a valid curated body exists it is used as the
document body (it already contains every exposition banner); otherwise the
per-chapter fragments are concatenated as a fallback. Unless ``--no-compile`` is
given it then runs ``scripts/compile_cramsheet.sh`` to produce the published PDF
at ``<ROOT>/Exposition/<SUBJECT>/<SUBJECT>00.pdf``.

The document's table of contents is built from the per-exposition
``\\cramexposition`` banners, so it doubles as the exposition-wise index.

This step is best-effort: a missing or invalid fragment is reported and skipped
unless ``--strict`` is passed, so a single bad chapter never blocks the
Cramsheet for the rest of the subject.

Besides the canonical per-chapter sweep and the curated-body path, the helper
can assemble a sheet from one explicit fragment (``--fragment``), append extra
sections such as an exam map (``--extra``), and insert front matter after the
index (``--front``). The cover title and running header can be overridden
(``--title``, ``--subtitle``, ``--source``, ``--short``), and the published PDF
can use a non-colliding filename (``--out``) so a revision sheet sits beside
``<SUBJECT>00.pdf`` without overwriting it.

Usage:
    python3 scripts/build_cramsheet.py --subject QM [--root DIR]
                                       [--date STR] [--no-compile] [--strict]
                                       [--plan] [--force] [--describe]
    python3 scripts/build_cramsheet.py --subject QC --only 01-08
                                       [--front FILE] [--extra FILE ...]
                                       [--out NAME] [--tex-name NAME]
                                       [--title STR] [--subtitle STR]
    python3 scripts/build_cramsheet.py --subject QC --fragment FILE
                                       [--importance MAP.json]

Exit status: 0 on success, 1 if assembly or compilation fails (or no content is
found), 2 on bad arguments.
"""
import argparse
import datetime
import json
import re
import subprocess
import sys
from pathlib import Path

SCRIPT_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPT_DIR))

from note_paths import _stem_key  # noqa: E402
from check_cramsheet import check_file  # noqa: E402

TEMPLATE = SCRIPT_DIR / "tex" / "cramsheet.tex"
PREAMBLE = SCRIPT_DIR / "tex" / "cramsheet_preamble.tex"
COMPILE = SCRIPT_DIR / "compile_cramsheet.sh"

_LATEX_ESCAPES = {
    "\\": r"\textbackslash{}", "&": r"\&", "%": r"\%", "$": r"\$",
    "#": r"\#", "_": r"\_", "{": r"\{", "}": r"\}", "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
}


def latex_escape(text):
    return "".join(_LATEX_ESCAPES.get(ch, ch) for ch in text)


# A display equation starts with \[ and ends with \]. The fragment format uses
# only this delimiter (never $$ or equation environments), so wrapping each one
# is safe. Over-wide equations are scaled down to the column width rather than
# allowed to run past the box frame; short ones are untouched by `max width`.
_DISPLAY_RE = re.compile(r"\\\[(.*?)\\\]", re.S)


def fit_display_math(text):
    """Wrap every ``\\[...\\]`` display so it shrinks to fit the two-column width."""
    def repl(match):
        inner = match.group(1).strip()
        return ("\\begin{center}\\adjustbox{max width=\\linewidth}"
                "{$\\displaystyle " + inner + "$}\\end{center}")
    return _DISPLAY_RE.sub(repl, text)


def apply_importance(text, mapping):
    """Recolour body cards for a curated sheet.

    ``mapping`` maps ``{"must": [...], "moderate": [...]}`` to exact entry
    titles. Every entry not listed stays general (green). Returns the rewritten
    body and a list of ``(level, title)`` pairs that were not found.
    """
    missing = []
    for level, env in (("must", "cramentrymust"),
                       ("moderate", "cramentrymod")):
        for title in mapping.get(level, []):
            pattern = re.compile(
                r"\\begin\{cramentry\}\{" + re.escape(title)
                + r"\}(.*?)\\end\{cramentry\}", re.S
            )

            def replacement(match, env=env, title=title):
                return (f"\\begin{{{env}}}{{{title}}}"
                        + match.group(1)
                        + f"\\end{{{env}}}")

            text, count = pattern.subn(replacement, text)
            if count == 0:
                missing.append((level, title))
    text = text.replace(r"\begin{cramentry}",
                        r"\begin{cramentrygen}")
    text = text.replace(r"\end{cramentry}",
                        r"\end{cramentrygen}")
    return text, missing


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


def subject_dir(root, subject):
    return Path(root) / "Output" / subject


def curated_path(root, subject):
    """The curated subject body path for ``subject``."""
    return subject_dir(root, subject) / f"{subject}-curated.cram.tex"


def discover(root, subject, only=None):
    """Return [(stem, fragment_path)] for the subject, in natural stem order."""
    out_dir = subject_dir(root, subject)
    if not out_dir.is_dir():
        return []
    found = {}
    for path in out_dir.glob("*/*.cram.tex"):
        stem = path.name[: -len(".cram.tex")]
        if path.parent.name == stem and (not only or stem in only):
            found[stem] = path
    return [(stem, found[stem]) for stem in sorted(found, key=_stem_key)]


def completed_chapters(root, subject):
    """Return [(stem, chapter_path)] for completed chapters, natural order."""
    out_dir = subject_dir(root, subject)
    if not out_dir.is_dir():
        return []
    rows = []
    for entry in out_dir.iterdir():
        if entry.is_dir():
            chapter = entry / f"{entry.name}.completed.md"
            if chapter.is_file():
                rows.append((entry.name, chapter))
    return sorted(rows, key=lambda row: _stem_key(row[0]))


def plan(root, subject, force=False):
    """Return (chapter_rows, curated_status) for the standalone command.

    ``chapter_rows`` is ``[(stem, chapter, fragment, status)]`` where status is
    `missing`, `stale` (fragment older than its chapter), `fresh`, or `force`.
    ``curated_status`` is the same vocabulary for the curated subject body,
    `stale` when any fragment is newer than it.
    """
    rows = []
    for stem, chapter in completed_chapters(root, subject):
        fragment = chapter.parent / f"{stem}.cram.tex"
        if force:
            status = "force"
        elif not fragment.is_file():
            status = "missing"
        elif fragment.stat().st_mtime < chapter.stat().st_mtime:
            status = "stale"
        else:
            status = "fresh"
        rows.append((stem, chapter, fragment, status))

    curated = curated_path(root, subject)
    if force:
        curated_status = "force"
    elif not curated.is_file():
        curated_status = "missing"
    else:
        newest = max((frag.stat().st_mtime
                      for _, _, frag, _ in rows if frag.is_file()), default=0)
        curated_status = (
            "stale" if newest > curated.stat().st_mtime else "fresh"
        )
    return rows, curated_status


def render(root, subject, date, title, subtitle, source, short,
           tex_name=None):
    template = TEMPLATE.read_text(encoding="utf-8")
    preamble = PREAMBLE.read_text(encoding="utf-8")
    out_dir = subject_dir(root, subject)
    out_dir.mkdir(parents=True, exist_ok=True)
    out_tex = out_dir / (tex_name or f"{subject}-cramsheet.tex")
    return out_tex, (template
                     .replace("%%CRAMSHEET_PREAMBLE%%", preamble)
                     .replace("%%CRAMSHEET_SUBJECT%%", latex_escape(subject))
                     .replace("%%CRAMSHEET_DATE%%", latex_escape(date))
                     .replace("%%CRAMSHEET_TITLE%%", latex_escape(title))
                     .replace("%%CRAMSHEET_SUBTITLE%%", latex_escape(subtitle))
                     .replace("%%CRAMSHEET_SOURCE%%", latex_escape(source))
                     .replace("%%CRAMSHEET_SHORT%%", latex_escape(short)))


def published_pdf(root, subject, name=None):
    """The published Cramsheet PDF path.

    Defaults to ``Exposition/<SUBJECT>/<SUBJECT>00.pdf``; ``name`` overrides
    the filename so a curated revision sheet can sit alongside the canonical
    cramsheet without overwriting it.
    """
    return Path(root) / "Exposition" / subject / (name or f"{subject}00.pdf")


def _fragment_stem(path):
    name = path.name
    for suffix in (".cram.tex", ".memorise.tex", ".front.tex", ".practice.tex"):
        if name.endswith(suffix):
            return name[: -len(suffix)]
    return path.stem


def _merged_importance(importance):
    """Flatten per-chapter importance maps for a curated subject body."""
    merged = {"must": [], "moderate": []}
    seen = set()
    for chapter_map in importance.values():
        if not isinstance(chapter_map, dict):
            continue
        for level in ("must", "moderate"):
            for title in chapter_map.get(level, []):
                key = (level, title)
                if key not in seen:
                    seen.add(key)
                    merged[level].append(title)
    return merged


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
                    help="assemble this one fragment instead of globbing "
                         "Output/<SUBJECT>/*/")
    ap.add_argument("--front", default=None,
                    help="front-matter fragment printed after the index and "
                         "before the chapter body (optional)")
    ap.add_argument("--importance", default=None,
                    help="JSON map of exact entry titles to must/moderate "
                         "importance; all other body entries become general")
    ap.add_argument("--extra", action="append", default=[],
                    help="append this fragment after the chapter fragments "
                         "(repeatable)")
    ap.add_argument("--out", default=None,
                    help="published PDF filename under Exposition/<SUBJECT>/ "
                         "(default: <SUBJECT>00.pdf)")
    ap.add_argument("--tex-name", default=None,
                    help="assembled .tex filename under Output/<SUBJECT>/ "
                         "(default: <SUBJECT>-cramsheet.tex)")
    ap.add_argument("--date", default=None,
                    help="date line for the cover (default: today)")
    ap.add_argument("--title", default="Formula Cramsheet",
                    help="cover title (default: Formula Cramsheet)")
    ap.add_argument("--subtitle", default="Field Notes -- Exam Reference",
                    help="cover subtitle")
    ap.add_argument("--source", default="Compiled from handwritten lecture notes",
                    help="cover source line")
    ap.add_argument("--short", default="Cramsheet",
                    help="running header label")
    ap.add_argument("--no-compile", action="store_true",
                    help="write the .tex but do not run the PDF compiler")
    ap.add_argument("--strict", action="store_true",
                    help="fail on any missing or invalid fragment")
    ap.add_argument("--from-fragments", action="store_true",
                    help="ignore the curated body and assemble the per-chapter "
                         "fragments directly (debugging)")
    ap.add_argument("--plan", action="store_true",
                    help="list completed chapters, fragment freshness, and the "
                         "curated-body status, then exit")
    ap.add_argument("--force", action="store_true",
                    help="with --plan, mark every chapter and the curated body "
                         "as needing regeneration")
    ap.add_argument("--describe", action="store_true",
                    help="list the fragments that would be assembled, then exit")
    args = ap.parse_args(argv)

    root = Path(args.root).expanduser().resolve()
    if not (root / "Output").is_dir():
        print(f"ERROR: {root} does not look like a workspace root "
              f"(no Output/ directory)", file=sys.stderr)
        return 2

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
        rows, curated_status = plan(root, args.subject, force=args.force)
        for stem, chapter, fragment, status in rows:
            print(f"STEM={stem}\tCHAPTER={chapter}\t"
                  f"FRAGMENT={fragment}\tSTATUS={status}")
        print(f"CURATED={curated_path(root, args.subject)}\t"
              f"STATUS={curated_status}")
        pending = sum(1 for *_, status in rows if status != "fresh")
        print(f"PENDING={pending}/{len(rows)}")
        return 0

    only = parse_only(args.only, args.subject)
    if args.fragment:
        fragment = Path(args.fragment).expanduser().resolve()
        if not fragment.is_file():
            print(f"ERROR: fragment not found: {fragment}", file=sys.stderr)
            return 1
        chapters = [(_fragment_stem(fragment), fragment)]
    else:
        chapters = discover(root, args.subject, only=only)

    extras = []
    for extra in args.extra:
        path = Path(extra).expanduser().resolve()
        if not path.is_file():
            print(f"ERROR: extra fragment not found: {path}", file=sys.stderr)
            return 1
        extras.append((_fragment_stem(path), path))

    front = ""
    if args.front:
        front_path = Path(args.front).expanduser().resolve()
        if not front_path.is_file():
            print(f"ERROR: front fragment not found: {front_path}",
                  file=sys.stderr)
            return 1
        front = front_path.read_text(encoding="utf-8").strip()

    importance = {}
    if args.importance:
        importance_path = Path(args.importance).expanduser().resolve()
        if not importance_path.is_file():
            print(f"ERROR: importance map not found: {importance_path}",
                  file=sys.stderr)
            return 1
        try:
            importance = json.loads(importance_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            print(f"ERROR: cannot read importance map: {exc}", file=sys.stderr)
            return 1
        if not isinstance(importance, dict):
            print("ERROR: importance map must be a JSON object", file=sys.stderr)
            return 1

    def body_for(stem, path):
        body = path.read_text(encoding="utf-8").strip()
        if not importance:
            return body
        body, missing = apply_importance(body, importance.get(stem, {}))
        for level, title in missing:
            print(f"{stem}: importance title not found ({level}): {title!r}",
                  file=sys.stderr)
        return body

    if args.describe:
        for stem, path in chapters + extras:
            print(f"{stem}\t{path}")
        curated = curated_path(root, args.subject)
        print(f"CURATED\t{curated}"
              + ("" if curated.is_file() else "\t(absent)"))
        print(f"{len(chapters) + len(extras)} fragment(s) for {args.subject}")
        return 0

    curated = curated_path(root, args.subject)
    use_curated = (
        not args.fragment
        and not args.from_fragments
        and not args.only
        and curated.is_file()
    )
    body = None
    source = None
    failures = 0

    if use_curated:
        ok, messages = check_file(curated)
        for message in messages:
            print(f"CURATED: {message}", file=sys.stderr)
        if ok:
            body = curated.read_text(encoding="utf-8").strip()
            if importance:
                body, missing = apply_importance(
                    body, _merged_importance(importance)
                )
                for level, title in missing:
                    print(f"CURATED: importance title not found ({level}): "
                          f"{title!r}", file=sys.stderr)
            source = f"curated body ({curated.name})"
        elif args.strict:
            return 1
        else:
            print("WARNING: curated body invalid; "
                  "falling back to per-chapter fragments", file=sys.stderr)

    if body is None:
        if not chapters and not extras:
            print(f"ERROR: no .cram.tex fragments under "
                  f"{subject_dir(root, args.subject)}", file=sys.stderr)
            return 1
        bodies = []
        for stem, path in chapters:
            ok, messages = check_file(path)
            for message in messages:
                print(f"{stem}: {message}", file=sys.stderr)
            if not ok:
                failures += 1
                if args.strict or args.fragment:
                    print(f"ERROR: {stem} fragment invalid", file=sys.stderr)
                    return 1
                continue
            bodies.append(body_for(stem, path))
        for stem, path in extras:
            ok, messages = check_file(path)
            for message in messages:
                print(f"{stem}: {message}", file=sys.stderr)
            if not ok:
                print(f"ERROR: {stem} extra fragment invalid", file=sys.stderr)
                return 1
            bodies.append(body_for(stem, path))
        if not bodies:
            print("ERROR: every fragment was invalid", file=sys.stderr)
            return 1
        body = "\n\n".join(bodies)
        source = f"{len(bodies)} exposition(s)"
    elif extras:
        for stem, path in extras:
            ok, messages = check_file(path)
            for message in messages:
                print(f"{stem}: {message}", file=sys.stderr)
            if not ok:
                print(f"ERROR: {stem} extra fragment invalid", file=sys.stderr)
                return 1
            body += "\n\n" + body_for(stem, path)
        source += f" + {len(extras)} extra(s)"

    date = args.date or datetime.date.today().strftime("%B %-d, %Y")
    out_tex, document = render(root, args.subject, date,
                               args.title, args.subtitle, args.source,
                               args.short, tex_name=args.tex_name)
    document = document.replace("%%CRAMSHEET_FRONT%%",
                                fit_display_math(front) if front else "")
    document = document.replace("%%CRAMSHEET_BODY%%",
                                fit_display_math(body))
    out_tex.write_text(document, encoding="utf-8")
    print(f"Wrote {out_tex} (from {source})")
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
        print(f"ERROR: cramsheet compilation failed for {args.subject}",
              file=sys.stderr)
        return 1
    print(f"Wrote {pdf}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
