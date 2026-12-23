#!/usr/bin/env python3
"""Migrate legacy manifests and resolve mechanical anchor collisions.

The normalizer already knows how to turn a legacy item-level `diagrams` field
into `figures`; this wrapper applies it to a whole output tree, then runs the
deterministic repair pass only when validation still fails (the remaining
cases are item/section anchor collisions). It is idempotent and never touches
section text or assembled chapters.

Usage:
    python3 tools/migrate_manifests.py [PATH ...] [--apply] [--include-prev]
                                       [--json]

PATH defaults to `Output`. By default `prev/` and `samples/` trees are skipped
because they are historical snapshots, not live manifests. Without `--apply`
the migration runs on temporary copies and reports what would change.

Exit 0 when every selected manifest validates after migration, 1 otherwise.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NC = ROOT / "note-completion-agent"
SCRIPTS = NC / "scripts"

SKIP_NAMES = {"samples"}


def iter_manifests(paths, include_prev=False):
    skip = SKIP_NAMES if include_prev else SKIP_NAMES | {"prev"}
    seen = set()
    for raw in paths:
        base = Path(raw)
        if base.is_file():
            candidates = [base] if base.name.endswith(".manifest.json") else []
        elif base.is_dir():
            candidates = sorted(base.rglob("*.manifest.json"))
        else:
            continue
        for path in candidates:
            if not path.name.endswith(".manifest.json"):
                continue
            try:
                parts = path.relative_to(base).parts
            except ValueError:
                parts = path.parts
            if any(part in skip or part.startswith(".")
                   for part in parts[:-1]):
                continue
            resolved = path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            yield path


def run(script, path):
    return subprocess.run(
        [sys.executable, str(SCRIPTS / script), str(path)],
        cwd=str(NC), capture_output=True, text=True,
    )


def figure_ids(path):
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return []
    return [fig.get("id", "")
            for section in data.get("sections", [])
            for item in section.get("items", [])
            for fig in (item.get("figures", []) + item.get("diagrams", []))]


def same_json(left, right):
    """True when two byte strings carry the same JSON value.

    `normalize_manifest.py` emits a compact file without a trailing newline;
    treating that byte-level difference as a migration would rewrite most of
    the corpus for no reason, so only semantic changes count.
    """
    try:
        return json.loads(left.decode("utf-8")) == json.loads(
            right.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError):
        return False


def migrate_one(path, apply):
    before = path.read_bytes()
    before_figs = figure_ids(path)
    work_path = path.resolve()
    tmp = None
    if not apply:
        tmp = tempfile.TemporaryDirectory()
        work_path = Path(tmp.name) / path.name
        shutil.copyfile(path, work_path)

    normalized = run("normalize_manifest.py", work_path)
    valid = run("validate_manifest.py", work_path)
    repaired = None
    if normalized.returncode == 0 and valid.returncode != 0:
        repaired = run("repair_manifest.py", work_path)
        valid = run("validate_manifest.py", work_path)

    after = work_path.read_bytes()
    after_figs = figure_ids(work_path)
    changed = not same_json(before, after)
    if apply and not changed and before != after:
        # Preserve the original bytes (usually just a trailing newline) when
        # the JSON value did not change.
        path.write_bytes(before)
        after = before
        after_figs = before_figs
    record = {
        "path": str(path),
        "changed": changed,
        "valid": valid.returncode == 0,
        "normalized": normalized.stdout.strip(),
        "repaired": repaired.stdout.strip() if repaired else "",
        "figure_ids_changed": before_figs != after_figs,
        "errors": "" if valid.returncode == 0 else
                  (valid.stdout + valid.stderr).strip(),
    }
    if tmp is not None:
        tmp.cleanup()
    return record


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*", default=None,
                        help="manifest files or directories (default: Output)")
    parser.add_argument("--apply", action="store_true",
                        help="write the migrated manifests in place")
    parser.add_argument("--include-prev", action="store_true",
                        help="also migrate historical prev/ manifests")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    paths = args.paths or [str(ROOT / "Output")]
    records = [migrate_one(path, args.apply)
               for path in iter_manifests(paths, args.include_prev)]

    if args.json:
        print(json.dumps(records, indent=2))
    else:
        for rec in records:
            status = "OK" if rec["valid"] else "FAIL"
            if rec["changed"]:
                status += " MIGRATED" if rec["valid"] else " CHANGED"
            print(f"{status:18s} {rec['path']}")
            if rec["normalized"]:
                print(f"  {rec['normalized']}")
            if rec["repaired"]:
                print(f"  {rec['repaired']}")
            if rec["figure_ids_changed"]:
                print("  WARNING: figure ids changed; check completed.md markers")
            if not rec["valid"]:
                for line in rec["errors"].splitlines()[:8]:
                    print(f"  {line}")
        mode = "applied" if args.apply else "dry-run"
        bad = sum(1 for rec in records if not rec["valid"])
        changed = sum(1 for rec in records if rec["changed"])
        print(f"{mode}: {len(records)} manifest(s), {changed} changed, "
              f"{bad} invalid")

    return 0 if all(rec["valid"] for rec in records) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
