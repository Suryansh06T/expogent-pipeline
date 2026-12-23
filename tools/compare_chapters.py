#!/usr/bin/env python3
"""Compare two note-completion runs of the same chapter for quality parity.

The gate half of the cost-reduction harness. Given two scratch roots (a
baseline and a candidate), it runs the pipeline's own deterministic checkers on
both and compares the structural skeleton of the produced chapter. Prose is
allowed to differ; the things that must not differ are the skeleton (section
order, every item/gap anchor, figure ids) and the validator verdicts.

Usage:
    python3 tools/compare_chapters.py --stem ED05 \
        --a /tmp/opencode/ab/ED05-baseline \
        --b /tmp/opencode/ab/ED05-t1-writer

    # compare already-derived build dirs directly
    python3 tools/compare_chapters.py --a-build DIR --b-build DIR \
        [--a-pdf FILE] [--b-pdf FILE] [--stem ED05]

Checks:
    validate_manifest   passes on both manifests
    verify_output       passes on both manifest+chapter pairs
    headings            section heading sequence identical
    anchors             item/gap anchor id multiset identical
    callouts            callout type counts identical
    wikilinks           linked-target set identical
    figures             manifest figure (id, engine) set identical
    pages               PDF page-count delta within --page-tol (default 1)
    words               reported only (prose length is not a gate)

Exit 0 when every gated check passes.
"""

import argparse
import json
import re
import subprocess
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL_ROOT = HERE.parent
SCRIPTS = REAL_ROOT / "note-completion-agent" / "scripts"
sys.path.insert(0, str(SCRIPTS))

from note_paths import derive  # noqa: E402

HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*$", re.MULTILINE)
CALLOUT_RE = re.compile(r"^>\s*\[!(\w+)\]", re.MULTILINE)
ANCHOR_RE = re.compile(r"\^([A-Za-z0-9][A-Za-z0-9-]{1,})")
WIKILINK_RE = re.compile(r"\[\[([^\]|#]+)")


def run_check(cmd):
    proc = subprocess.run(cmd, capture_output=True, text=True)
    return proc.returncode == 0, (proc.stdout + proc.stderr).strip()


def resolve(stem, root):
    inp = None
    for cand in (root / "Notes").rglob(f"{stem}.*"):
        if cand.is_file() and cand.suffix.lower() in (".pdf", ".md"):
            inp = cand
            break
    if inp is None:
        raise SystemExit(f"ERROR: no input {stem}.* under {root}/Notes")
    return derive(inp, root)


def pdf_pages(path):
    if not path.is_file():
        return None
    try:
        out = subprocess.run(["pdfinfo", str(path)], capture_output=True,
                             text=True).stdout
        m = re.search(r"^Pages:\s+(\d+)", out, re.MULTILINE)
        if m:
            return int(m.group(1))
    except FileNotFoundError:
        pass
    data = path.read_bytes()
    return len(re.findall(rb"/Type\s*/Page[^s]", data)) or None


def scan_chapter(path):
    text = Path(path).read_text(encoding="utf-8") if Path(path).is_file() else ""
    headings = [m.group(2).strip() for m in HEADING_RE.finditer(text)]
    return {
        "exists": Path(path).is_file(),
        "bytes": len(text.encode("utf-8")),
        "words": len(text.split()),
        "headings": headings,
        "anchors": Counter(ANCHOR_RE.findall(text)),
        "callouts": Counter(t.lower() for t in CALLOUT_RE.findall(text)),
        "wikilinks": set(t.strip() for t in WIKILINK_RE.findall(text)),
        "text": text,
    }


def manifest_shape(path):
    if not Path(path).is_file():
        return None
    man = json.loads(Path(path).read_text(encoding="utf-8"))
    sections = man.get("sections", [])
    figs = {}
    for sec in sections:
        for fig in sec.get("figures", []) or []:
            figs[fig.get("id")] = fig.get("engine")
    return {
        "section_ids": [s.get("id") for s in sections],
        "section_titles": [s.get("title") for s in sections],
        "item_counts": Counter(
            it.get("type") for s in sections for it in s.get("items", []) or []),
        "gap_ids": sorted(g.get("id") for s in sections
                          for g in s.get("gaps", []) or []),
        "figures": figs,
        "title": man.get("title"),
    }


def cmp_seq(name, a, b, fails):
    if a == b:
        print(f"  ok   {name}: identical ({len(a)})")
    else:
        print(f"  FAIL {name}: differ")
        only_a = [x for x in a if x not in b][:6]
        only_b = [x for x in b if x not in a][:6]
        print(f"        a-only: {only_a}")
        print(f"        b-only: {only_b}")
        fails.append(name)


def cmp_counter(name, a, b, fails):
    if a == b:
        print(f"  ok   {name}: identical ({sum(a.values())})")
    else:
        print(f"  FAIL {name}: differ")
        keys = set(a) | set(b)
        for k in sorted(keys, key=str):
            if a[k] != b[k]:
                print(f"        {k}: a={a[k]} b={b[k]}")
        fails.append(name)


def main(argv):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--stem")
    ap.add_argument("--a", help="baseline scratch root")
    ap.add_argument("--b", help="candidate scratch root")
    ap.add_argument("--a-build")
    ap.add_argument("--b-build")
    ap.add_argument("--a-pdf")
    ap.add_argument("--b-pdf")
    ap.add_argument("--page-tol", type=int, default=1)
    ap.add_argument("--soft", action="store_true",
                    help="cross-run mode: gate only on the deterministic "
                         "validators and page delta; report (do not fail) "
                         "skeleton differences, which the stochastic planner "
                         "legitimately produces between independent runs")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args(argv)

    if args.a and args.b and args.stem:
        pa, pb = resolve(args.stem, Path(args.a)), resolve(args.stem, Path(args.b))
    elif args.a_build and args.b_build:
        pa = {"MANIFEST": str(Path(args.a_build) / f"{args.stem}.manifest.json"),
              "CHAPTER": str(Path(args.a_build) / f"{args.stem}.completed.md"),
              "TEX": str(Path(args.a_build) / f"{args.stem}.tex"),
              "EXPO_PDF": args.a_pdf or ""}
        pb = {"MANIFEST": str(Path(args.b_build) / f"{args.stem}.manifest.json"),
              "CHAPTER": str(Path(args.b_build) / f"{args.stem}.completed.md"),
              "TEX": str(Path(args.b_build) / f"{args.stem}.tex"),
              "EXPO_PDF": args.b_pdf or ""}
    else:
        ap.error("need (--stem with --a/--b) or (--a-build/--b-build)")

    fails = []
    ma, mb = pa["MANIFEST"], pb["MANIFEST"]
    ca, cb = pa["CHAPTER"], pb["CHAPTER"]

    print("== deterministic validators ==")
    for label, man in (("a", ma), ("b", mb)):
        ok, out = run_check(["python3", f"{SCRIPTS}/validate_manifest.py", man])
        print(f"  {'ok  ' if ok else 'FAIL'} validate_manifest [{label}]: "
              f"{out.splitlines()[0] if out else ''}")
        if not ok:
            fails.append(f"validate_manifest[{label}]")
    for label, man, chap in (("a", ma, ca), ("b", mb, cb)):
        if not (Path(man).is_file() and Path(chap).is_file()):
            print(f"  skip verify_output [{label}]: missing manifest/chapter")
            fails.append(f"verify_output[{label}]")
            continue
        ok, out = run_check(["python3", f"{SCRIPTS}/verify_output.py", man, chap])
        print(f"  {'ok  ' if ok else 'FAIL'} verify_output [{label}]: "
              f"{out.splitlines()[0] if out else ''}")
        if not ok:
            fails.append(f"verify_output[{label}]")

    sa, sb = scan_chapter(ca), scan_chapter(cb)
    sh_a, sh_b = manifest_shape(ma), manifest_shape(mb)
    skel = []
    print("== structural skeleton ==")
    if sh_a and sh_b:
        cmp_seq("manifest section order", sh_a["section_ids"],
                sh_b["section_ids"], skel)
        cmp_seq("section titles", sh_a["section_titles"],
                sh_b["section_titles"], skel)
        cmp_counter("manifest items by type", sh_a["item_counts"],
                    sh_b["item_counts"], skel)
        cmp_seq("gap ids", sh_a["gap_ids"], sh_b["gap_ids"], skel)
        if sh_a["figures"] == sh_b["figures"]:
            print(f"  ok   figures: identical ({len(sh_a['figures'])})")
        else:
            print(f"  DIFF figures: a={sh_a['figures']} b={sh_b['figures']}")
            skel.append("figures")
    else:
        print("  FAIL manifest shape unavailable")
        skel.append("manifest_shape")
    cmp_seq("chapter headings", sa["headings"], sb["headings"], skel)
    cmp_counter("item/gap anchors", sa["anchors"], sb["anchors"], skel)
    cmp_counter("callouts", sa["callouts"], sb["callouts"], skel)
    if sa["wikilinks"] == sb["wikilinks"]:
        print(f"  ok   wikilink targets: identical ({len(sa['wikilinks'])})")
    else:
        print("  DIFF wikilink targets: differ")
        print(f"        a-only: {sorted(sa['wikilinks'] - sb['wikilinks'])[:6]}")
        print(f"        b-only: {sorted(sb['wikilinks'] - sa['wikilinks'])[:6]}")
        skel.append("wikilinks")

    if skel and not args.soft:
        fails.extend(skel)
    elif skel:
        print(f"  note --soft: {len(skel)} skeleton difference(s) reported, "
              f"not gated (independent runs plan different-but-valid "
              f"skeletons)")

    pa_pages = pdf_pages(Path(pa["EXPO_PDF"])) if pa.get("EXPO_PDF") else None
    pb_pages = pdf_pages(Path(pb["EXPO_PDF"])) if pb.get("EXPO_PDF") else None
    print("== output size ==")
    if pa_pages and pb_pages:
        delta = abs(pa_pages - pb_pages)
        if delta <= args.page_tol:
            print(f"  ok   pages: a={pa_pages} b={pb_pages} (delta {delta})")
        else:
            print(f"  FAIL pages: a={pa_pages} b={pb_pages} (delta {delta})")
            fails.append("pages")
    else:
        print(f"  note pages: a={pa_pages} b={pb_pages}")
    print(f"  info words: a={sa['words']} b={sb['words']} | "
          f"bytes: a={sa['bytes']} b={sb['bytes']}")

    verdict = "PASS" if not fails else f"FAIL ({', '.join(fails)})"
    print(f"\nverdict: {verdict}")
    if args.json:
        print(json.dumps({
            "verdict": verdict, "fails": fails,
            "a": {"pages": pa_pages, "words": sa["words"]},
            "b": {"pages": pb_pages, "words": sb["words"]},
        }))
    return 0 if not fails else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
