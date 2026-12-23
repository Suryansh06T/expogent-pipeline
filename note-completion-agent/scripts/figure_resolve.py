#!/usr/bin/env python3
"""Resolve planned figures to prepared LaTeX snippets without a model call.

For each figure in a manifest, in deterministic priority order:

  1. library  -- an exact reusable asset exists for (engine, prose, style
                 version); copy it in.
  2. template -- the figure names a registered archetype with valid params;
                 render the fixed snippet. A figure with no explicit template
                 may also be routed by its params or by a conservative
                 keyword/auto-safe match.
  3. fuzzy    -- a near-duplicate library asset exists; copy it in.
  4. freeform -- nothing above applies; the figure still needs the
                 note-figure agent (LLM + vision loop).

Only tier 4 costs a model call. This script materializes tiers 1-3 as
<figures_dir>/<id>.tex and reports the remaining free-form ids so the
orchestrator can invoke note-figure on just those.

Usage:
  python3 scripts/figure_resolve.py <manifest.json> <figures_dir>
      [--library DIR] [--dry-run] [--json]

Exit 0 when resolution completes (even if free-form figures remain), 1 on an
I/O or parse error, 2 on a usage error.
"""

import argparse
import json
import shutil
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
sys.path.insert(0, str(SCRIPTS))

import figure_library as lib  # noqa: E402
from _figure_common import figstyle_version  # noqa: E402
from figure_router import choose_template, fuzzy_library_match  # noqa: E402
from figure_templates._util import TemplateError  # noqa: E402
from render_template import render_figure  # noqa: E402


def load_library(library_dir):
    if not library_dir:
        return None
    index = Path(library_dir) / "index.json"
    if not index.is_file():
        return None
    return json.loads(index.read_text(encoding="utf-8"))


def resolve(manifest, figures_dir, library_dir=None, apply=True,
            skip_existing=False):
    """Return (records, resolved_manifest) without mutating the input.

    With `skip_existing`, a free-form figure whose `<id>.tex` is already on
    disk is reported as the `existing` tier and is not handed back to the
    caller as free-form, so a resumed run only pays `note-figure` for figures
    that are genuinely missing.
    """
    libdata = load_library(library_dir)
    style = (libdata or {}).get("figstyle_version") or figstyle_version()
    figdir = Path(figures_dir)
    records = []
    for fig in lib.iter_figures(manifest):
        fid = fig.get("id", "")
        key = lib.figure_key(fig, style)
        tier = "freeform"
        info = ""
        route = "freeform"
        asset = None
        explicit_failed = False
        if libdata:
            entry = libdata["entries"].get(key)
            if entry and (Path(library_dir) / entry["asset"]).is_file():
                tier, asset = "library", entry["asset"]
                route = "library-exact"
        if tier == "freeform":
            choice = choose_template(fig)
            if choice:
                name, params, route = choice
                try:
                    snippet = render_figure({**fig, "template": name,
                                             "params": params})
                except (KeyError, TemplateError) as exc:
                    info = f"{type(exc).__name__}: {exc}"
                    explicit_failed = bool(fig.get("template"))
                    route = "freeform"
                else:
                    tier = "template"
                    if route != "explicit":
                        info = route
                    if apply:
                        figdir.mkdir(parents=True, exist_ok=True)
                        (figdir / f"{fid}.tex").write_text(snippet,
                                                           encoding="utf-8")
        if tier == "freeform" and libdata and not explicit_failed:
            match = fuzzy_library_match(libdata, fig, style)
            if match:
                match_key, entry, score = match
                asset = entry["asset"]
                if (Path(library_dir) / asset).is_file():
                    tier = "library"
                    route = "library-fuzzy"
                    info = f"fuzzy {score:.2f} {match_key}"
        if tier == "library" and apply:
            figdir.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(Path(library_dir) / asset, figdir / f"{fid}.tex")
        if (tier == "freeform" and skip_existing
                and (figdir / f"{fid}.tex").is_file()):
            tier = "existing"
            route = "existing"
        if apply and tier != "existing":
            fig["source"] = tier
        records.append({"id": fid, "key": key, "tier": tier,
                        "route": route, "note": info})
    return records, manifest


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest")
    parser.add_argument("figures_dir")
    parser.add_argument("--library")
    parser.add_argument("--dry-run", action="store_true")
    parser.add_argument("--write-manifest", action="store_true",
                        help="persist the 'source' provenance tags back to the "
                             "manifest (not with --dry-run)")
    parser.add_argument("--skip-existing", action="store_true",
                        help="report a free-form figure whose <id>.tex already "
                             "exists as 'existing' instead of free-form")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    apply = not args.dry_run
    try:
        manifest = json.loads(Path(args.manifest).read_text(encoding="utf-8"))
        records, manifest = resolve(manifest, args.figures_dir,
                                    args.library, apply=apply,
                                    skip_existing=args.skip_existing)
        if args.write_manifest and apply:
            Path(args.manifest).write_text(
                json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1

    counts = {t: 0 for t in ("library", "template", "freeform", "existing")}
    for rec in records:
        counts[rec["tier"]] += 1
    freeform = [rec["id"] for rec in records if rec["tier"] == "freeform"]

    if args.json:
        print(json.dumps({"records": records, "counts": counts,
                          "freeform": freeform}, indent=2))
        return 0
    for rec in records:
        print(f"{rec['tier'].upper():8s} {rec['id']:32s} {rec['key']}"
              + (f"  ({rec['note']})" if rec["note"] else ""))
    print(f"resolved {len(records) - len(freeform)}/{len(records)} "
          f"(library {counts['library']}, template {counts['template']}, "
          f"existing {counts['existing']}); freeform {len(freeform)}")
    if freeform:
        print("freeform ids: " + " ".join(freeform))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
