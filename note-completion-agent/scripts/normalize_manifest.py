#!/usr/bin/env python3
"""Deterministically rename colliding or duplicate anchor ids in a manifest.

Usage:
    python3 scripts/normalize_manifest.py <manifest.json>

As a recovery measure, if the file is not directly valid JSON it is first
scrubbed of a leaked ``<think>...</think>`` block and markdown code fences, and
the outermost balanced ``{...}`` object is extracted (string-aware). This
rescues a manifest the planner wrapped in prose or a fence -- which would
otherwise be a hard failure and force a fresh planner run -- without inventing
any content. If the scrub still does not yield JSON, the original parse error
is reported and the file is left untouched.

Section, item, gap, and figure ids all become `^<id>` anchors in the rendered
chapter, so they share one namespace: two of them being equal makes the anchor
ambiguous and `validate_manifest.py` rejects the manifest before any section is
written. The planner is instructed to keep the namespaces disjoint (gap ids
prefixed `gap-`, figure ids prefixed `fig-`), but models drift.

This helper is the deterministic safety net. It first migrates the legacy item
key `diagrams` (`kind`/`description`/`page`) to the current `figures` shape
(`kind`->`engine`) so older planners' output still validates. It then treats
section and item ids as primary and never changes them (they are referenced by
`proves`/`requires`/`resolved_links`), and renames any gap or figure id that
collides with an already-used id -- or that duplicates another gap/figure -- to
a unique `<base>-gap` / `<base>-fig` variant. It rewrites the manifest in place,
minified on one line (the format the rest of the pipeline expects), and prints a
one-line report of what it migrated/renamed. No LLM, no network.

Exits 0 on success (including "nothing to fix"); 1 if the file is missing or is
not a JSON object.
"""

import json
import re
import sys
from pathlib import Path

_THINK = re.compile(r"<think\b[^>]*>.*?</think\s*>", re.DOTALL | re.IGNORECASE)
_FENCE = re.compile(r"^\s*```.*?$", re.MULTILINE)


def _strip_noise(text):
    """Remove a leaked reasoning block and any markdown code fences."""
    return _FENCE.sub("", _THINK.sub("", text))


def _extract_object(text):
    """Return the outermost balanced ``{...}`` substring, or raise ValueError."""
    start = text.find("{")
    if start < 0:
        raise ValueError("no '{' found")
    depth = 0
    in_str = False
    escaped = False
    for i in range(start, len(text)):
        ch = text[i]
        if in_str:
            if escaped:
                escaped = False
            elif ch == "\\":
                escaped = True
            elif ch == '"':
                in_str = False
            continue
        if ch == '"':
            in_str = True
        elif ch == "{":
            depth += 1
        elif ch == "}":
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    raise ValueError("unbalanced braces: reply is truncated")


def _load_manifest(path):
    """Parse the manifest, scrubbing leaked wrappers if a direct parse fails.

    Returns `(manifest, sanitized)`. Raises `json.JSONDecodeError` when even the
    scrubbed text is not JSON.
    """
    raw = path.read_text(encoding="utf-8")
    try:
        return json.loads(raw), False
    except json.JSONDecodeError:
        cleaned = _strip_noise(raw)
        try:
            return json.loads(cleaned), True
        except json.JSONDecodeError:
            return json.loads(_extract_object(cleaned)), True


_FIGURE_KEYS = ("id", "engine", "description", "reason", "template",
                "params", "source", "page")


def _migrate_diagrams(manifest):
    """Migrate the legacy `diagrams` item key to the current `figures` shape.

    Returns a list of `(owner_id, figure_id)` for each migrated entry.
    """
    migrated = []
    for section in manifest.get("sections", []) or []:
        for item in section.get("items", []) or []:
            diagrams = item.get("diagrams")
            if not isinstance(diagrams, list):
                continue
            if not diagrams:
                # An empty legacy field carries no figure. Drop it instead of
                # materializing an empty `figures` array on 30+ items.
                del item["diagrams"]
                continue
            figures = item.get("figures")
            if not isinstance(figures, list):
                figures = []
                item["figures"] = figures
            for dg in diagrams:
                if not isinstance(dg, dict):
                    continue
                fig = {}
                for key, value in dg.items():
                    if key == "kind":
                        fig.setdefault("engine", value)
                    elif key in _FIGURE_KEYS:
                        fig[key] = value
                fig.setdefault("engine", "tikz")
                figures.append(fig)
                migrated.append((item.get("id"), fig.get("id", "?")))
            del item["diagrams"]
    return migrated


def _collect(manifest):
    """Return (primary_ids, gap_refs, figure_refs) in document order.

    `gap_refs`/`figure_refs` are (owner, obj, key) triples so the caller can
    mutate `obj[key]` in place. `owner` is only used for the report.
    """
    primary = []
    gaps = []
    figures = []
    for section in manifest.get("sections", []) or []:
        sid = section.get("id")
        if isinstance(sid, str) and sid:
            primary.append(("section", sid))
        for item in section.get("items", []) or []:
            iid = item.get("id")
            if isinstance(iid, str) and iid:
                primary.append(("item", iid))
            owner = iid or sid or "?"
            for gap in item.get("gaps", []) or []:
                if isinstance(gap.get("id"), str) and gap["id"]:
                    gaps.append((owner, gap))
            for figure in item.get("figures", []) or []:
                if isinstance(figure.get("id"), str) and figure["id"]:
                    figures.append((owner, figure))
    return primary, gaps, figures


def _unique(candidate, used):
    if candidate not in used:
        return candidate
    n = 2
    while f"{candidate}-{n}" in used:
        n += 1
    return f"{candidate}-{n}"


def normalize(manifest):
    """Migrate legacy diagrams, then rename colliding/duplicate gap/figure ids.

    Returns `(renames, migrations)` where `renames` is a list of
    `(kind, owner, old, new)` and `migrations` a list of `(owner, figure_id)`.
    """
    migrations = _migrate_diagrams(manifest)
    primary, gaps, figures = _collect(manifest)
    used = set()
    renames = []
    for kind, pid in primary:
        used.add(pid)

    for owner, gap in gaps:
        old = gap["id"]
        if old in used:
            new = _unique(f"{old}-gap", used)
            gap["id"] = new
            renames.append(("gap", owner, old, new))
            used.add(new)
        else:
            used.add(old)

    for owner, figure in figures:
        old = figure["id"]
        if old in used:
            new = _unique(f"{old}-fig", used)
            figure["id"] = new
            renames.append(("figure", owner, old, new))
            used.add(new)
        else:
            used.add(old)

    return renames, migrations


def main(argv):
    if len(argv) != 1:
        print("usage: python3 scripts/normalize_manifest.py <manifest.json>",
              file=sys.stderr)
        return 2
    path = Path(argv[0])

    try:
        manifest, sanitized = _load_manifest(path)
    except OSError as exc:
        print(f"ERROR: cannot read manifest: {exc}", file=sys.stderr)
        return 1
    except (json.JSONDecodeError, ValueError) as exc:
        print(f"ERROR: manifest is not valid JSON: {exc}", file=sys.stderr)
        return 1

    if not isinstance(manifest, dict):
        print("ERROR: manifest is not a JSON object", file=sys.stderr)
        return 1

    renames, migrations = normalize(manifest)

    path.write_text(
        json.dumps(manifest, ensure_ascii=False, separators=(",", ":")),
        encoding="utf-8",
    )

    if sanitized:
        print("SANITIZED: stripped leaked reasoning/fences/prose")

    if migrations:
        parts = [f"'{fid}' (on {owner})" for owner, fid in migrations]
        print(f"MIGRATED: {len(migrations)} legacy diagram(s) -> figures: "
              + "; ".join(parts))

    if not renames:
        print("NORMALIZED: no colliding or duplicate ids")
        return 0

    parts = [f"{kind} '{old}' -> '{new}' (on {owner})"
             for kind, owner, old, new in renames]
    print(f"NORMALIZED: renamed {len(renames)} id(s): " + "; ".join(parts))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
