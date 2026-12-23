#!/usr/bin/env python3
"""Deterministically repair a manifest's structural mistakes in place.

`validate_manifest.py` rejects a manifest on a handful of *mechanical* errors
that are unambiguous to fix without any model call:

  - duplicate section ids, or a section id colliding with an item id (sections
    are not referenced by items, so the section side is renamed);
  - duplicate item ids (the first occurrence keeps the id; later ones are
    suffixed, so existing references keep pointing at the canonical item);
  - a `proves` link on a non-`proof` item (cleared);
  - a `proof` whose `proves` target is missing, not a theorem/lemma, or does
    not follow its statement -- the proof is re-anchored to the nearest
    preceding theorem/lemma (or the last one before it) and relocated to sit
    immediately after that statement; if no statement can be found at all the
    item is demoted to a `remark` rather than left in a state that stops the
    pipeline;
  - a `requires` edge that is empty, points at itself, points forward, points
    at a `proof`/`solution`, or names a non-existent item -- retargeted to the
    establishing statement where that is unambiguous, otherwise dropped;
  - a `resolved_links` entry whose internal target does not exist, or whose
    external target omits `target_chapter` (dropped).

Every repair is deterministic and content-preserving where a safe target
exists; the script never invents exposition. It re-runs cleanly (idempotent)
and rewrites the manifest minified on success. Run it after
`normalize_manifest.py` and before `validate_manifest.py`.

Usage:
    python3 scripts/repair_manifest.py <manifest.json> [--dry-run]

Exit 0 on success (including "nothing to repair"), 1 on a read/parse error.
"""

import argparse
import json
import sys
from pathlib import Path

THEOREM_LIKE = ("theorem", "lemma")
PROOF_LIKE = ("proof", "solution")


def _unique(candidate, used):
    if candidate not in used:
        return candidate
    n = 2
    while f"{candidate}-{n}" in used:
        n += 1
    return f"{candidate}-{n}"


def _iter_items(manifest):
    for section in manifest.get("sections") or []:
        for item in section.get("items") or []:
            yield section, item


def _rename_anchors(manifest, log):
    """Make section and item ids unique (sections yield to items)."""
    sections = manifest.get("sections") or []

    item_ids = set()
    for _sec, item in _iter_items(manifest):
        iid = item.get("id")
        if isinstance(iid, str) and iid:
            item_ids.add(iid)

    used_sections = set()
    for section in sections:
        sid = section.get("id")
        if not isinstance(sid, str) or not sid:
            continue
        if sid in used_sections or sid in item_ids:
            new = _unique(f"{sid}-sec", item_ids | used_sections)
            section["id"] = new
            log.append(f"section '{sid}' -> '{new}' (collision/duplicate)")
            used_sections.add(new)
        else:
            used_sections.add(sid)

    used_items = set()
    for _sec, item in _iter_items(manifest):
        iid = item.get("id")
        if not isinstance(iid, str) or not iid:
            continue
        if iid in used_items:
            new = _unique(f"{iid}-item", used_items | used_sections)
            item["id"] = new
            log.append(f"item '{iid}' -> '{new}' (duplicate)")
            used_items.add(new)
        else:
            used_items.add(iid)


def _repair_proofs(manifest, log):
    """Clear stray `proves`, re-anchor proofs, and place each after its target."""
    sections = manifest.get("sections") or []
    items = [it for _sec, it in _iter_items(manifest)]

    # (1) Only a proof may carry `proves`.
    for item in items:
        if item.get("type") != "proof" and (item.get("proves") or "").strip():
            old = item["proves"]
            item["proves"] = ""
            log.append(f"cleared proves='{old}' on non-proof "
                       f"'{item.get('id')}'")

    by_id = {}
    for item in items:
        iid = item.get("id")
        if iid:
            by_id[iid] = item

    # (2) Decide each proof's target, inferring when the declared one is unusable.
    desired = {}  # id(proof) -> target item
    for section, item in _iter_items(manifest):
        if item.get("type") != "proof":
            continue
        target = (item.get("proves") or "").strip()
        titem = by_id.get(target)
        if titem is not None and titem.get("type") in THEOREM_LIKE:
            desired[id(item)] = titem
            continue
        inferred = _infer_target(manifest, section, item)
        if inferred is not None:
            item["proves"] = inferred.get("id", "")
            desired[id(item)] = inferred
            log.append(f"proof '{item.get('id')}' re-anchored to "
                       f"'{inferred.get('id')}'")
        else:
            item["proves"] = ""
            item["type"] = "remark"
            log.append(f"proof '{item.get('id')}' had no provable statement; "
                       f"demoted to remark")

    # (3) Rebuild every section, dropping all proofs and re-inserting each
    # immediately after its target (stable document order for ties).
    proofs_by_target = {}
    for section, item in _iter_items(manifest):
        if item.get("type") == "proof" and id(item) in desired:
            titem = desired[id(item)]
            proofs_by_target.setdefault(id(titem), []).append((section, item))

    for section in sections:
        new_items = []
        for item in section.get("items") or []:
            if item.get("type") == "proof" and id(item) in desired:
                continue  # re-inserted below, after its target
            new_items.append(item)
            for _ps, proof in proofs_by_target.get(id(item), []):
                new_items.append(proof)
        section["items"] = new_items


def _infer_target(manifest, section, item):
    """Nearest statement that could own `proof`: earlier in its section, else
    the last statement before it anywhere in reading order."""
    items = section.get("items") or []
    for idx in range(len(items) - 1, -1, -1):
        if items[idx] is item:
            break
        if items[idx].get("type") in THEOREM_LIKE:
            return items[idx]
    last = None
    for sec in manifest.get("sections") or []:
        for other in sec.get("items") or []:
            if other is item:
                return last
            if other.get("type") in THEOREM_LIKE:
                last = other
    return last


def _global_positions(manifest):
    pos = {}
    for s_idx, section in enumerate(manifest.get("sections") or []):
        for i_idx, item in enumerate(section.get("items") or []):
            pos[item.get("id")] = (s_idx, i_idx)
    return pos


def _repair_requires(manifest, log):
    """Drop or retarget mechanical `requires` errors; deduplicate."""
    by_id = {}
    for _sec, item in _iter_items(manifest):
        if item.get("id"):
            by_id[item["id"]] = item
    pos = _global_positions(manifest)

    for _sec, item in _iter_items(manifest):
        iid = item.get("id")
        cleaned = []
        seen = set()
        for req in item.get("requires") or []:
            target = (req.get("target_id") or "").strip()
            chapter = (req.get("target_chapter") or "").strip()
            if not target:
                log.append(f"requires: dropped empty target on '{iid}'")
                continue
            if not chapter:
                titem = by_id.get(target)
                if titem is None:
                    log.append(f"requires: dropped unknown target '{target}' "
                               f"on '{iid}'")
                    continue
                if titem.get("type") in PROOF_LIKE:
                    new_target = (titem.get("proves") or "").strip()
                    if not new_target or new_target not in by_id:
                        log.append(f"requires: dropped '{iid}' -> proof "
                                   f"'{target}'")
                        continue
                    req = dict(req)
                    req["target_id"] = new_target
                    target = new_target
                    log.append(f"requires: '{iid}' retargeted proof "
                               f"'{titem.get('id')}' -> '{new_target}'")
                if pos.get(target, (0, 0)) >= pos.get(iid, (0, 0)) or target == iid:
                    log.append(f"requires: dropped non-backward edge "
                               f"'{iid}' -> '{target}'")
                    continue
            key = (target, chapter)
            if key in seen:
                continue
            seen.add(key)
            cleaned.append(req)
        # Do not add an empty `requires` array to items that never had one:
        # the validator's grounding warning distinguishes "no fields at all"
        # from "explicitly empty", and a repair should not erase that signal.
        if cleaned or "requires" in item:
            item["requires"] = cleaned


def _repair_links(manifest, log):
    item_ids = {item.get("id") for _s, item in _iter_items(manifest)}
    for _sec, item in _iter_items(manifest):
        iid = item.get("id")
        cleaned = []
        for link in item.get("resolved_links") or []:
            scope = link.get("scope", "internal")
            target = (link.get("target_id") or "").strip()
            if scope == "external":
                if not (link.get("target_chapter") or "").strip():
                    log.append(f"resolved_links: dropped external link "
                               f"'{target}' on '{iid}' (no target_chapter)")
                    continue
            elif target not in item_ids:
                log.append(f"resolved_links: dropped unknown internal target "
                           f"'{target}' on '{iid}'")
                continue
            cleaned.append(link)
        if cleaned or "resolved_links" in item:
            item["resolved_links"] = cleaned


def repair(manifest):
    """Apply every deterministic repair in place; return the log."""
    log = []
    _rename_anchors(manifest, log)
    _repair_proofs(manifest, log)
    _repair_requires(manifest, log)
    _repair_links(manifest, log)
    return log


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    path = Path(args.manifest)
    try:
        manifest = json.loads(path.read_text(encoding="utf-8"))
    except OSError as exc:
        print(f"ERROR: cannot read manifest: {exc}", file=sys.stderr)
        return 1
    except json.JSONDecodeError as exc:
        print(f"ERROR: manifest is not valid JSON: {exc}", file=sys.stderr)
        return 1

    if not isinstance(manifest, dict):
        print("ERROR: manifest is not a JSON object", file=sys.stderr)
        return 1

    log = repair(manifest)

    if not args.dry_run:
        path.write_text(
            json.dumps(manifest, ensure_ascii=False, separators=(",", ":")),
            encoding="utf-8",
        )

    if not log:
        print("REPAIRED: nothing to repair")
        return 0
    print(f"REPAIRED: {len(log)} change(s)")
    for entry in log:
        print(f"  - {entry}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
