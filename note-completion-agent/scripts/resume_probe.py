#!/usr/bin/env python3
"""Probe which pipeline stages a run can safely skip.

A re-run (a `build_expositions.py --attempts` retry, or a run resumed after a
crash) should never re-pay for work that is already on disk and still valid.
The orchestrator is an LLM, so the branching is pulled out here: this script
inspects the derived paths, runs the existing deterministic validators, and
prints one compact `KEY=value` block the orchestrator can act on.

Nothing here is trusted blindly -- a stage is skipped only when its artifact
exists, is newer than its input, and passes the same validator the pipeline
would otherwise run. No model or network calls.

Usage:
    python3 scripts/resume_probe.py <input> [--root DIR] [--json]
        [--min-ingest-bytes N]

Keys (0/1):
    SKIP_INGEST     the PDF transcript exists, is non-trivial and is newer
                    than the source (always 1 for a non-PDF input).
    SKIP_PLAN       the manifest exists, is newer than the notes source and
                    validates.
    SKIP_SECTIONS   the assembled chapter exists, is newer than the manifest
                    and passes verify_output; MISSING_SECTIONS is then empty.
    SKIP_COMPILE    the exposition PDF exists and is newer than the chapter.
    SKIP_VISUAL     always 0: the layout check leaves no deterministic artifact
                    to validate, so it is never skipped on a resume (only its
                    own single repair cycle bounds it).
    PLAN_STATE      reuse | rebuild (reuse only when SKIP_PLAN=1).
    MISSING_SECTIONS  comma-separated section ids still needing a writer.
    MISSING_FIGURES   comma-separated free-form figure ids still needing
                      note-figure.

Exit 0 on a completed probe, 2 on bad arguments.
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import note_paths as np  # noqa: E402


def _run(script, *args):
    cmd = [sys.executable, str(SCRIPTS / script), *[str(a) for a in args]]
    return subprocess.run(cmd, capture_output=True, text=True).returncode


def _mtime(path):
    try:
        return Path(path).stat().st_mtime
    except OSError:
        return None


def _fresh(artifact, *inputs):
    """True when `artifact` exists and is at least as new as every input."""
    a = _mtime(artifact)
    if a is None:
        return False
    for path in inputs:
        m = _mtime(path)
        if m is not None and m > a:
            return False
    return True


def _library_args(fig_library):
    index = Path(fig_library) / "index.json"
    return ["--library", fig_library] if index.is_file() else []


def _missing_sections(manifest_path, manifest, sections_dir):
    """Section ids that have no valid section file on disk."""
    missing = []
    for i, section in enumerate(manifest.get("sections", []), 1):
        sid = section.get("id", "")
        path = Path(sections_dir) / f"{i:02d}-{sid}.md"
        if not path.is_file() or _run("check_section.py", manifest_path,
                                      sid, path) != 0:
            missing.append(sid)
    return missing


def _missing_figures(manifest_path, figures_dir, fig_library):
    cmd = [sys.executable, str(SCRIPTS / "figure_resolve.py"), manifest_path,
           figures_dir, "--dry-run", "--skip-existing", "--json"]
    cmd += _library_args(fig_library)
    proc = subprocess.run(cmd, capture_output=True, text=True)
    if proc.returncode != 0:
        return None
    try:
        data = json.loads(proc.stdout)
    except json.JSONDecodeError:
        return None
    return data.get("freeform", [])


def probe(input_path, root=None, min_ingest_bytes=500):
    paths = np.derive(input_path, root)
    src = Path(input_path)
    is_pdf = src.suffix.lower() == ".pdf"
    ingested = paths["INGESTED"]
    notes_source = ingested if is_pdf else str(src)

    skip_ingest = (not is_pdf) or (
        Path(ingested).is_file()
        and Path(ingested).stat().st_size >= min_ingest_bytes
        and _fresh(ingested, src)
    )

    manifest_path = paths["MANIFEST"]
    manifest = None
    manifest_valid = False
    if Path(manifest_path).is_file() and _run("validate_manifest.py",
                                              manifest_path) == 0:
        try:
            manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
            manifest_valid = True
        except (OSError, json.JSONDecodeError):
            manifest_valid = False
    skip_plan = manifest_valid and _fresh(manifest_path, notes_source)

    chapter = paths["CHAPTER"]
    chapter_fresh = (manifest_valid
                     and _fresh(chapter, manifest_path)
                     and _run("verify_output.py", manifest_path, chapter) == 0)

    missing_sections = []
    missing_figures = None
    if manifest_valid and not chapter_fresh:
        missing_sections = _missing_sections(manifest_path, manifest,
                                              paths["SECTIONS_DIR"])
        missing_figures = _missing_figures(manifest_path, paths["FIGURES_DIR"],
                                           paths["FIG_LIBRARY"])

    skip_compile = _fresh(paths["EXPO_PDF"], chapter)
    # The layout check is a model call with no on-disk artifact that proves it
    # ran, so it is never skipped: a wrong skip would silently drop the last
    # quality gate. Its own at-most-one repair cycle bounds its cost.
    skip_visual = False

    return {
        "STEM": paths["STEM"],
        "SUBJECT": paths["SUBJECT"],
        "NOTES_SOURCE": notes_source,
        "SKIP_INGEST": int(skip_ingest),
        "SKIP_PLAN": int(skip_plan),
        "PLAN_STATE": "reuse" if skip_plan else "rebuild",
        "SKIP_SECTIONS": int(chapter_fresh),
        "MISSING_SECTIONS": ",".join(missing_sections),
        "MISSING_FIGURES": ("" if missing_figures is None
                            else ",".join(missing_figures)),
        "SKIP_COMPILE": int(skip_compile),
        "SKIP_VISUAL": int(skip_visual),
    }


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", help="raw notes file (.md or .pdf)")
    parser.add_argument("--root", default=None,
                        help="workspace root holding Output/ and Exposition/")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--min-ingest-bytes", type=int, default=500)
    args = parser.parse_args(argv)

    try:
        state = probe(args.input, args.root, args.min_ingest_bytes)
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 2

    if args.json:
        print(json.dumps(state, indent=2))
    else:
        for key, value in state.items():
            print(f"{key}={value}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
