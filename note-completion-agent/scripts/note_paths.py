#!/usr/bin/env python3
"""Derive every output path for a note-completion run.

Usage:
    python3 scripts/note_paths.py <input> [--root DIR] [--mkdir] [--json]

The pipeline never writes next to the input. Instead it splits its artifacts
into two trees rooted at a workspace ROOT:

    <ROOT>/Output/<SUBJECT>/<STEM>/...        all build files (transcript,
                                              manifest, chapter, .tex, logs,
                                              and the .build/ scratch dirs)
    <ROOT>/Exposition/<SUBJECT>/<STEM>.pdf    the final PDF

It also reports the workspace-wide figure reuse library at
`<ROOT>/Output/.figure-library` (`FIG_LIBRARY`): a cache of already
compile-checked snippets shared across every chapter, so repeated figures
resolve without an LLM call.

`<SUBJECT>` is the input's parent folder name and `<STEM>` is the input's
basename without its extension. For an input at `<root>/Notes/LA/LA02.pdf` the
default ROOT is `<root>` (the folder that holds `Notes/`), so the build files
land in `<root>/Output/LA/LA02/` and the PDF in
`<root>/Exposition/LA/LA02.pdf`.

By default ROOT is three levels up from the input (the input's grandparent's
parent). `--root DIR` overrides it. `--mkdir` creates the build and exposition
folders plus every per-chapter scratch directory (ingest renders, sections,
figures, visual renders). Output is `KEY=value` lines, or a single JSON object
with `--json`.

Besides the output paths it also reports the immediately preceding chapter of
the same subject, for continuity: `PRIOR_STEM` is the stem of the closest
earlier sibling input (empty when this is the first chapter) and
`PRIOR_CHAPTER` is the path to that chapter's completed markdown, if one has
been produced (empty otherwise, meaning the predecessor is not completed yet).
That discovery scans the subject folder and the Output/ trees read-only.
`PRIOR_DIGEST` is where `prior_digest.py` writes the condensed continuity
digest the planner reads instead of the full prior chapter.

This is a deterministic helper: its only writes are `--mkdir`, and it exists
so the orchestrator never has to do path arithmetic in its head.
"""

import argparse
import json
import re
import sys
from pathlib import Path

# A sibling file counts as a chapter input only when it looks like raw notes
# (a .pdf or .md that is not itself a pipeline artifact).
_INPUT_SUFFIXES = {".pdf", ".md"}
_ARTIFACT_MARKERS = (".completed.", ".ingested.", ".manifest.", ".debug.")


def _is_input_file(path):
    if path.suffix.lower() not in _INPUT_SUFFIXES:
        return False
    return not any(marker in path.name for marker in _ARTIFACT_MARKERS)


def _stem_key(stem):
    """Order stems naturally: 'CM2' sorts before 'CM10' as well as 'CM02'."""
    match = re.match(r"^(.*?)(\d+)(\D*)$", stem)
    if match:
        return (match.group(1).lower(), int(match.group(2)),
                match.group(3).lower())
    return (stem.lower(), -1, "")


def _completed_candidates(inp, root_path, subject, pred):
    """Places the predecessor's completed chapter may live, best first."""
    return [
        root_path / "Output" / subject / pred / f"{pred}.completed.md",
        root_path / "Output" / subject / f"{pred}.completed.md",
        inp.parent.parent / "output" / f"{pred}.completed.md",
        root_path / "Notes" / "output" / f"{pred}.completed.md",
    ]


def find_prior(inp, root_path, subject, stem):
    """Return (prior_stem, prior_chapter_path_or_empty) for continuity.

    The predecessor is the closest earlier chapter in the same subject,
    discovered from sibling inputs plus any already-completed chapters under
    the Output/ trees. When the predecessor is known but has no completed
    markdown yet, the stem is returned with an empty chapter path so the
    orchestrator can warn rather than silently lose the continuity link.
    """
    candidates = set()

    if inp.parent.is_dir():
        for entry in inp.parent.iterdir():
            if entry.is_file() and _is_input_file(entry) and entry != inp:
                candidates.add(entry.stem)

    out_subject = root_path / "Output" / subject
    if out_subject.is_dir():
        for entry in out_subject.iterdir():
            if entry.is_dir() and (entry / f"{entry.name}.completed.md").is_file():
                candidates.add(entry.name)
            elif entry.is_file() and entry.name.endswith(".completed.md"):
                candidates.add(entry.name[: -len(".completed.md")])

    # Legacy flat output dir (e.g. Notes/output/): subject-prefixed stems only,
    # since the folder mixes every subject together.
    legacy_dir = inp.parent.parent / "output"
    if legacy_dir.is_dir():
        for entry in legacy_dir.glob("*.completed.md"):
            candidate = entry.name[: -len(".completed.md")]
            if candidate.startswith(subject):
                candidates.add(candidate)

    current_key = _stem_key(stem)
    earlier = [c for c in candidates if c != stem and _stem_key(c) < current_key]
    if not earlier:
        return "", ""

    pred = max(earlier, key=_stem_key)
    for path in _completed_candidates(inp, root_path, subject, pred):
        if path.is_file():
            return pred, str(path)
    return pred, ""


def derive(input_path, root=None):
    """Return the dict of derived paths for `input_path`."""
    inp = Path(input_path).expanduser().resolve()
    stem = inp.stem
    subject = inp.parent.name

    if root is None:
        root_path = inp.parent.parent.parent
    else:
        root_path = Path(root).expanduser().resolve()

    # Refuse to spray Output/ and Exposition/ across the filesystem root; a
    # shallow input needs an explicit --root instead.
    if root_path == root_path.parent:
        raise ValueError(
            f"cannot infer a workspace root for '{inp}' (it would be the "
            f"filesystem root); pass --root DIR"
        )

    build_dir = root_path / "Output" / subject / stem
    expo_dir = root_path / "Exposition" / subject
    scratch = build_dir / ".build"

    prior_stem, prior_chapter = find_prior(inp, root_path, subject, stem)

    return {
        "STEM": stem,
        "SUBJECT": subject,
        "ROOT": str(root_path),
        "PRIOR_STEM": prior_stem,
        "PRIOR_CHAPTER": prior_chapter,
        "PRIOR_DIGEST": str(build_dir / f"{stem}.prior-digest.md"),
        "BUILD_DIR": str(build_dir),
        "EXPO_DIR": str(expo_dir),
        "EXPO_PDF": str(expo_dir / f"{stem}.pdf"),
        "MANIFEST": str(build_dir / f"{stem}.manifest.json"),
        "CHAPTER": str(build_dir / f"{stem}.completed.md"),
        "INGESTED": str(build_dir / f"{stem}.ingested.md"),
        "DEBUG": str(build_dir / f"{stem}.manifest.debug.txt"),
        "TEX": str(build_dir / f"{stem}.tex"),
        "LOG": str(build_dir / f"{stem}.log"),
        "FIG_LIBRARY": str(root_path / "Output" / ".figure-library"),
        "INGEST_RENDER_DIR": str(scratch / f"{stem}-ingest"),
        "SECTIONS_DIR": str(scratch / f"{stem}-sections"),
        "FIGURES_DIR": str(scratch / f"{stem}-figures"),
        "VISUAL_RENDER_DIR": str(scratch / f"{stem}-visual"),
    }


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="raw notes file (.md or .pdf)")
    parser.add_argument("--root", default=None,
                        help="workspace root holding Output/ and Exposition/ "
                             "(default: three levels up from the input)")
    parser.add_argument("--mkdir", action="store_true",
                        help="create the build and exposition directories")
    parser.add_argument("--json", action="store_true",
                        help="print one JSON object instead of KEY=value lines")
    args = parser.parse_args(argv)

    try:
        paths = derive(args.input, args.root)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.mkdir:
        # Only the two artifact trees are created here. The scratch render/
        # section/figure dirs are created on demand by the step that uses them
        # (render_pdf.sh creates its own render dir; the orchestrator mkdirs the
        # section/figure dirs), so re-running this helper can never resurrect a
        # scratch dir that a previous run already cleaned.
        Path(paths["BUILD_DIR"]).mkdir(parents=True, exist_ok=True)
        Path(paths["EXPO_DIR"]).mkdir(parents=True, exist_ok=True)

    if args.json:
        print(json.dumps(paths, indent=2))
    else:
        for key, value in paths.items():
            print(f"{key}={value}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
