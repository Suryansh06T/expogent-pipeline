#!/usr/bin/env python3
"""Conservatively clean rendered note pages before the ingest stage.

`render_pdf.sh` rasterizes a PDF to PNGs; this script applies a *gentle*,
deterministic ImageMagick pass to those images so faint handwriting and low
scanner contrast survive better into the multimodal transcript. It is
deliberately conservative -- it never deskews (the pages are digital renders,
not photographs), never thresholds to pure black/white, and by default keeps
colour, because ingest must faithfully record annotations the source carries.

Default ops: auto-orient, a 1% contrast stretch, and a small-fuzz margin trim
(with a blank-page guard that refuses a trim which would shrink a page below
10% of its area). Everything is optional and overridable by flag.

This step is best-effort by design: if ImageMagick is unavailable or a page
fails, the caller falls back to the untouched render. It is also **opt-in**:
the pass is a no-op unless `EXPOGENT_PREPROCESS` is set to `1`/`on`/`true`
(an A/B measured no reliable win, so production keeps the untouched renders
by default; the message is `PREPROCESSED= 0 skipped=disabled`).

Usage:
    python3 scripts/preprocess_pages.py <pages_dir> [--out DIR]
        [--gray] [--no-contrast] [--sharpen] [--trim PCT | --no-trim]
        [--scale PCT] [--dry-run] [--quiet]

The FIRST stdout line is machine-readable:
    PREPROCESSED= <n> dir=<dir> ops=<comma,list>
followed by one `page=<name> before=WxH after=WxH` line per page. Without
`--out` the pages are rewritten in place (safe: the render cache outside the
scratch dir keeps the pristine originals). Exit 0 on success, 1 on error, 2 on
bad arguments.
"""

import argparse
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

EXIT_OK, EXIT_ERR, EXIT_USAGE = 0, 1, 2

PAGE_RE = re.compile(r"-page-(\d+)\.png$")

# A trim that leaves less than this fraction of the original area is almost
# certainly a blank or near-blank page; keep the untrimmed render instead.
MIN_TRIM_AREA_FRACTION = 0.10

ENABLE_VALUES = {"1", "on", "true", "yes", "enable", "enabled"}


def find_magick():
    for name in ("magick", "convert"):
        path = shutil.which(name)
        if path:
            return path
    return None


def page_number(path):
    m = PAGE_RE.search(path.name)
    return int(m.group(1)) if m else -1


def find_pages(directory):
    return sorted(directory.glob("*-page-*.png"), key=page_number)


def image_size(magick, path):
    out = subprocess.run(
        [magick, "identify", "-format", "%wx%h", str(path)],
        check=True, capture_output=True, text=True,
    ).stdout.strip()
    return out


def _area(size):
    try:
        w, h = size.lower().split("x")
        return int(w) * int(h)
    except ValueError:
        return 0


def build_ops(args, *, include_trim=True):
    """Return the ImageMagick option list (excluding input/output)."""
    ops = ["-auto-orient"]
    if args.gray:
        ops += ["-colorspace", "Gray"]
    if not args.no_contrast:
        ops += ["-contrast-stretch", "1%x1%"]
    if args.sharpen:
        ops += ["-sharpen", "0x1"]
    if args.scale:
        ops += ["-resize", f"{args.scale}%"]
    if include_trim and args.trim is not None:
        ops += ["-fuzz", f"{args.trim}%", "-trim", "+repage"]
    return ops


def run_magick(magick, src, dst, ops):
    subprocess.run(
        [magick, str(src), *ops, "-strip", str(dst)],
        check=True, capture_output=True, text=True,
    )


def process_page(magick, src, dst, ops, ops_no_trim, trim_requested, quiet):
    """Apply ops to one page; guard a pathological trim. Returns before/after."""
    before = image_size(magick, src)
    with tempfile.TemporaryDirectory(dir=str(dst.parent)) as td:
        tmp = Path(td) / dst.name
        try:
            run_magick(magick, src, tmp, ops)
        except subprocess.CalledProcessError as exc:
            raise RuntimeError((exc.stderr or str(exc)).strip()[:200]) from exc
        after = image_size(magick, tmp)
        if (trim_requested and _area(after)
                and _area(after) < MIN_TRIM_AREA_FRACTION * _area(before)):
            # Blank/near-blank page: the trim collapsed it. Redo without trim.
            if not quiet:
                print(f"  trim-guard: {src.name} {before}->{after}, "
                      f"keeping untrimmed render", file=sys.stderr)
            run_magick(magick, src, tmp, ops_no_trim)
            after = image_size(magick, tmp)
        os.replace(tmp, dst)
    return before, after


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("directory", help="render dir holding *-page-*.png files")
    parser.add_argument("--out", help="write cleaned pages here instead of in place")
    parser.add_argument("--gray", action="store_true",
                        help="convert to grayscale (off by default: keeps colour)")
    parser.add_argument("--no-contrast", action="store_true",
                        help="skip the 1%% contrast stretch")
    parser.add_argument("--sharpen", action="store_true",
                        help="add a mild unsharp (off by default)")
    parser.add_argument("--trim", type=float, default=3.0, metavar="PCT",
                        help="margin-trim fuzz percent (default 3; 0 = exact)")
    parser.add_argument("--no-trim", dest="trim", action="store_const", const=None,
                        help="disable margin trimming")
    parser.add_argument("--scale", type=int, metavar="PCT",
                        help="resize to PCT%% (off by default; lossy)")
    parser.add_argument("--dry-run", action="store_true",
                        help="print the plan without touching any file")
    parser.add_argument("--quiet", action="store_true", help="suppress notes")
    args = parser.parse_args(argv)

    if os.environ.get("EXPOGENT_PREPROCESS", "").strip().lower() not in ENABLE_VALUES:
        print("PREPROCESSED= 0 skipped=disabled")
        return EXIT_OK

    src_dir = Path(args.directory)
    if not src_dir.is_dir():
        print(f"ERROR: not a directory: {src_dir}", file=sys.stderr)
        return EXIT_ERR

    pages = find_pages(src_dir)
    if not pages:
        print(f"ERROR: no *-page-*.png files in {src_dir}", file=sys.stderr)
        return EXIT_ERR

    if args.trim is not None and args.trim < 0:
        parser.error("--trim must be >= 0")
    if args.scale is not None and args.scale <= 0:
        parser.error("--scale must be > 0")

    ops = build_ops(args, include_trim=True)
    ops_no_trim = build_ops(args, include_trim=False)
    ops_label = ",".join(o.lstrip("-") for o in ops)

    out_dir = Path(args.out) if args.out else src_dir
    if args.out and not args.dry_run:
        out_dir.mkdir(parents=True, exist_ok=True)

    magick = find_magick()
    if magick is None and not args.dry_run:
        print("ERROR: ImageMagick (magick/convert) not found", file=sys.stderr)
        return EXIT_ERR

    if args.dry_run:
        print(f"PREPROCESSED= {len(pages)} dir={out_dir} ops={ops_label} dry-run=1")
        for p in pages:
            print(f"page={p.name} before=? after=?")
        return EXIT_OK

    # The machine-readable summary is the FIRST line, so the orchestrator can
    # note it before reading the per-page detail.
    print(f"PREPROCESSED= {len(pages)} dir={out_dir} ops={ops_label}")
    for src in pages:
        dst = out_dir / src.name
        try:
            before, after = process_page(magick, src, dst, ops, ops_no_trim,
                                         args.trim is not None, args.quiet)
        except Exception as exc:  # noqa: BLE001 - best-effort by contract
            print(f"ERROR: {src.name}: {exc}", file=sys.stderr)
            return EXIT_ERR
        if not args.quiet:
            print(f"page={src.name} before={before} after={after}")
    return EXIT_OK


if __name__ == "__main__":
    sys.exit(main())
