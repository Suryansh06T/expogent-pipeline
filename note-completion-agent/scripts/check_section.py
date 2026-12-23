#!/usr/bin/env python3
"""Validate a single section file before it is assembled.

Usage:
    python3 scripts/check_section.py <manifest.json> <section_id> <section.md>
                                     [--json]

Checks that the section file is non-empty, opens with the exact `## <title>`
heading from the manifest, carries a unique `^<item-id>` anchor for every item
in the section, carries a `^<gap-id>` anchor for every gap, carries a marked
fenced latex block for every declared figure, and contains no placeholder
tokens, ingest-leak tokens, or meta-commentary. Running this after writing each
section catches an empty or malformed file *before* it can enter the chapter.

Warnings are advisory: they are reported and never change the exit status.
`--json` emits `{section, ok, errors, warnings}` so a caller can repair only
the named blocks rather than rewriting the whole file.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _nc_common as nc


def _finish(args, section_id, errors, warnings, ok_message):
    if args.json:
        print(json.dumps({"section": section_id, "ok": not errors,
                          "errors": errors, "warnings": warnings},
                         indent=2))
        return 1 if errors else 0
    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)
    if errors:
        print(f"SECTION CHECK FAILED: {section_id}", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1
    print(ok_message)
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("section_id")
    parser.add_argument("section_path")
    parser.add_argument("--json", action="store_true",
                        help="emit machine-readable errors and warnings")
    args = parser.parse_args(argv)
    manifest_path = args.manifest
    section_id = args.section_id
    section_path = args.section_path

    try:
        manifest = nc.load_manifest(manifest_path)
    except (OSError, json.JSONDecodeError) as exc:
        return _finish(args, section_id,
                       [f"cannot read manifest: {exc}"], [], "")

    section = next(
        (s for s in manifest.get("sections", []) if s.get("id") == section_id), None
    )
    if section is None:
        return _finish(args, section_id,
                       [f"section '{section_id}' not found in manifest"], [], "")

    try:
        text = Path(section_path).read_text(encoding="utf-8")
    except OSError as exc:
        return _finish(args, section_id,
                       [f"cannot read section file: {exc}"], [], "")

    if not text.strip():
        return _finish(args, section_id, ["section file is empty"], [], "")

    errors = []
    warnings = []
    if len(text.strip()) < 40:
        errors.append("section body is suspiciously short (< 40 bytes)")

    lines = text.splitlines()
    heading = f"## {section.get('title', '')}"
    first = next((ln for ln in lines if ln.strip()), "")
    if first.strip() != heading:
        errors.append(
            f"first non-empty line is not the expected heading {heading!r} "
            f"(got {first.strip()!r})"
        )

    markers = nc.find_markers(lines)
    for item in section.get("items", []):
        iid = item.get("id", "")
        if iid not in markers:
            errors.append(f"item '{iid}' has no ^{iid} anchor")
        elif len(markers[iid]) > 1:
            errors.append(f"item '{iid}' anchor appears {len(markers[iid])} times (must be unique)")
        else:
            header = nc.find_callout_header(lines, markers[iid][0])
            ctype = nc.callout_type(lines, header) if header is not None else None
            body = (
                nc.callout_body_for(lines, header, markers[iid][0])
                if header is not None else text
            )
            if header is not None and ctype in nc.STATEMENT_TYPES:
                for problem in nc.statement_callout_problems(body, ctype):
                    warnings.append(f"statement '{iid}' ({ctype}): {problem}")
            for target, chapter in nc.missing_requires(
                    body, item.get("requires")):
                if chapter:
                    link = f"[[{chapter}#^{target}|...]]"
                else:
                    link = f"[[#^{target}|...]]"
                errors.append(
                    f"item '{iid}' declares requires ^{target} but the callout "
                    f"never cites it; link it at the point of use as {link} and "
                    f"show the connecting step"
                )
        for gap in item.get("gaps", []):
            gid = gap.get("id", "")
            if gid not in markers:
                errors.append(
                    f"gap '{gid}' on item '{iid}' has no ^{gid} anchor "
                    f"(gap not demonstrably filled)"
                )
                continue
            # A gap anchor only counts when it sits strictly inside the item's
            # own callout, between the callout header and the item's ^iid. A
            # gap id equal to the item id, or an anchor written outside the
            # callout, must not pass (mirrors verify_output.py).
            if iid in markers:
                idx = markers[iid][0]
                header = nc.find_callout_header(lines, idx)
                inside = header is not None and any(
                    header < j < idx for j in markers[gid]
                )
                if not inside:
                    errors.append(
                        f"gap '{gid}' on item '{iid}' has its ^{gid} anchor "
                        f"outside the item's callout (must be inside, before "
                        f"^{iid})"
                    )

    figure_ids = [
        f.get("id", "")
        for item in section.get("items", [])
        for f in item.get("figures", [])
        if f.get("id")
    ]
    if figure_ids:
        present = nc.figure_marker_ids(text)
        for fid in figure_ids:
            if fid not in present:
                errors.append(
                    f"figure '{fid}' has no fenced latex block carrying a "
                    f"'% figure: {fid}' marker"
                )

    lowered = text.lower()
    for tok in nc.PLACEHOLDER_TOKENS:
        if tok in lowered:
            errors.append(f"placeholder token found: {tok!r}")
    meta = nc.has_meta_commentary(text)
    if meta:
        errors.append(f"meta-commentary / ingest leak found: {meta!r}")

    return _finish(
        args, section_id, errors, warnings,
        f"OK: section '{section_id}' well-formed "
        f"({len(section.get('items', []))} items, {len(warnings)} warnings)")


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
