#!/usr/bin/env python3
"""Assemble per-section markdown files into the final chapter.

Usage:
    python3 scripts/assemble_chapter.py <manifest.json> <section_dir> <chapter.md> [--clean]

Section files are expected at `<section_dir>/<NN>-<id>.md`, where `<NN>` is the
1-based, zero-padded position of the section in the manifest and `<id>` is the
section id. Order is taken from the manifest, never from a directory listing,
so a stray or misnamed file cannot silently reorder the chapter. Each file must
open with the exact `## <section.title>` heading.

This is the deterministic replacement for "append the writer's output to the
chapter": it is idempotent, so the repair loop can rewrite one section file and
re-assemble without the orchestrator re-emitting the whole chapter. `--clean`
removes the section scratch directory afterwards (and the `.build` parent if it
is then empty).
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _nc_common as nc


def section_filename(index, section_id):
    return f"{index:02d}-{section_id}.md"


def as_callout(kind, title, body):
    """Render a body string as an Obsidian callout block."""
    lines = [f"> [!{kind}] {title}"]
    body = body.strip()
    if body:
        for ln in body.splitlines():
            lines.append("> " + ln if ln.strip() else ">")
    return "\n".join(lines)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("section_dir")
    parser.add_argument("chapter")
    parser.add_argument("--clean", action="store_true",
                        help="remove the section scratch dir after assembling")
    args = parser.parse_args(argv)

    try:
        manifest = nc.load_manifest(args.manifest)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read manifest: {exc}", file=sys.stderr)
        return 1

    section_dir = Path(args.section_dir)
    chapter_path = Path(args.chapter)
    sections = manifest.get("sections", [])

    errors = []
    parts = [f"# {manifest.get('chapter_title', '')}".rstrip()]
    prereq = (manifest.get("prerequisites") or "").strip()
    if prereq:
        parts.append(as_callout("prereq", "Prerequisites", prereq))
    for i, section in enumerate(sections, 1):
        sid = section.get("id", "")
        path = section_dir / section_filename(i, sid)
        if not path.is_file():
            errors.append(f"missing section file for '{sid}': {path}")
            continue
        text = path.read_text(encoding="utf-8").strip("\n")
        expected = f"## {section.get('title', '')}"
        first = next((ln for ln in text.splitlines() if ln.strip()), "")
        if first.strip() != expected:
            errors.append(
                f"{path.name}: first line {first.strip()!r} != expected heading {expected!r}"
            )
        parts.append(text)
        looking_ahead = (section.get("looking_ahead") or "").strip()
        if looking_ahead:
            parts.append(as_callout("lookahead", "Looking ahead", looking_ahead))

    if errors:
        print("ASSEMBLY FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    chapter_path.parent.mkdir(parents=True, exist_ok=True)
    chapter_path.write_text("\n\n".join(parts) + "\n", encoding="utf-8")
    print(f"OK: assembled {len(sections)} sections -> {chapter_path}")

    if args.clean:
        shutil.rmtree(section_dir, ignore_errors=True)
        try:
            section_dir.parent.rmdir()  # drop .build if now empty
        except OSError:
            pass
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
