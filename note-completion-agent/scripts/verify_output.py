#!/usr/bin/env python3
"""Deterministic output checks for the note-completion pipeline.

Usage:
    python3 scripts/verify_output.py <manifest.json> <chapter.md>

Verifies, after the writer pass has assembled a chapter:
  (1) GAP COVERAGE   -- every gaps[].id from the manifest has its own
       ^<gap-id> anchor INSIDE its owning item's callout, and that callout
       carries real content (no placeholder tokens). A gap the planner flagged
       must never be silently dropped, and item-level non-emptiness alone is
       not accepted as proof that this particular gap was filled.
  (2) LINK RESOLUTION -- every internal [[#^id|...]] link resolves to a
       ^id block that actually exists in the chapter, and every manifest item
       id has its own ^block-id present (duplicates are an error).
  (3) DEPENDENCY CITATION -- every item's `requires` target is cited by a
       wikilink inside that item's own callout, so no assertion rests on
       material the reader has not been pointed back to. A missing citation is
       a hard error.
  (4) META SILENCE   -- no meta-commentary about the source notes' flaws and
       no raw-ingest tokens ("[illegible]", "[?]", ...) survive into output.

Exits 0 when clean, 1 otherwise. Errors are attributed to the section id that
owns the offending item, so the orchestrator knows which writer to re-invoke.
"""

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import _nc_common as nc


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("chapter")
    parser.add_argument(
        "--strict",
        action="store_true",
        help="treat statement-atomicity warnings as failures (exit 1)",
    )
    args = parser.parse_args(argv)

    try:
        manifest = nc.load_manifest(args.manifest)
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read manifest: {exc}", file=sys.stderr)
        return 1
    try:
        text = Path(args.chapter).read_text(encoding="utf-8")
    except OSError as exc:
        print(f"ERROR: cannot read chapter: {exc}", file=sys.stderr)
        return 1
    lines = text.splitlines()

    section_of_item = {}
    gaps_of_item = {}
    requires_of_item = {}
    for section, item in nc.iter_items(manifest):
        iid = item["id"]
        section_of_item[iid] = section["id"]
        gaps_of_item[iid] = item.get("gaps", [])
        requires_of_item[iid] = item.get("requires", [])

    markers = nc.find_markers(lines)
    errors = []
    warnings = []
    total_gaps = 0
    filled_gaps = 0

    # (1) Gap coverage + per-item block presence + per-gap anchor.
    for iid in sorted(section_of_item):
        sid = section_of_item[iid]
        if iid not in markers:
            errors.append(f"[section {sid}] item '{iid}' has no ^block-id in the chapter")
            continue
        idxs = markers[iid]
        if len(idxs) > 1:
            errors.append(f"[section {sid}] block-id '^{iid}' appears {len(idxs)} times (must be unique)")
        idx = idxs[0]
        header = nc.find_callout_header(lines, idx)
        if header is None:
            errors.append(f"[section {sid}] item '^{iid}' is not inside a callout block")
            continue
        body = nc.callout_body_for(lines, header, idx)
        ctype = nc.callout_type(lines, header)
        for target, chapter in nc.missing_requires(body, requires_of_item[iid]):
            link = (f"[[{chapter}#^{target}|...]]" if chapter
                    else f"[[#^{target}|...]]")
            errors.append(
                f"[section {sid}] item '{iid}' requires ^{target} but its "
                f"callout does not cite it; add {link} at the point of use"
            )
        if ctype in nc.STATEMENT_TYPES:
            for problem in nc.statement_callout_problems(body, ctype):
                warnings.append(
                    f"[section {sid}] statement '{iid}' ({ctype}): {problem}"
                )
        lowered = body.lower()
        body_ok = len(body.strip()) >= 40 and not any(
            tok in lowered for tok in nc.PLACEHOLDER_TOKENS
        )
        for gap in gaps_of_item[iid]:
            total_gaps += 1
            gid = gap["id"]
            gap_idxs = [j for j in markers.get(gid, []) if header < j < idx]
            if not gap_idxs:
                errors.append(
                    f"[section {sid}] gap '{gid}' on item '{iid}' has no ^anchor "
                    f"inside the item's callout (not demonstrably filled)"
                )
            elif not body_ok:
                errors.append(
                    f"[section {sid}] gap '{gid}' on item '{iid}' is NOT filled "
                    f"(callout body is empty/a placeholder)"
                )
            else:
                filled_gaps += 1

    # (2) Link resolution: internal links must resolve within the chapter;
    # external `[[<chapter>#^id]]` continuity links must resolve against the
    # sibling completed chapter when it can be located.
    subject_dir = Path(args.chapter).resolve().parent.parent
    ext_cache = {}

    def external_markers(name):
        if name in ext_cache:
            return ext_cache[name]
        stem = name[:-len(".completed")] if name.endswith(".completed") else name
        result = None
        for cand in (
            subject_dir / stem / f"{name}.md",
            subject_dir / f"{name}.md",
            subject_dir / stem / f"{stem}.completed.md",
        ):
            if cand.is_file():
                try:
                    sib = cand.read_text(encoding="utf-8").splitlines()
                except OSError:
                    continue
                result = nc.find_markers(sib)
                break
        ext_cache[name] = result
        return result

    for line_no, line in enumerate(lines, 1):
        for m in nc.WIKI_RE.finditer(line):
            chapter, target = m.group("chapter"), m.group("id")
            if chapter is None or chapter.strip() in ("", "#"):
                if target not in markers:
                    errors.append(
                        f"[line {line_no}] link [[#{target}]] does not resolve: "
                        f"no ^block-id '^{target}' in the chapter"
                    )
                elif target not in section_of_item:
                    errors.append(f"[line {line_no}] link '^{target}' is not a manifest item id")
            else:
                name = chapter.strip()
                sib = external_markers(name)
                if sib is not None and target not in sib:
                    errors.append(
                        f"[line {line_no}] external link [[{name}#^{target}]] "
                        f"does not resolve: no ^{target} block in '{name}'"
                    )

    # (4) Meta-commentary / ingest-leak silence.
    meta = nc.has_meta_commentary(text)
    if meta:
        errors.append(f"meta-commentary / ingest leak found in output: {meta!r}")

    for warning in warnings:
        print(f"WARNING: {warning}", file=sys.stderr)

    if errors:
        print("OUTPUT CHECKS FAILED:", file=sys.stderr)
        for err in errors:
            print(f"  - {err}", file=sys.stderr)
        return 1

    link_count = sum(len(nc.WIKI_RE.findall(line)) for line in lines)
    print(f"OK: {len(section_of_item)} items present with unique block-ids; "
          f"{filled_gaps}/{total_gaps} gaps verifiably filled; "
          f"{link_count} links resolve; no meta-commentary detected; "
          f"{len(warnings)} warnings.")
    if warnings and args.strict:
        print(f"STRICT: {len(warnings)} warning(s) treated as failure",
              file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
