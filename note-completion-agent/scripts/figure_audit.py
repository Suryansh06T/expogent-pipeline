#!/usr/bin/env python3
"""Audit the figure workload across a corpus of note-completion manifests.

Read-only and dependency-free: it walks the manifests, extracts every planned
figure, and reports what the figure stage currently costs and how much of it
could be moved onto the cheap deterministic tiers of the redesign (a shared
library hit or a parameterized archetype template):

    - corpus summary: manifests, figures, engines, figures per manifest;
    - note-figure call estimate: one call per unique reference page plus one
      for the page-less group of each manifest (the orchestrator's current
      grouping);
    - render/inspect budget: three per figure, the ceil from prompts/figure.txt;
    - reuse clusters: exact and near-duplicate normalized `description`
      signatures, i.e. figures a shared library could serve with no LLM;
    - archetype coverage: a keyword classifier over the planned figures,
      estimating how many match a template-able archetype and listing the
      unclassified remainder so templates can be prioritized.

It changes nothing and makes no LLM/network calls; it exists to size the
library/template work before any of it is built.

Usage:
    python3 scripts/figure_audit.py [PATH ...] [--json] [--top N]
                                    [--near-threshold F] [--min-cluster N]

PATH defaults to <root>/Output (root being the repository root). Any path may
be a manifest file or a directory to scan recursively for `*.manifest.json`.
Directories named `prev`, `samples`, or hidden dirs are skipped. Runs on the
importable helper functions, so `selftest.py` can exercise them too.

Exit status: 0 on a completed audit, 2 on bad arguments.
"""

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from _figure_common import jaccard as _jaccard  # noqa: E402
from _figure_common import signature, token_set as _tokens  # noqa: E402
from figure_templates import names as _template_names  # noqa: E402

_TEMPLATES = set(_template_names())

REPO_ROOT = Path(__file__).resolve().parent.parent.parent

SKIP_DIR_NAMES = {"prev", "samples"}

# Ordered archetype rules: first match wins, so put specific before general.
# Each maps a registered template name to a compiled pattern over the raw
# (lowercased) description. `figure_router.choose_template` imports this
# classifier, so the audit's coverage estimate and the resolver's routing stay
# aligned; keep every entry's name in the template registry.
_ARCHETYPES = [
    ("spacetime-lightcone", re.compile(r"\bspacetime\b|\blight[- ]?cone\b"
                                        r"|\bminkowski\b|\bretarded\b")),
    ("wavefronts", re.compile(r"\bwavefronts?\b|\bsuccessive surfaces?\b"
                              r"|\bequally spaced vertical lines\b")),
    ("subspace-venn", re.compile(r"\boverlapping subspaces?\b"
                                 r"|\bsubspace\b.*\b(?:sum|intersection)\b"
                                 r"|\bouter region\b")),
    ("complex-phase", re.compile(r"\bphasor\b|\bcomplex plane\b"
                                 r"|\bphase angle\b|\barg(?:ument)?\b")),
    ("plane-arrangement", re.compile(r"\btwo planes\b|\bplanes? (?:crossing|meeting|intersect)"
                                     r"|\bplane\b.*\btransverse line\b"
                                     r"|\bplane\b.*\baxis\b")),
    ("rotation-frames", re.compile(r"\bcoordinate frames?\b|\bsecond frame\b"
                                   r"|\bprimed axes\b|\brotated (?:frame|axes|coordinates)\b"
                                   r"|\bpassive rotation\b|\bactive rotation\b")),
    ("time-evolution", re.compile(r"\btime evolution\b|\btime axis\b"
                                  r"|\btimeline\b|\bevolution\b.*\btime"
                                  r"|\binfinitesimal steps?\b|\bexponential\b"
                                  r"|\bsequence of (?:states|operations)\b")),
    ("particle-exchange", re.compile(r"\bexchange (?:particle|boson|mapping)\b"
                                     r"|\bidentical particles\b|\bfeynman\b"
                                     r"|\bscattering diagram\b")),
    ("mixing-chambers", re.compile(r"\bmix(?:ing|er)\b|\bchambers?\b"
                                   r"|\binlets?\b.*\boutlet\b")),
    ("commutative-grid", re.compile(r"\bcommutative\b.*\bgrid\b"
                                    r"|\bcommutative diagram\b.*\b(?:top|bottom) row\b")),
    ("commutative-square", re.compile(r"\bcommutative\b.*\bsquare\b"
                                      r"|\bunitary equivalence\b"
                                      r"|\bsquare with (?:top|bottom) arrows?\b")),
    ("measurement-schematic", re.compile(
        r"\bmeasurement\b|\bquantum circuit\b|\bquantikz\b"
        r"|\bdetector\b|\bmeter\b|\binput state\b.*\bbox\b")),
    ("commutative-triangle", re.compile(r"\bcommutative\b.*\btriangle\b")),
    ("linear-map-schema", re.compile(r"\blinear map\b|\brank[- ]nullity\b"
                                     r"|\bkernel\b.*\bimage\b")),
    ("stern-gerlach", re.compile(r"\bstern[- ]gerlach\b|\bspin measurement\b")),
    ("precession-cone", re.compile(r"\bprecess")),
    ("orbit-field", re.compile(r"\borbits?\b|\bcentral (?:force|potential)\b"
                               r"|\bvector field\b|\bfield lines?\b"
                               r"|\bflow lines?\b")),
    ("interface-fields", re.compile(r"\binterface\b.*\bfield\b"
                                    r"|\bnormal (?:and|/) tangential\b"
                                    r"|\bboundary conditions?\b.*\bfield\b")),
    ("interface-boundary", re.compile(r"\breflect|\brefract"
                                      r"|\bincident ray\b|\btransmitted ray\b")),
    ("control-volume", re.compile(r"\bcontrol volume\b|\bflux\b"
                                  r"|\benergy balance\b|\bflow balance\b"
                                  r"|\bmass balance\b|\bL-shaped\b")),
    ("plane-decomposition", re.compile(r"\bdecompos(?:e|ition)\b.*\bplane\b"
                                       r"|\bcomponent(?:s)? (?:in|along) (?:the )?plane\b")),
    ("degenerate-subspace", re.compile(r"\bdegenerate\b|\beigenspace\b"
                                       r"|\bmultiplicity\b")),
    ("composition-row", re.compile(r"\bcomposable\b|\bxrightarrow\b"
                                   r"|\bmap(?:s|ping)? [A-Z]\b.*\b[A-Z]\b")),
    ("block-matrix", re.compile(r"\bblock[- ]?diagonal\b|\bblock matrix\b"
                                r"|\bmatrix\b")),
    ("coset-partition", re.compile(r"\bcoset")),
    ("subspace-partition", re.compile(r"\binvariant subspace\b|\bcomplement\b"
                                      r"|\bsubspace\b.*\b(?:rectangle|ellipse)"
                                      r"|\bpartitioned\b")),
    ("periodic-table", re.compile(r"\bperiodic table\b|\bmain[- ]group\b"
                                  r"|\bperiodic trend\b")),
    ("lewis-structure", re.compile(r"\blewis (?:dot |electron[- ]dot )?"
                                   r"structure\b|\belectron[- ]dot\b"
                                   r"|\blone[- ]pairs?\b")),
    ("mo-diagram", re.compile(r"\bmolecular orbital\b|\bmo diagram\b"
                              r"|\borbital (?:energy )?diagram\b"
                              r"|\bbonding\b.*\bantibonding\b")),
    ("energy-ladder", re.compile(r"\benergy ladder\b|\benergy level"
                                 r"|\bladders?\b|\benergy axis\b")),
    ("energy-profile", re.compile(r"\benergy profile\b|\breaction coordinate\b"
                                  r"|\btransition state\b")),
    ("phase-portrait", re.compile(r"\bphase(?:-| )?(?:space|plane|portrait)\b"
                                  r"|\bclosed orbit\b")),
    ("flowchart", re.compile(r"\bflow ?chart\b|\bflow diagram\b"
                             r"|\bboxes? (?:joined|connected|in a row|stacked)")),
    ("gaussian-curve", re.compile(r"\bgaussian\b|\bbell curve\b")),
    ("boundary-region", re.compile(r"\bboundary\b|\bsurface\b.*\bnormal\b"
                                   r"|\boutward normal\b|\bbounded region\b")),
    ("sphere-cylinder", re.compile(r"\bsphere\b|\bcylinder\b|\bsolenoid\b"
                                   r"|\bconduct(?:or|ing)\b|\bdielectric\b"
                                   r"|\bcapacitor\b|\bloop\b")),
    ("reservoir-bath", re.compile(r"\breservoir\b|\bbath\b|\bthermal\b")),
    ("coordinate-axes", re.compile(r"\bcoordinate axes\b|\baxes\b.*\borigin\b"
                                   r"|\bstandard basis\b|\bxy-plane\b"
                                   r"|\btranslated\b|\bshifted point\b")),
    ("cube-grid", re.compile(r"\bgrid of\b|\boctant\b|\bcube\b")),
    ("brillouin-zone", re.compile(r"\bbrillouin\b|\breciprocal\b")),
    ("dispersion-curve", re.compile(r"\bdispersion\b|\bE\(p\)\b")),
    ("function-plot", re.compile(r"\bversus\b|\bagainst\b|\bcurve\b"
                                 r"|\basymptote\b|\bparabola\b")),
    ("potential-curve", re.compile(r"\bpotential\b")),
]


def _is_manifest(path):
    return path.name.endswith(".manifest.json")


def iter_manifests(paths):
    """Yield every manifest file under `paths`, skipping prev/samples/hidden."""
    seen = set()
    for raw in paths:
        base = Path(raw)
        if base.is_file():
            candidates = [base] if _is_manifest(base) else []
        elif base.is_dir():
            candidates = sorted(base.rglob("*.manifest.json"))
        else:
            continue
        for path in candidates:
            if not _is_manifest(path):
                continue
            try:
                rel_parts = path.relative_to(base).parts
            except ValueError:
                rel_parts = path.parts
            if any(part in SKIP_DIR_NAMES or part.startswith(".")
                   for part in rel_parts[:-1]):
                continue
            resolved = path.resolve()
            if resolved in seen:
                continue
            seen.add(resolved)
            yield path


def extract_figures(manifest, stem):
    """Return a flat list of figure records with their owning context."""
    figures = []
    for section in manifest.get("sections", []):
        for item in section.get("items", []):
            for fig in item.get("figures", []):
                figures.append({
                    "chapter": stem,
                    "section": section.get("id", ""),
                    "item": item.get("id", ""),
                    "item_type": item.get("type", ""),
                    "id": fig.get("id", ""),
                    "engine": fig.get("engine", ""),
                    "template": fig.get("template", ""),
                    "description": fig.get("description", ""),
                    "reason": fig.get("reason", ""),
                    "page": fig.get("page"),
                })
    return figures


def reuse_clusters(figures, near_threshold=0.75, min_cluster=2):
    """Group figures by exact signature then merge near-duplicates.

    Returns (clusters, reusable_count) where each cluster is a list of figure
    records and `reusable_count` is the number of figures that a shared library
    could serve from one stored asset (sum of size-1 per cluster).
    """
    by_sig = {}
    for fig in figures:
        by_sig.setdefault(signature(fig["description"]), []).append(fig)

    groups = []
    for sig, members in sorted(by_sig.items(), key=lambda kv: (-len(kv[1]), kv[0])):
        toks = _tokens(sig)
        placed = False
        for group in groups:
            if _jaccard(toks, group["tokens"]) >= near_threshold:
                group["members"].extend(members)
                group["tokens"] |= toks
                placed = True
                break
        if not placed:
            groups.append({"tokens": set(toks), "members": list(members)})

    clusters = [g["members"] for g in groups if len(g["members"]) >= min_cluster]
    clusters.sort(key=lambda members: (-len(members),
                                       members[0]["description"]))
    reusable = sum(len(c) - 1 for c in clusters)
    return clusters, reusable


def classify(description, template=""):
    """Named archetype for a description, or 'unclassified'.

    An explicit manifest template wins. Keyword matches are only accepted when
    the named archetype is actually registered, so the audit cannot claim
    coverage from a shopping-list name that has no renderer.
    """
    if template in _TEMPLATES:
        return template
    text = description.lower()
    for name, pattern in _ARCHETYPES:
        if name in _TEMPLATES and pattern.search(text):
            return name
    return "unclassified"


def estimate_calls(figures):
    """Baseline note-figure calls: unique pages + one page-less group."""
    pages = set()
    page_less = False
    for fig in figures:
        page = fig.get("page")
        if page is None or page == "":
            page_less = True
        else:
            pages.add(page)
    return len(pages) + (1 if page_less else 0)


def audit(paths, near_threshold=0.75, min_cluster=2, top=15):
    """Build the full audit report as a JSON-friendly dict."""
    manifests = 0
    parse_errors = []
    figures = []
    chapters = {}

    for path in iter_manifests(paths):
        try:
            manifest = json.loads(path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            parse_errors.append({"path": str(path), "error": str(exc)})
            continue
        if not isinstance(manifest, dict):
            parse_errors.append({"path": str(path), "error": "not a JSON object"})
            continue
        manifests += 1
        stem = path.name[: -len(".manifest.json")]
        chapter_figs = extract_figures(manifest, stem)
        figures.extend(chapter_figs)
        if chapter_figs:
            chapters[stem] = {
                "figures": len(chapter_figs),
                "calls": estimate_calls(chapter_figs),
            }

    engines = {}
    for fig in figures:
        engines[fig["engine"]] = engines.get(fig["engine"], 0) + 1

    archetypes = {}
    unclassified_examples = []
    for fig in figures:
        name = classify(fig["description"], fig.get("template", ""))
        archetypes[name] = archetypes.get(name, 0) + 1
        if name == "unclassified" and len(unclassified_examples) < top:
            unclassified_examples.append({
                "chapter": fig["chapter"], "id": fig["id"],
                "description": fig["description"],
            })

    clusters, reusable = reuse_clusters(figures, near_threshold, min_cluster)
    classified = sum(n for name, n in archetypes.items() if name != "unclassified")

    sig_counts = {}
    for fig in figures:
        sig = signature(fig["description"])
        sig_counts[sig] = sig_counts.get(sig, 0) + 1
    exact_dupes = sum(count - 1 for count in sig_counts.values() if count > 1)

    # Sum per-manifest call estimates, so repeated page numbers across chapters
    # are not collapsed into one (they are independent run groups).
    baseline_calls = sum(info["calls"] for info in chapters.values())

    leaderboard = sorted(
        chapters.items(),
        key=lambda kv: (kv[1]["figures"], kv[1]["calls"], kv[0]),
        reverse=True,
    )

    return {
        "manifests": manifests,
        "parse_errors": parse_errors,
        "figures": len(figures),
        "engines": engines,
        "baseline_calls": baseline_calls,
        "vision_round_budget": len(figures) * 3,
        "archetypes": dict(sorted(archetypes.items(),
                                  key=lambda kv: (-kv[1], kv[0]))),
        "template_classified": classified,
        "template_coverage": (classified / len(figures)) if figures else 0.0,
        "unclassified_examples": unclassified_examples,
        "exact_duplicate_figures": exact_dupes,
        "reuse_clusters": [
            {
                "size": len(members),
                "sample": members[0]["description"],
                "chapters": sorted({m["chapter"] for m in members}),
            }
            for members in clusters
        ],
        "reusable_figures": reusable,
        "reuse_fraction": (reusable / len(figures)) if figures else 0.0,
        "leaderboard": [
            {"chapter": stem, **info} for stem, info in leaderboard[:top]
        ],
    }


def format_report(report):
    lines = []
    add = lines.append
    add(f"Manifests scanned:      {report['manifests']}")
    add(f"Figures planned:        {report['figures']}")
    add(f"Baseline note-figure calls: {report['baseline_calls']}")
    add(f"Vision round budget:    {report['vision_round_budget']} "
        f"(= 3 x figures, prompts/figure.txt)")
    if report["engines"]:
        engine_str = ", ".join(f"{k}={v}" for k, v in
                               sorted(report["engines"].items(),
                                      key=lambda kv: -kv[1]))
        add(f"Engines:                {engine_str}")

    add("")
    add("Archetype coverage (template candidates):")
    for name, count in report["archetypes"].items():
        add(f"  {count:4d}  {name}")
    add(f"  template-classified: {report['template_classified']}/{report['figures']} "
        f"({report['template_coverage']:.0%})")

    add("")
    add("Reuse potential:")
    add(f"  exact-duplicate specs:  {report['exact_duplicate_figures']} "
        f"(Tier-0 library could serve these verbatim)")
    add(f"  near-duplicate cluster reusable: {report['reusable_figures']}/"
        f"{report['figures']} ({report['reuse_fraction']:.0%}) in "
        f"{len(report['reuse_clusters'])} clusters")
    for cluster in report["reuse_clusters"][:10]:
        add(f"  x{cluster['size']}  [{', '.join(cluster['chapters'][:4])}] "
            f"{cluster['sample'][:90]}")

    if report["unclassified_examples"]:
        add("")
        add("Largest unclassified specs (need new templates or free-form):")
        for ex in report["unclassified_examples"][:10]:
            add(f"  [{ex['chapter']}/{ex['id']}] {ex['description'][:100]}")

    if report["leaderboard"]:
        add("")
        add("Heaviest chapters:")
        for row in report["leaderboard"]:
            add(f"  {row['figures']:3d} figs / {row['calls']:3d} calls  "
                f"{row['chapter']}")

    if report["parse_errors"]:
        add("")
        add(f"Skipped {len(report['parse_errors'])} unreadable manifest(s):")
        for err in report["parse_errors"][:5]:
            add(f"  {err['path']}: {err['error']}")
    return "\n".join(lines)


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("paths", nargs="*",
                        help="manifest files or directories to scan "
                             "(default: <root>/Output)")
    parser.add_argument("--json", action="store_true",
                        help="emit the report as one JSON object")
    parser.add_argument("--top", type=int, default=15,
                        help="rows/examples shown (default 15)")
    parser.add_argument("--near-threshold", type=float, default=0.75,
                        help="token Jaccard at/above which specs cluster "
                             "(default 0.75)")
    parser.add_argument("--min-cluster", type=int, default=2,
                        help="smallest reported reuse cluster (default 2)")
    args = parser.parse_args(argv)

    if not 0.0 <= args.near_threshold <= 1.0:
        print("ERROR: --near-threshold must be in [0, 1]", file=sys.stderr)
        return 2
    if args.min_cluster < 2:
        print("ERROR: --min-cluster must be >= 2", file=sys.stderr)
        return 2

    paths = args.paths or [str(REPO_ROOT / "Output")]
    report = audit(paths, args.near_threshold, args.min_cluster, args.top)
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        print(format_report(report))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
