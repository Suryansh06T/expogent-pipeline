#!/usr/bin/env python3
"""Emit the exact per-section writing brief for one manifest section.

Usage:
    python3 scripts/section_prompt.py <manifest.json> <section_id> \
        <sections_dir> <figures_dir>

Prints the complete brief the orchestrator uses to write one section: the
section's JSON slice (compact), a one-line cross-section index of every other
section, and any pre-generated figure LaTeX inlined under its id. Keeping this
deterministic stops the orchestrator from hand-rebuilding JSON (and silently
dropping a figure snippet) for every section. No LLM, no network.
"""

import json
import sys
from pathlib import Path


def build_prompt(manifest, section_id, sections_dir, figures_dir):
    sections = manifest.get("sections", [])
    index = next(
        (i for i, s in enumerate(sections) if s.get("id") == section_id), None
    )
    if index is None:
        raise ValueError(f"section '{section_id}' not found in manifest")
    section = sections[index]
    nn = f"{index + 1:02d}"
    out_path = str(Path(sections_dir) / f"{nn}-{section_id}.md")

    index_lines = []
    for other in sections:
        if other.get("id") == section_id:
            continue
        summary = (other.get("summary") or "").strip()
        if len(summary) > 120:
            summary = summary[:117].rstrip() + "..."
        entry = f"{other.get('id')} \u2014 {other.get('title')}"
        if summary:
            entry += f": {summary}"
        index_lines.append(entry)

    # Deterministic dependency index: for every item in THIS section, resolve
    # each `requires` target to the material the writer must cite. The writer
    # never sees other sections' item ids, so without this it cannot link a
    # dependency that lives in another section or chapter.
    where = {}
    for s in sections:
        for it in s.get("items", []):
            where[it.get("id")] = (it.get("type"), s.get("id"), s.get("title"))
    dependency_lines = []
    for item in section.get("items", []):
        for req in item.get("requires", []):
            target = (req.get("target_id") or "").strip()
            if not target:
                continue
            chapter = (req.get("target_chapter") or "").strip()
            use = (req.get("use") or "").strip()
            ttype, tsid, ttitle = where.get(target, (None, None, None))
            if chapter:
                loc = f"chapter '{chapter}' (external)"
            elif tsid == section_id:
                loc = "this section"
            elif tsid:
                loc = f"section '{tsid}' \u2014 {ttitle}"
            else:
                loc = "UNKNOWN (not in manifest)"
            entry = (
                f"{item.get('id')} requires ^{target} "
                f"[{ttype or '?'}; {loc}]"
            )
            if use:
                entry += f" -- {use}"
            dependency_lines.append(entry)

    figure_ids = [
        f.get("id")
        for item in section.get("items", [])
        for f in item.get("figures", [])
        if f.get("id")
    ]
    snippets = []
    for fid in figure_ids:
        snippet = Path(figures_dir) / f"{fid}.tex"
        if snippet.is_file():
            body = snippet.read_text(encoding="utf-8").rstrip()
            snippets.append(f"{fid}:\n{body}")

    parts = [
        f"Write the markdown for section {section_id} "
        f"('{section.get('title', '')}') of the manifest below to {out_path}.",
        "If the section has a non-empty `intro`, emit it as a short unboxed "
        "paragraph under the heading, before the first callout. Here is the "
        "full detail for YOUR section only, followed by the cross-section "
        "index of all other sections for linking:",
        json.dumps(section, ensure_ascii=False, separators=(",", ":")),
    ]
    if index_lines:
        parts.append("\n".join(index_lines))
    if dependency_lines:
        parts.append(
            "Dependency index -- for each item below you MUST cite every listed "
            "target with a wikilink at the point of use and show the connecting "
            "step. Use [[#^id|descriptive text]] for a target in this same "
            "chapter and [[chapter#^id|descriptive text]] for an external "
            "target. Do not restate a target's content as if it were obvious; "
            "link it and derive from it:"
        )
        parts.append("\n".join(dependency_lines))
    if snippets:
        parts.append(
            "Pre-generated LaTeX for this section's figures -- paste each "
            "verbatim under its `% figure: <id>` marker; draw any figure not "
            "listed here yourself from its description:"
        )
        parts.append("\n\n".join(snippets))
    return "\n\n".join(parts)


def main(argv):
    if len(argv) != 4:
        print("usage: python3 scripts/section_prompt.py <manifest.json> "
              "<section_id> <sections_dir> <figures_dir>", file=sys.stderr)
        return 2
    manifest_path, section_id, sections_dir, figures_dir = argv
    try:
        manifest = json.loads(Path(manifest_path).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"ERROR: cannot read manifest: {exc}", file=sys.stderr)
        return 1
    try:
        print(build_prompt(manifest, section_id, sections_dir, figures_dir))
    except ValueError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
