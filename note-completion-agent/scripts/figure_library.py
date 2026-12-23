#!/usr/bin/env python3
"""A shared, content-addressed library of pre-built figure snippets.

The library turns repeated figures into a copy instead of an LLM generation:
each `<id>.tex` promoted into it is stored under its `reuse_key`
(engine + figstyle version + normalized description signature, see
`_figure_common.py`), so a later manifest carrying the same figure resolves to
the stored asset with no model call and no render/inspect loop. Because the
style version is part of the key, a change to `figstyle.tex`/`figstyle.py`
invalidates every entry rather than serving a stale look.

Layout::

    <libdir>/index.json          the catalog (engine, description, source)
    <libdir>/<reuse_key>.tex     the stored snippet

No LLM, no network. `promote` copies only files that already exist, so it can
never invent a figure; `verify` reports entries whose asset is missing or was
built against a different figstyle version.

Usage:
    python3 scripts/figure_library.py init  <libdir>
    python3 scripts/figure_library.py list  <libdir> [--json]
    python3 scripts/figure_library.py verify <libdir>
    python3 scripts/figure_library.py lookup <libdir> <manifest.json> [--json]
    python3 scripts/figure_library.py promote <libdir> <figures_dir> \
        <manifest.json> [--force] [--source {freeform,all}]

`promote --source freeform` (the default) caches only figures the resolver left
untagged as freeform, i.e. the ones an LLM actually generated. Template figures
are parameterized and must re-render per instantiation, so caching them by
description would serve the wrong art on a parameter collision; `--source all`
restores the unrestricted legacy behavior.

Exit status: 0 on success, 1 on a missing/corrupt library or a verify failure,
2 on bad arguments.
"""

import argparse
import fcntl
import json
import os
import shutil
import sys
import tempfile
from contextlib import contextmanager
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _figure_common import figstyle_version, reuse_key  # noqa: E402

INDEX_VERSION = 1


def load_index(libdir):
    """Read `<libdir>/index.json`; raise on corruption or a bad version."""
    path = Path(libdir) / "index.json"
    if not path.is_file():
        raise FileNotFoundError(f"no index.json in {libdir}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or "entries" not in data:
        raise ValueError(f"{path} is not a figure-library index")
    if data.get("version") != INDEX_VERSION:
        raise ValueError(
            f"{path} has version {data.get('version')!r}, expected "
            f"{INDEX_VERSION}; re-init the library"
        )
    return data


def save_index(libdir, index):
    """Write the catalog atomically so a concurrent reader never sees a torn
    file, and a crashed run never leaves a half-written index."""
    path = Path(libdir) / "index.json"
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".index.",
                               suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(
                json.dumps(index, ensure_ascii=False, indent=2,
                           sort_keys=True) + "\n"
            )
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, path)
    except BaseException:
        try:
            os.unlink(tmp)
        except OSError:
            pass
        raise


@contextmanager
def index_lock(libdir):
    """Serialise read-modify-write updates to the shared figure library.

    Each subject build promotes figures independently; without the lock two
    concurrent promotes can load the same index and the last save silently
    drops the other's entries.
    """
    path = Path(libdir) / ".index.lock"
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "a+", encoding="utf-8") as fh:
        fcntl.flock(fh.fileno(), fcntl.LOCK_EX)
        try:
            yield
        finally:
            fcntl.flock(fh.fileno(), fcntl.LOCK_UN)


def empty_index():
    return {"version": INDEX_VERSION,
            "figstyle_version": figstyle_version(),
            "entries": {}}


def iter_figures(manifest):
    """Yield every planned figure dict in the manifest."""
    for section in manifest.get("sections", []):
        for item in section.get("items", []):
            for fig in item.get("figures", []):
                yield fig


def figure_key(fig, style=None):
    return reuse_key(fig.get("engine", ""), fig.get("description", ""), style)


def lookup(index, manifest, style=None):
    """Return a list of (reuse_key, figure, hit: bool) for a manifest."""
    results = []
    style = style or index.get("figstyle_version") or figstyle_version()
    for fig in iter_figures(manifest):
        key = figure_key(fig, style)
        hit = key in index["entries"]
        results.append((key, fig, hit))
    return results


def cmd_init(libdir, args):
    path = Path(libdir)
    path.mkdir(parents=True, exist_ok=True)
    index_path = path / "index.json"
    if index_path.exists() and not args.force:
        print(f"exists: {index_path} (use --force to reset)")
        return 0
    save_index(path, empty_index())
    print(f"initialized {index_path}")
    return 0


def cmd_list(libdir, args):
    index = load_index(libdir)
    entries = index["entries"]
    if args.json:
        print(json.dumps(index, ensure_ascii=False, indent=2, sort_keys=True))
        return 0
    print(f"library: {libdir}")
    print(f"figstyle_version: {index.get('figstyle_version')}")
    print(f"entries: {len(entries)}")
    for key, entry in sorted(entries.items()):
        print(f"  {key}  [{entry.get('engine', '?')}] "
              f"{entry.get('description', '')[:80]}")
    return 0


def cmd_verify(libdir, args):
    index = load_index(libdir)
    current = figstyle_version()
    problems = []
    for key, entry in sorted(index["entries"].items()):
        asset = Path(libdir) / entry.get("asset", "")
        if not asset.is_file():
            problems.append(f"{key}: missing asset {entry.get('asset')}")
        if entry.get("figstyle_version") != current:
            problems.append(
                f"{key}: built for figstyle {entry.get('figstyle_version')}, "
                f"current is {current} (stale)"
            )
    if problems:
        for problem in problems:
            print(f"FAIL {problem}")
        print(f"{len(problems)} problem(s) in {libdir}")
        return 1
    print(f"ok: {len(index['entries'])} entries, none stale")
    return 0


def cmd_lookup(libdir, args):
    index = load_index(libdir)
    manifest = json.loads(Path(args.paths[0]).read_text(encoding="utf-8"))
    results = lookup(index, manifest)
    hits = sum(1 for _, _, hit in results if hit)
    if args.json:
        print(json.dumps([
            {"key": key, "id": fig.get("id", ""), "engine": fig.get("engine", ""),
             "hit": hit} for key, fig, hit in results
        ], indent=2))
        return 0
    for key, fig, hit in results:
        print(f"{'HIT ' if hit else 'MISS'} {fig.get('id', '?'):32s} {key}")
    print(f"{hits}/{len(results)} hit")
    return 0


def cmd_promote(libdir, args):
    with index_lock(libdir):
        return _promote(libdir, args)


def _promote(libdir, args):
    index = load_index(libdir)
    current = figstyle_version()
    figdir = Path(args.paths[0])
    manifest = json.loads(Path(args.paths[1]).read_text(encoding="utf-8"))
    added = 0
    kept = 0
    missing = []
    skipped = 0
    only_freeform = args.source == "freeform"
    for fig in iter_figures(manifest):
        if only_freeform and fig.get("source") != "freeform":
            skipped += 1
            continue
        fid = fig.get("id", "")
        snippet = figdir / f"{fid}.tex"
        if not snippet.is_file():
            missing.append(fid)
            continue
        key = figure_key(fig, index.get("figstyle_version") or current)
        if key in index["entries"] and not args.force:
            kept += 1
            continue
        asset = f"{key}.tex"
        shutil.copyfile(snippet, Path(libdir) / asset)
        index["entries"][key] = {
            "engine": fig.get("engine", ""),
            "description": fig.get("description", ""),
            "asset": asset,
            "figstyle_version": index.get("figstyle_version") or current,
        }
        added += 1
    save_index(libdir, index)
    suffix = f", {skipped} not freeform" if only_freeform else ""
    print(f"promote: {added} added, {kept} already present, "
          f"{len(missing)} without a snippet{suffix}")
    for fid in missing:
        print(f"  no snippet: {fid}")
    return 0


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command",
                        choices=["init", "list", "verify", "lookup", "promote"])
    parser.add_argument("libdir")
    parser.add_argument("paths", nargs="*",
                        help="lookup: <manifest>; promote: <figures_dir> "
                             "<manifest>")
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--force", action="store_true")
    parser.add_argument("--source", choices=["freeform", "all"], default="freeform",
                        help="promote: which figures to cache "
                             "(default: freeform only)")
    args = parser.parse_args(argv)

    if args.command == "init":
        return cmd_init(args.libdir, args)
    if args.command == "list":
        return cmd_list(args.libdir, args)
    if args.command == "verify":
        return cmd_verify(args.libdir, args)

    need = 1 if args.command == "lookup" else 2
    if len(args.paths) != need:
        print(f"ERROR: {args.command} needs {need} path argument(s) after "
              f"<libdir>", file=sys.stderr)
        return 2
    try:
        if args.command == "lookup":
            return cmd_lookup(args.libdir, args)
        return cmd_promote(args.libdir, args)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
