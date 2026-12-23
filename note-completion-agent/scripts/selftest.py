#!/usr/bin/env python3
"""Deterministic, no-LLM self-test for the note-completion pipeline.

Usage:
    python3 scripts/selftest.py [--with-compile]

Runs the golden fixtures through every checker (they must pass) and a set of
injected defects (they must fail). `--with-compile` additionally compiles the
golden chapter inside a temp dir; it is skipped automatically when `latexmk`
is not installed. Exits 0 only if every expectation holds.
"""

import argparse
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
PY = sys.executable
sys.path.insert(0, str(Path(__file__).resolve().parent))
import _nc_text  # noqa: E402

# One minimal, valid parameter set per registered figure archetype. The keys
# must match the live template catalog exactly (the drift guard below enforces
# this), so adding a template without a sample fails the self-test.
TEMPLATE_SAMPLES = {
    "basis-images": {"images": [{"label": "$Mv_1$", "to": [1, 0.5]}],
                     "basis": [{"label": "$v_1$", "to": [1, 0]}]},
    "block-matrix": {"rows": ["A", "B"], "cols": ["x", "y"]},
    "boundary-region": {"shape": "ellipse", "normals": 8,
                        "boundary_label": "$\\partial S$"},
    "brillouin-zone": {"vertices": [[-1, -1], [1, -1], [1, 1], [-1, 1]],
                       "points": [{"label": "$\\Gamma$", "at": [0, 0]}]},
    "commutative-grid": {"nodes": [["A", "B"], ["C", "D"]],
                         "h_labels": [["$f$"], ["$g$"]],
                         "v_labels": [["$h$", "$k$"]]},
    "commutative-square": {"tl": "A", "tr": "B", "bl": "C", "br": "D"},
    "commutative-triangle": {"top": "A", "bl": "B", "br": "C"},
    "complex-phase": {"angle": 45},
    "composition-row": {"objects": ["A", "B", "C"],
                        "maps": ["f", "g"], "composite": "g\\circ f"},
    "control-volume": {"inflows": ["$q_{in}$"],
                       "outflows": [{"label": "$q_{out}$", "side": "right"}]},
    "coordinate-axes": {"dim": 3,
                        "vectors": [{"label": "$\\vec v$", "to": [1, 1, 0]}]},
    "coset-partition": {"cells": ["$H$", "$g_1H$"], "highlight": 1},
    "cube-grid": {"nx": 2, "ny": 2, "nz": 2, "highlight": [1, 1, 1]},
    "degenerate-subspace": {},
    "dispersion-curve": {"curves": [{"expr": "cos(deg(x))",
                                     "domain": [-3.14, 3.14]}]},
    "energy-ladder": {"levels": ["$E_0$", "$E_1$"]},
    "energy-profile": {"points": [{"label": "$R$", "x": 0, "energy": 0},
                                  {"label": "$\\mathrm{TS}$", "x": 1,
                                   "energy": 1.5},
                                  {"label": "$P$", "x": 2, "energy": 0.3}]},
    "fischer-projection": {"top": "$\\mathrm{CHO}$",
                           "bottom": "$\\mathrm{CH_2OH}$",
                           "left": "$\\mathrm{H}$", "right": "$\\mathrm{OH}$"},
    "flowchart": {"steps": ["one", "two"]},
    "function-plot": {"curves": [{"expr": "x", "domain": [0, 1]}]},
    "functional-group": {"fragment": "$\\mathrm{R{-}CH_2{-}OH}$",
                         "site": "$\\mathrm{OH}$", "reagent": "$\\mathrm{Na}$"},
    "gaussian-curve": {"mu": 0, "sigma": 1, "shade": [-1, 1]},
    "interface-boundary": {"angle": 30, "show_transmitted": True},
    "interface-fields": {"upper_fields": [{"from": [0, 0.5],
                                           "to": [0.8, 0],
                                           "label": "$E_1$"}],
                         "lower_fields": [{"from": [0, -0.5],
                                           "to": [0.8, 0],
                                           "label": "$E_2$"}]},
    "lewis-structure": {"central": "B",
                        "substituents": [
                            {"symbol": "F", "lone_pairs": 3},
                            {"symbol": "F", "lone_pairs": 3},
                            {"symbol": "F", "lone_pairs": 3}],
                        "geometry": "trigonal-planar"},
    "linear-map-schema": {"kernel_label": "$\\ker T$"},
    "measurement-schematic": {},
    "mechanism-steps": {"steps": [{"label": "$\\mathrm{R{-}Br}$",
                                   "note": "$\\mathrm{Br^-}$"}],
                        "step_label": "step"},
    "mixing-chambers": {},
    "mo-diagram": {"left": [{"label": "$1s$", "y": 0, "electrons": 2}],
                   "middle": [{"label": "$\\sigma$", "y": -0.6,
                               "electrons": 2},
                              {"label": "$\\sigma^*$", "y": 1.0}],
                   "right": [{"label": "$1s$", "y": 0, "electrons": 2}],
                   "links": [
                       {"from": "$1s$", "from_side": "left",
                        "to": "$\\sigma$", "to_side": "middle"},
                       {"from": "$1s$", "from_side": "right",
                        "to": "$\\sigma$", "to_side": "middle"}]},
    "newman-projection": {"front": ["$\\mathrm{H}$", "$\\mathrm{H}$",
                                    "$\\mathrm{H}$"],
                          "back": ["$\\mathrm{H}$", "$\\mathrm{H}$",
                                   "$\\mathrm{H}$"]},
    "orbit-field": {"orbits": [[1.2, 0.8, "$r_1$"],
                               [1.8, 1.2, "$r_2$"]]},
    "particle-exchange": {},
    "periodic-table": {"highlight_groups": [13],
                       "cells": [{"group": 13, "period": 3,
                                  "label": "Al"}]},
    "phase-portrait": {"curves": [{"expr": "x", "domain": [-2, 2],
                                   "arrow": True}]},
    "plane-arrangement": {"intersection_label": "$P_1\\cap P_2$"},
    "plane-decomposition": {"vector": [2.2, 1.4],
                            "components": [[1.9, 0.2], [0.3, 1.2]]},
    "polygon-symmetry": {"n": 6, "axes": 3},
    "potential-curve": {"expr": "0.5*x^2", "energy": [1, 2]},
    "precession-cone": {},
    "reaction-scheme": {"reactants": ["$\\mathrm{CH_3Br}$"],
                        "products": ["$\\mathrm{CH_3OH}$"],
                        "conditions": "$\\mathrm{OH^-}$"},
    "reservoir-bath": {"system_label": "$S$", "coupling": "$\\kappa$"},
    "resonance-structures": {"structures": ["$\\mathrm{O{=}C{-}O^-}$",
                                            "$\\mathrm{^-O{-}C{=}O}$"]},
    "rotation-frames": {"angle": 30},
    "spacetime-lightcone": {"event": "$E$"},
    "sphere-cylinder": {"shape": "sphere", "field": True},
    "stern-gerlach": {},
    "subspace-partition": {"parts": ["$W$", "$W^\\perp$"], "highlight": 0},
    "subspace-venn": {"overlap_label": "$U\\cap W$"},
    "time-evolution": {"states": ["$|0\\rangle$", "$|1\\rangle$"],
                       "operators": ["$U$"]},
    "wavefronts": {"count": 3, "rays": 4},
}


def run(args):
    proc = subprocess.run(
        args, cwd=str(ROOT),
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    return proc.returncode, proc.stdout


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-compile", action="store_true",
                        help="also compile the golden chapter in a temp dir")
    args = parser.parse_args(argv)

    golden_manifest = ROOT / "samples/example_raw_notes.manifest.golden.json"
    golden_chapter = ROOT / "samples/example_raw_notes.golden.md"
    design_smoke = ROOT / "samples/design_smoke.md"
    neg = ROOT / "samples/negative"
    bundled_manifest = neg / "bundled.manifest.json"
    statement_manifest = neg / "statement.manifest.json"
    proof_in_theorem = neg / "proof-in-theorem.md"

    passed = 0
    failed = 0

    def expect_ok(label, cmd):
        nonlocal passed, failed
        code, out = run(cmd)
        if code == 0:
            print(f"ok   - {label}")
            passed += 1
        else:
            print(f"FAIL - {label} (expected success)\n{out}")
            failed += 1

    def expect_fail(label, cmd):
        nonlocal passed, failed
        code, out = run(cmd)
        if code != 0:
            print(f"ok   - {label}")
            passed += 1
        else:
            print(f"FAIL - {label} (expected failure)\n{out}")
            failed += 1

    def expect_warn(label, cmd, needle="WARNING:"):
        nonlocal passed, failed
        code, out = run(cmd)
        if code == 0 and needle in out:
            print(f"ok   - {label}")
            passed += 1
        else:
            print(f"FAIL - {label} (expected exit 0 with {needle!r})\n{out}")
            failed += 1

    expect_ok("validate golden manifest",
              [PY, "scripts/validate_manifest.py", str(golden_manifest)])
    expect_ok("validate --strict accepts the clean golden manifest",
              [PY, "scripts/validate_manifest.py", "--strict", str(golden_manifest)])

    # Enum enforcement regression: a typed string enum (figure engine) must be
    # checked directly, not skipped by the early string-type return.
    with tempfile.TemporaryDirectory() as td:
        bad_enum = Path(td) / "bad-enum.manifest.json"
        data = json.loads((neg / "figure.manifest.json").read_text())
        data["sections"][0]["items"][0]["figures"][0]["engine"] = "bogus-engine"
        bad_enum.write_text(json.dumps(data))
        expect_fail("validate rejects an unknown figure engine",
                    [PY, "scripts/validate_manifest.py", str(bad_enum)])
    expect_ok("verify golden chapter",
              [PY, "scripts/verify_output.py", str(golden_manifest), str(golden_chapter)])
    expect_ok("verify --strict accepts the clean golden chapter",
              [PY, "scripts/verify_output.py", "--strict", str(golden_manifest),
               str(golden_chapter)])
    expect_ok("check_section accepts a well-formed section",
              [PY, "scripts/check_section.py", str(neg / "gap.manifest.json"),
               "section-one", str(neg / "section-ok.md")])
    expect_ok("check_section accepts a marked figure block",
              [PY, "scripts/check_section.py", str(neg / "figure.manifest.json"),
               "section-one", str(neg / "figure-ok.md")])
    code, out = run([PY, "scripts/check_section.py",
                     str(neg / "gap.manifest.json"), "section-one",
                     str(neg / "section-ok.md"), "--json"])
    try:
        payload = json.loads(out)
    except json.JSONDecodeError:
        payload = {}
    if (code == 0 and payload.get("ok") is True
            and payload.get("errors") == []
            and payload.get("warnings")):
        print("ok   - check_section --json keeps warnings non-fatal")
        passed += 1
    else:
        print(f"FAIL - check_section --json\n{out}")
        failed += 1

    expect_fail("validate rejects a dangling internal link",
                [PY, "scripts/validate_manifest.py", str(neg / "bad-link.manifest.json")])
    expect_fail("validate rejects a proof with a dangling proves target",
                [PY, "scripts/validate_manifest.py", str(neg / "proof.manifest.json")])
    expect_fail("verify rejects a missing gap anchor",
                [PY, "scripts/verify_output.py", str(neg / "gap.manifest.json"),
                 str(neg / "missing-gap.md")])
    expect_fail("verify rejects meta-commentary",
                [PY, "scripts/verify_output.py", str(neg / "gap.manifest.json"),
                 str(neg / "meta.md")])
    expect_fail("check_section rejects a missing gap anchor",
                [PY, "scripts/check_section.py", str(neg / "gap.manifest.json"),
                 "section-one", str(neg / "missing-gap.md")])
    expect_fail("check_section rejects a missing figure block",
                [PY, "scripts/check_section.py", str(neg / "figure.manifest.json"),
                 "section-one", str(neg / "missing-figure.md")])
    expect_fail("validate rejects a gap id colliding with an item id",
                [PY, "scripts/validate_manifest.py", str(neg / "collide.manifest.json")])
    expect_fail("validate rejects a gap id colliding with a figure id",
                [PY, "scripts/validate_manifest.py",
                 str(neg / "gap-figure-collide.manifest.json")])
    expect_fail("check_section rejects a gap anchor outside its callout",
                [PY, "scripts/check_section.py", str(neg / "gap.manifest.json"),
                 "section-one", str(neg / "wrong-gap-anchor.md")])

    # normalize_manifest.py repairs colliding/duplicate gap and figure ids in
    # place; the repaired manifest must then validate, and a second run must
    # find nothing left to fix (idempotent).
    norm_fixture = ROOT / "samples/normalize/collide.manifest.json"
    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / "collide.manifest.json"
        shutil.copyfile(norm_fixture, work)
        code, out = run([PY, "scripts/normalize_manifest.py", str(work)])
        code2, out2 = run([PY, "scripts/validate_manifest.py", str(work)])
        code3, out3 = run([PY, "scripts/normalize_manifest.py", str(work)])
        if (code == 0 and "NORMALIZED: renamed" in out
                and code2 == 0 and "no colliding" in out3):
            print("ok   - normalize_manifest repairs colliding ids; validate "
                  "then passes; second run is a no-op")
            passed += 1
        else:
            print("FAIL - normalize_manifest repair/idempotence\n"
                  f"run1: rc={code} {out}\nrun2: rc={code2} {out2}\n"
                  f"run3: rc={code3} {out3}")
            failed += 1

    # Empty legacy `diagrams` arrays are dropped, not materialized as empty
    # `figures` arrays; non-empty legacy diagrams still migrate to figures.
    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / "empty-diagrams.manifest.json"
        work.write_text(json.dumps({
            "chapter_title": "Empty legacy diagrams",
            "sections": [{"id": "s", "title": "S", "items": [
                {"id": "i", "type": "remark", "diagrams": []},
                {"id": "j", "type": "remark",
                 "diagrams": [{"id": "fig-j", "kind": "tikz",
                               "description": "A marker."}]},
            ]}],
        }))
        code, out = run([PY, "scripts/normalize_manifest.py", str(work)])
        data = json.loads(work.read_text())
        items = data["sections"][0]["items"]
        if (code == 0 and "diagrams" not in items[0]
                and "figures" not in items[0]
                and items[1]["figures"][0]["engine"] == "tikz"):
            print("ok   - normalize_manifest drops empty legacy diagrams")
            passed += 1
        else:
            print(f"FAIL - normalize empty diagrams\n{out}\n{data}")
            failed += 1

    # repair_manifest.py deterministically fixes the mechanical failures the
    # validator rejects (here: a forward `requires` edge), after which the
    # manifest must validate and a second repair must be a no-op.
    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / "forward.manifest.json"
        shutil.copyfile(neg / "forward-requires.manifest.json", work)
        code, out = run([PY, "scripts/normalize_manifest.py", str(work)])
        code_r, out_r = run([PY, "scripts/repair_manifest.py", str(work)])
        code_v, out_v = run([PY, "scripts/validate_manifest.py", str(work)])
        code_2, out_2 = run([PY, "scripts/repair_manifest.py", str(work)])
        if (code == 0 and code_r == 0 and "REPAIRED: 1 change" in out_r
                and code_v == 0 and "nothing to repair" in out_2):
            print("ok   - repair_manifest drops the forward requires edge; "
                  "validate then passes; second run is a no-op")
            passed += 1
        else:
            print("FAIL - repair_manifest repair/idempotence\n"
                  f"norm: rc={code} {out}\nrepair: rc={code_r} {out_r}\n"
                  f"validate: rc={code_v} {out_v}\nrepair2: rc={code_2} {out_2}")
            failed += 1

    # A repair must not materialize empty `requires`/`resolved_links` arrays on
    # untouched items: absence is a grounding warning the validator uses.
    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / "no-edges.manifest.json"
        work.write_text(json.dumps({
            "chapter_title": "No edges",
            "sections": [{"id": "s", "title": "S", "items": [
                {"id": "i", "type": "remark", "statement": "A remark."},
            ]}],
        }))
        code, out = run([PY, "scripts/repair_manifest.py", str(work)])
        item = json.loads(work.read_text())["sections"][0]["items"][0]
        if (code == 0 and "nothing to repair" in out
                and "requires" not in item and "resolved_links" not in item):
            print("ok   - repair_manifest preserves absent edge fields")
            passed += 1
        else:
            print(f"FAIL - repair_manifest added empty edges\n{out}\n{item}")
            failed += 1

    # normalize_manifest.py also rescues a manifest wrapped in prose / a code
    # fence / a leaked <think> block before parsing it.
    wrapped = (
        "Sure, here it is:\n<think>let me plan</think>\n```json\n"
        '{"chapter_title":"Wrapped","sections":[]}\n```\nDone.'
    )
    with tempfile.TemporaryDirectory() as td:
        work = Path(td) / "wrapped.manifest.json"
        work.write_text(wrapped, encoding="utf-8")
        code, out = run([PY, "scripts/normalize_manifest.py", str(work)])
        if code == 0 and "SANITIZED:" in out:
            print("ok   - normalize_manifest rescues a fenced/prose-wrapped "
                  "manifest")
            passed += 1
        else:
            print(f"FAIL - normalize_manifest sanitize\nrc={code} {out}")
            failed += 1

    # Dependency grounding: a `requires` edge may not point forward, and every
    # edge must be cited by a wikilink at the point of use.
    expect_fail("validate rejects a forward requires reference",
                [PY, "scripts/validate_manifest.py",
                 str(neg / "forward-requires.manifest.json")])
    expect_fail("check_section rejects an uncited requires target",
                [PY, "scripts/check_section.py",
                 str(neg / "requires-uncited.manifest.json"),
                 "section-one", str(neg / "requires-uncited.md")])
    expect_fail("verify rejects an uncited requires target",
                [PY, "scripts/verify_output.py",
                 str(neg / "requires-uncited.manifest.json"),
                 str(neg / "requires-uncited.md")])
    expect_ok("check_section accepts a cited requires target",
              [PY, "scripts/check_section.py",
               str(neg / "requires-uncited.manifest.json"),
               "section-one", str(neg / "requires-cited.md")])

    # _nc_text: escaped delimiters survive; bare ones are still rewritten.
    norm = _nc_text.normalize_latex_text
    delim_cases = [
        (r"\\[2mm]", r"\\[2mm]"),
        (r"Line one\\[2mm]", r"Line one\\[2mm]"),
        (r"\[x\]", "$$x$$"),
        (r"\(x\)", "$x$"),
    ]
    delims_bad = [
        (src, want, norm(src)) for src, want in delim_cases if norm(src) != want
    ]
    if not delims_bad:
        print("ok   - _nc_text preserves escaped delimiters and rewrites bare ones")
        passed += 1
    else:
        print(f"FAIL - _nc_text delimiters: {delims_bad}")
        failed += 1

    # New non-fatal atomicity / proof-separation warnings.
    expect_warn("validate warns on bundled/atomicity smells",
                [PY, "scripts/validate_manifest.py", str(bundled_manifest)])
    expect_fail("validate --strict rejects the bundled manifest",
                [PY, "scripts/validate_manifest.py", "--strict", str(bundled_manifest)])
    expect_warn("verify warns on a proof inside a statement callout",
                [PY, "scripts/verify_output.py", str(statement_manifest),
                 str(proof_in_theorem)])
    expect_fail("verify --strict rejects a proof inside a statement callout",
                [PY, "scripts/verify_output.py", "--strict", str(statement_manifest),
                 str(proof_in_theorem)])

    # Rigor / illustration warnings: a definition must not assert provable
    # consequences, a theorem must state its hypotheses, an exercise must be
    # followed by a solution, and a section of definitions/results must
    # illustrate them with at least one example or counterexample.
    def_cons_manifest = neg / "definition-consequence.manifest.json"
    def_cons_chapter = neg / "definition-consequence.md"
    expect_warn("verify warns on a definition asserting a consequence",
                [PY, "scripts/verify_output.py", str(def_cons_manifest),
                 str(def_cons_chapter)])
    expect_fail("verify --strict rejects a definition asserting a consequence",
                [PY, "scripts/verify_output.py", "--strict", str(def_cons_manifest),
                 str(def_cons_chapter)])
    thm_hyp_manifest = neg / "theorem-hypothesis.manifest.json"
    thm_hyp_chapter = neg / "theorem-hypothesis.md"
    expect_warn("verify warns on a theorem without explicit hypotheses",
                [PY, "scripts/verify_output.py", str(thm_hyp_manifest),
                 str(thm_hyp_chapter)])
    expect_fail("verify --strict rejects a theorem without explicit hypotheses",
                [PY, "scripts/verify_output.py", "--strict", str(thm_hyp_manifest),
                 str(thm_hyp_chapter)])
    exercise_manifest = neg / "exercise.manifest.json"
    expect_warn("validate warns on an exercise without a solution",
                [PY, "scripts/validate_manifest.py", str(exercise_manifest)])
    expect_fail("validate --strict rejects the solutionless exercise",
                [PY, "scripts/validate_manifest.py", "--strict", str(exercise_manifest)])
    no_example_manifest = neg / "no-example.manifest.json"
    expect_warn("validate warns on a section with no example",
                [PY, "scripts/validate_manifest.py", str(no_example_manifest)])
    expect_fail("validate --strict rejects the example-free section",
                [PY, "scripts/validate_manifest.py", "--strict", str(no_example_manifest)])

    # assemble_chapter positive round-trip in a temp dir.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        secdir = tmp / "sections"
        secdir.mkdir()
        shutil.copy(neg / "section-ok.md", secdir / "01-section-one.md")
        chapter = tmp / "out.md"
        expect_ok("assemble_chapter builds the chapter",
                  [PY, "scripts/assemble_chapter.py", str(neg / "gap.manifest.json"),
                   str(secdir), str(chapter)])
        expect_ok("assembled chapter verifies",
                  [PY, "scripts/verify_output.py", str(neg / "gap.manifest.json"),
                   str(chapter)])

    # note_paths: deterministic Output/ + Exposition/ layout derivation.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        inp = tmp / "Notes" / "LA" / "LA02.pdf"
        inp.parent.mkdir(parents=True)
        inp.write_bytes(b"%PDF-1.4\n")
        code, out = run([PY, "scripts/note_paths.py", str(inp), "--json"])
        try:
            paths = json.loads(out)
        except json.JSONDecodeError:
            paths = {}
        want_build = tmp / "Output" / "LA" / "LA02"
        want_expo = tmp / "Exposition" / "LA" / "LA02.pdf"
        if (code == 0
                and Path(paths.get("BUILD_DIR", "")) == want_build
                and Path(paths.get("EXPO_PDF", "")) == want_expo
                and paths.get("TEX") == str(want_build / "LA02.tex")
                and paths.get("LOG") == str(want_build / "LA02.log")
                and paths.get("FIG_LIBRARY")
                == str(tmp / "Output" / ".figure-library")):
            print("ok   - note_paths derives Output/ and Exposition/")
            passed += 1
        else:
            print(f"FAIL - note_paths derivation\n{out}")
            failed += 1

        code, out = run([PY, "scripts/note_paths.py", str(inp), "--root",
                         str(tmp / "custom"), "--mkdir"])
        if (code == 0
                and (tmp / "custom" / "Output" / "LA" / "LA02").is_dir()
                and (tmp / "custom" / "Exposition" / "LA").is_dir()):
            print("ok   - note_paths --root --mkdir creates both trees")
            passed += 1
        else:
            print(f"FAIL - note_paths --root/--mkdir\n{out}")
            failed += 1

    # note_paths: continuity -- auto-detect the preceding chapter of the same
    # subject from sibling inputs plus completed chapters under Output/.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        subject = tmp / "Notes" / "CM"
        subject.mkdir(parents=True)
        (subject / "CM02.pdf").write_bytes(b"%PDF-1.4\n")
        (subject / "CM03.pdf").write_bytes(b"%PDF-1.4\n")
        (subject / "CM04.pdf").write_bytes(b"%PDF-1.4\n")
        (subject / "CM04.ingested.md").write_text("artifact, not an input\n")
        completed = tmp / "Output" / "CM" / "CM03" / "CM03.completed.md"
        completed.parent.mkdir(parents=True)
        completed.write_text("# CM03\n")

        def prior_for(stem):
            code, out = run([PY, "scripts/note_paths.py",
                             str(subject / f"{stem}.pdf"), "--json"])
            try:
                return code, json.loads(out), out
            except json.JSONDecodeError:
                return code, {}, out

        code, paths, out = prior_for("CM04")
        if (code == 0 and paths.get("PRIOR_STEM") == "CM03"
                and paths.get("PRIOR_CHAPTER") == str(completed)):
            print("ok   - note_paths finds the preceding completed chapter")
            passed += 1
        else:
            print(f"FAIL - note_paths prior discovery\n{out}")
            failed += 1

        code, paths, out = prior_for("CM03")
        if (code == 0 and paths.get("PRIOR_STEM") == "CM02"
                and paths.get("PRIOR_CHAPTER") == ""):
            print("ok   - note_paths flags an incomplete predecessor (empty path)")
            passed += 1
        else:
            print(f"FAIL - note_paths incomplete predecessor\n{out}")
            failed += 1

        legacy = subject.parent / "output"
        legacy.mkdir(parents=True)
        legacy_completed = legacy / "CM02.completed.md"
        legacy_completed.write_text("# CM02\n")
        code, paths, out = prior_for("CM03")
        if (code == 0 and paths.get("PRIOR_STEM") == "CM02"
                and paths.get("PRIOR_CHAPTER") == str(legacy_completed)):
            print("ok   - note_paths finds a legacy Notes/output/ chapter")
            passed += 1
        else:
            print(f"FAIL - note_paths legacy prior discovery\n{out}")
            failed += 1

    # section_prompt: deterministic writing brief for one section, with any
    # pre-generated figure LaTeX inlined under its id.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        figdir = tmp / "figures"
        figdir.mkdir()
        (figdir / "completion-unique-iso.tex").write_text(
            "\\begin{tikzcd}\nX \\arrow[r] & Y\n\\end{tikzcd}\n")
        code, out = run([PY, "scripts/section_prompt.py", str(golden_manifest),
                         "completeness-classical-examples", str(tmp), str(figdir)])
        if code == 0 and "completion-unique-iso" in out and "\\begin{tikzcd}" in out:
            print("ok   - section_prompt inlines the pre-generated figure LaTeX")
            passed += 1
        else:
            print(f"FAIL - section_prompt brief\n{out}")
            failed += 1

        code, out = run([PY, "scripts/section_prompt.py", str(golden_manifest),
                         "normed-spaces-basics", str(tmp), str(figdir)])
        if (code == 0 and "Dependency index" in out
                and "norm-is-lipschitz requires ^reverse-triangle-inequality" in out):
            print("ok   - section_prompt emits the dependency index")
            passed += 1
        else:
            print(f"FAIL - section_prompt dependency index\n{out}")
            failed += 1

    # parse_planner_output: strips reasoning/fences; rejects truncation.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        clean = tmp / "clean.txt"
        clean.write_text(
            "```json\n<think>planning...</think>\n"
            '{"chapter_title":"T","sections":[]}\n```\n'
        )
        parsed = tmp / "m.json"
        expect_ok("parse_planner_output strips think blocks and fences",
                  [PY, "scripts/parse_planner_output.py", str(clean), str(parsed)])
        trunc = tmp / "trunc.txt"
        trunc.write_text('{"chapter_title":"T","sections":[{"id":"a"')
        expect_fail("parse_planner_output rejects a truncated reply",
                    [PY, "scripts/parse_planner_output.py", str(trunc),
                     str(tmp / "m2.json")])

    # figure_audit: sizes the figure workload without any LLM. It must count
    # figures and the baseline per-manifest note-figure calls, and classify a
    # recognizable archetype.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        build = tmp / "Output" / "XX" / "XX01"
        build.mkdir(parents=True)
        (build / "XX01.manifest.json").write_text(json.dumps({
            "chapter_title": "XX01",
            "sections": [{"id": "s", "title": "S", "items": [
                {"id": "i1", "type": "theorem", "figures": [
                    {"id": "sq", "engine": "tikz-cd", "page": 1,
                     "description": "A commutative square with V and W.",
                     "reason": "reroutes"},
                ]},
                {"id": "i2", "type": "example", "figures": [
                    {"id": "ladder", "engine": "tikz",
                     "description": "An energy ladder with three levels.",
                     "reason": "shows splitting"},
                ]},
            ]}],
        }))
        code, out = run([PY, "scripts/figure_audit.py", str(tmp / "Output"),
                         "--json"])
        try:
            report = json.loads(out)
        except json.JSONDecodeError:
            report = {}
        if (code == 0 and report.get("figures") == 2
                and report.get("baseline_calls") == 2
                and report.get("template_classified") == 2
                and report.get("engines") == {"tikz": 1, "tikz-cd": 1}):
            print("ok   - figure_audit sizes figures and archetype coverage")
            passed += 1
        else:
            print(f"FAIL - figure_audit report\n{out}")
            failed += 1

    # figure_templates: every archetype renders params to a snippet; a catalog
    # lists them; malformed params are rejected without a model call.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        code, out = run([PY, "scripts/render_template.py", "--catalog", "--json"])
        try:
            catalog = {item["name"] for item in json.loads(out)}
        except (json.JSONDecodeError, TypeError):
            catalog = set()
        want_templates = set(TEMPLATE_SAMPLES)
        bad_render = []
        for name, params in TEMPLATE_SAMPLES.items():
            pf = tmp / f"{name}.json"
            pf.write_text(json.dumps(params))
            rcode, rout = run([PY, "scripts/render_template.py", name, str(pf)])
            if rcode != 0 or not rout.strip():
                bad_render.append(name)
        badpf = tmp / "bad.json"
        badpf.write_text(json.dumps({"rows": ["A"]}))
        bad_code, _ = run([PY, "scripts/render_template.py", "block-matrix",
                           str(badpf)])
        bad_params = {
            "basis-images": {"images": [{"to": [1, 0, 0]}]},
            "composition-row": {"objects": ["A", "B", "C"],
                                "maps": ["f", "g"], "bend": True},
            "interface-fields": {"upper_fields": [{"from": [0],
                                                   "to": [1, 0]}]},
            "lewis-structure": {"central": "B",
                                "substituents": ["F"],
                                "geometry": "octahedral"},
            "mo-diagram": {"middle": [{"label": "x", "electrons": 3}]},
            "newman-projection": {"front": ["a", "b", "c"],
                                  "back": ["d", "e", "f"],
                                  "highlight_front": True},
            "periodic-table": {"highlight_groups": [19]},
            "plane-arrangement": {"shade": "yes"},
            "plane-decomposition": {"vector": [1, 1],
                                    "components": [[1, 0], [0, 0]]},
            "reaction-scheme": {"reactants": ["A"], "products": ["B"],
                                "highlight": True},
            "resonance-structures": {"structures": ["A", "B", "C", "D", "E"]},
            "spacetime-lightcone": {"retarded_event": "$R$",
                                    "retarded_at": []},
            "time-evolution": {"states": ["A", "B"], "operators": ["U"],
                               "step": True},
            "wavefronts": {"count": 2.5},
        }
        bad_accept = []
        for name, params in bad_params.items():
            pf = tmp / f"bad-{name}.json"
            pf.write_text(json.dumps(params))
            rcode, _ = run([PY, "scripts/render_template.py", name, str(pf)])
            if rcode == 0:
                bad_accept.append(name)
        if (code == 0 and want_templates == catalog and not bad_render
                and bad_code != 0 and not bad_accept):
            print("ok   - templates render, catalog matches the sample set, "
                  "bad params fail")
            passed += 1
        else:
            print(f"FAIL - templates: catalog={code} "
                  f"missing={want_templates - catalog} "
                  f"extra={catalog - want_templates} bad_render={bad_render} "
                  f"bad_accept={bad_accept} bad_accept_rc={bad_code}")
            failed += 1

        # Drift guard: the planner has no shell, so it cannot discover
        # templates itself. The orchestrator must inject the live catalog via
        # `render_template.py --catalog`, and the planner prompt must tell the
        # model to use that supplied catalog rather than a hard-coded list.
        orch_text = (ROOT / "prompts/orchestrator.txt").read_text(encoding="utf-8")
        planner_text = (ROOT / "prompts/planner.txt").read_text(encoding="utf-8")
        _, ctext = run([PY, "scripts/render_template.py", "--catalog"])
        listed = {name for name in catalog if f"- {name} " in ctext}
        if (catalog and listed == catalog
                and "render_template.py --catalog" in orch_text
                and "catalog" in planner_text):
            print("ok   - orchestrator injects the live catalog; it lists "
                  "every template")
            passed += 1
        else:
            print(f"FAIL - catalog injection: listed_missing="
                  f"{sorted(catalog - listed)} "
                  f"orchestrator={'render_template.py --catalog' in orch_text} "
                  f"planner={'catalog' in planner_text}")
            failed += 1

    # figure_library + figure_resolve: a promoted asset is a library hit, a
    # template figure resolves without a model call, and everything else is
    # left for note-figure. The generated index must satisfy its schema.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        lib = tmp / "lib"
        fig = tmp / "fig"
        pkg = tmp / "out"
        fig.mkdir()
        manifest = {
            "chapter_title": "T",
            "sections": [{"id": "s", "title": "S", "items": [
                {"id": "i", "type": "theorem", "figures": [
                    {"id": "sq", "engine": "tikz-cd", "page": 1,
                     "description": "A commutative square with V and W and "
                                    "arrows f, g, h, k.",
                     "reason": "reroutes", "source": "freeform"},
                    {"id": "fl", "engine": "tikz", "template": "flowchart",
                     "params": {"steps": ["A", "B"]}, "reason": "shows order",
                     "source": "template"},
                    {"id": "we", "engine": "tikz",
                     "description": "A bespoke geometric construction.",
                     "reason": "no archetype", "source": "freeform"},
                ]},
            ]}],
        }
        mp = tmp / "M.json"
        mp.write_text(json.dumps(manifest))
        (fig / "sq.tex").write_text(
            "\\begin{tikzcd}\nA \\arrow[r] & B\n\\end{tikzcd}\n")
        expect_ok("figure_library init",
                  [PY, "scripts/figure_library.py", "init", str(lib)])
        code, out = run([PY, "scripts/figure_library.py", "promote", str(lib),
                         str(fig), str(mp)])
        if (code == 0 and "1 added" in out and "1 not freeform" in out
                and "1 without a snippet" in out):
            print("ok   - figure_library promote caches only freeform art")
            passed += 1
        else:
            print(f"FAIL - figure_library promote --source default\n{out}")
            failed += 1
        expect_ok("figure_library verify",
                  [PY, "scripts/figure_library.py", "verify", str(lib)])
        expect_ok("figure_library index validates against its schema",
                  [PY, "scripts/validate_manifest.py", "--schema",
                   "schemas/figure_library.schema.json", str(lib / "index.json")])
        code, out = run([PY, "scripts/figure_resolve.py", str(mp), str(pkg),
                         "--library", str(lib), "--json"])
        try:
            report = json.loads(out)
        except json.JSONDecodeError:
            report = {}
        tiers = {rec["id"]: rec["tier"] for rec in report.get("records", [])}
        if (code == 0 and tiers.get("sq") == "library"
                and tiers.get("fl") == "template"
                and tiers.get("we") == "freeform"
                and report.get("freeform") == ["we"]
                and (pkg / "sq.tex").is_file() and (pkg / "fl.tex").is_file()
                and not (pkg / "we.tex").exists()):
            print("ok   - figure_resolve routes library/template/freeform")
            passed += 1
        else:
            print(f"FAIL - figure_resolve tiers: {tiers}\n{out}")
            failed += 1

        # The router also handles near-duplicate library prose, a figure whose
        # params already fit a template but whose planner omitted `template`,
        # and the conservative periodic-table auto-route.
        routed_manifest = {
            "chapter_title": "T2",
            "sections": [{"id": "s2", "title": "S2", "items": [
                {"id": "i2", "type": "theorem", "figures": [
                    {"id": "fz", "engine": "tikz-cd",
                     "description": "A commutative square with V and W and "
                                    "arrows maps f, g, h, k.",
                     "reason": "reuse", "source": "freeform"},
                    {"id": "inf", "engine": "pgfplots",
                     "description": "An energy profile along a reaction "
                                    "coordinate.",
                     "params": {"points": [
                         {"label": "R", "x": 0, "energy": 0},
                         {"label": "P", "x": 1, "energy": 0.5}]},
                     "reason": "route by params", "source": "freeform"},
                    {"id": "pt", "engine": "tikz",
                     "description": "Periodic table schematic with groups "
                                    "1-18 and group 13 highlighted.",
                     "reason": "trend", "source": "freeform"},
                    {"id": "ptt", "engine": "tikz",
                     "description": "Periodic table showing the trend in "
                                    "atomic radius down group 1.",
                     "reason": "needs data", "source": "freeform"},
                ]},
            ]}],
        }
        mp2 = tmp / "M2.json"
        mp2.write_text(json.dumps(routed_manifest))
        code, out = run([PY, "scripts/figure_resolve.py", str(mp2), str(pkg),
                         "--library", str(lib), "--json"])
        try:
            report3 = json.loads(out)
        except json.JSONDecodeError:
            report3 = {}
        tiers3 = {rec["id"]: rec["tier"]
                  for rec in report3.get("records", [])}
        routes3 = {rec["id"]: rec.get("route")
                   for rec in report3.get("records", [])}
        if (code == 0 and tiers3.get("fz") == "library"
                and routes3.get("fz") == "library-fuzzy"
                and tiers3.get("inf") == "template"
                and routes3.get("inf") == "inferred"
                and tiers3.get("pt") == "template"
                and routes3.get("pt") == "auto"
                and tiers3.get("ptt") == "freeform"
                and report3.get("freeform") == ["ptt"]
                and (pkg / "inf.tex").is_file()
                and (pkg / "pt.tex").is_file()):
            print("ok   - figure_resolve routes fuzzy/inferred/auto figures")
            passed += 1
        else:
            print(f"FAIL - figure_resolve routing: {tiers3} {routes3}\n{out}")
            failed += 1

        # --skip-existing: a freeform figure whose snippet is already on disk
        # is left untouched and reported as `existing`, so a resumed run does
        # not re-generate (and overwrite) art that is already there.
        (pkg / "we.tex").write_text(
            "\\begin{tikzpicture}\\end{tikzpicture}\n")
        code, out = run([PY, "scripts/figure_resolve.py", str(mp), str(pkg),
                         "--library", str(lib), "--skip-existing", "--json"])
        try:
            report2 = json.loads(out)
        except json.JSONDecodeError:
            report2 = {}
        tiers2 = {rec["id"]: rec["tier"] for rec in report2.get("records", [])}
        if (code == 0 and tiers2.get("we") == "existing"
                and report2.get("freeform") == []):
            print("ok   - figure_resolve --skip-existing keeps an existing "
                  "freeform snippet")
            passed += 1
        else:
            print(f"FAIL - figure_resolve --skip-existing: {tiers2}\n{out}")
            failed += 1

    # verify_output: external continuity links resolve against a sibling chapter.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        out = tmp / "Output" / "T"
        prior = out / "T01" / "T01.completed.md"
        prior.parent.mkdir(parents=True)
        prior.write_text("# T01\n\n> [!definition] Foo\n> Bar.\n> ^foo\n")
        manifest = out / "T02" / "T02.manifest.json"
        manifest.parent.mkdir(parents=True)
        manifest.write_text(json.dumps({
            "chapter_title": "T02",
            "sections": [{"id": "s", "title": "S", "items": [
                {"id": "x", "type": "remark", "source_reference": "n"}]}],
        }))
        good = out / "T02" / "T02.completed.md"
        good.write_text(
            "# T02\n\n## S\n\n> [!remark] R\n"
            "> See [[T01.completed#^foo|the definition]] for the setup.\n> ^x\n"
        )
        expect_ok("verify resolves a good external continuity link",
                  [PY, "scripts/verify_output.py", str(manifest), str(good)])
        bad = out / "T02" / "T02.bad.md"
        bad.write_text(
            "# T02\n\n## S\n\n> [!remark] R\n"
            "> See [[T01.completed#^nope|the definition]] for the setup.\n> ^x\n"
        )
        expect_fail("verify rejects a dangling external continuity link",
                    [PY, "scripts/verify_output.py", str(manifest), str(bad)])

    # figure_library promote --source: the default caches only freeform art,
    # while --source all also caches template-backed art for reuse.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        m = tmp / "M.json"
        m.write_text(json.dumps({
            "chapter_title": "T",
            "sections": [{"id": "s", "title": "S", "items": [
                {"id": "i", "type": "theorem", "figures": [
                    {"id": "ff", "engine": "tikz", "source": "freeform",
                     "description": "A bespoke construction.", "reason": "r"},
                    {"id": "tp", "engine": "tikz", "source": "template",
                     "template": "function-plot",
                     "params": {"curves": [{"expr": "x", "domain": [0, 1]}]},
                     "description": "A plot.", "reason": "r"},
                ]}]}],
        }))
        fig = tmp / "fig"
        fig.mkdir()
        for fid in ("ff", "tp"):
            (fig / f"{fid}.tex").write_text(
                "\\begin{tikzpicture}\\end{tikzpicture}\n")
        lib_free = tmp / "lib-free"
        lib_all = tmp / "lib-all"
        run([PY, "scripts/figure_library.py", "init", str(lib_free)])
        run([PY, "scripts/figure_library.py", "init", str(lib_all)])
        c1, o1 = run([PY, "scripts/figure_library.py", "promote",
                      str(lib_free), str(fig), str(m)])
        c2, o2 = run([PY, "scripts/figure_library.py", "promote",
                      str(lib_all), str(fig), str(m), "--source", "all"])
        n_free = len(json.loads((lib_free / "index.json")
                                .read_text())["entries"])
        n_all = len(json.loads((lib_all / "index.json")
                               .read_text())["entries"])
        if (c1 == 0 and "1 added" in o1 and "1 not freeform" in o1
                and n_free == 1
                and c2 == 0 and "2 added" in o2 and "not freeform" not in o2
                and n_all == 2):
            print("ok   - figure_library promote --source selects freeform/all")
            passed += 1
        else:
            print(f"FAIL - promote --source: free={o1!r} all={o2!r} "
                  f"n_free={n_free} n_all={n_all}")
            failed += 1

    # prior_digest: statement callouts stay verbatim, derived material (proofs,
    # examples) collapses to an id-only index; a missing prior is an empty
    # digest, not an error.
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        prior = tmp / "P01.completed.md"
        prior.write_text(
            "# P01\n\n"
            "> [!definition] A group\n"
            "> A set with an associative operation.\n"
            "> ^group-def\n\n"
            "> [!theorem] Lagrange\n"
            "> The order of a subgroup divides that of the group.\n"
            "> ^lagrange\n\n"
            "> [!proof] Lagrange\n"
            "> Consider the cosets of H in G.\n"
            "> ^lagrange-proof\n\n"
            "> [!example] Z/6\n"
            "> The subgroup of order 3 has index 2.\n"
            "> ^z6-example\n"
        )
        code, out = run([PY, "scripts/prior_digest.py", str(prior)])
        missing_out = tmp / "d.md"
        code_missing, out_missing = run([PY, "scripts/prior_digest.py",
                                         str(tmp / "nope.md"),
                                         "--out", str(missing_out)])
        if (code == 0
                and "A set with an associative operation." in out
                and "The order of a subgroup divides" in out
                and "Consider the cosets of H in G." not in out
                and "- ^lagrange-proof [proof]" in out
                and "- ^z6-example [example]" in out
                and code_missing == 0 and "wrote" in out_missing
                and missing_out.read_text() == ""):
            print("ok   - prior_digest keeps statements, condenses the rest")
            passed += 1
        else:
            print(f"FAIL - prior_digest\n{out}\n--missing--\n{out_missing}")
            failed += 1

    # resume_probe: a fully materialized chapter (valid manifest + verified
    # chapter + exposition PDF) is skippable end to end, while the layout check
    # is never skipped (no artifact proves it ran).
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        notes = tmp / "Notes" / "XX" / "XX01.md"
        notes.parent.mkdir(parents=True)
        notes.write_text("# XX01 source\n")
        build = tmp / "Output" / "XX" / "XX01"
        build.mkdir(parents=True)
        shutil.copyfile(golden_manifest, build / "XX01.manifest.json")
        shutil.copyfile(golden_chapter, build / "XX01.completed.md")
        expo = tmp / "Exposition" / "XX" / "XX01.pdf"
        expo.parent.mkdir(parents=True)
        expo.write_bytes(b"%PDF-1.4\n")
        code, out = run([PY, "scripts/resume_probe.py", str(notes),
                         "--root", str(tmp), "--json"])
        try:
            state = json.loads(out)
        except json.JSONDecodeError:
            state = {}
        if (code == 0 and state.get("SKIP_INGEST") == 1
                and state.get("SKIP_PLAN") == 1
                and state.get("PLAN_STATE") == "reuse"
                and state.get("SKIP_SECTIONS") == 1
                and state.get("SKIP_COMPILE") == 1
                and state.get("SKIP_VISUAL") == 0):
            print("ok   - resume_probe skips completed stages but never the "
                  "layout check")
            passed += 1
        else:
            print(f"FAIL - resume_probe complete chapter\n{out}")
            failed += 1

        # A fresh PDF input with no artifacts yet must not skip anything.
        fresh = tmp / "Notes" / "YY" / "YY01.pdf"
        fresh.parent.mkdir(parents=True)
        fresh.write_bytes(b"%PDF-1.4\n")
        code, out = run([PY, "scripts/resume_probe.py", str(fresh),
                         "--root", str(tmp), "--json"])
        try:
            state = json.loads(out)
        except json.JSONDecodeError:
            state = {}
        if (code == 0 and state.get("SKIP_INGEST") == 0
                and state.get("SKIP_PLAN") == 0
                and state.get("SKIP_SECTIONS") == 0
                and state.get("SKIP_COMPILE") == 0
                and state.get("SKIP_VISUAL") == 0):
            print("ok   - resume_probe skips nothing on a fresh input")
            passed += 1
        else:
            print(f"FAIL - resume_probe fresh input\n{out}")
            failed += 1

    if args.with_compile:
        if shutil.which("latexmk") is None:
            print("skip - golden compile (latexmk not installed)")
        else:
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                # Name it <stem>.completed.md so this also exercises the
                # public-stem stripping in compile_pdf.sh.
                chapter = tmp / "golden.completed.md"
                shutil.copy(golden_chapter, chapter)
                expect_ok("compile golden chapter (.completed stem)",
                          ["bash", "scripts/compile_pdf.sh", str(chapter)])
                pdf = tmp / "golden.pdf"
                tex = tmp / "golden.tex"
                if pdf.is_file() and tex.is_file():
                    print("ok   - public artifact stem strips .completed")
                    passed += 1
                else:
                    print("FAIL - expected golden.pdf and golden.tex")
                    failed += 1

            # --pdf-dir sends the PDF to the exposition tree while the flat
            # .tex stays with the chapter in the build dir.
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                chapter = tmp / "golden.completed.md"
                shutil.copy(golden_chapter, chapter)
                pdfdir = tmp / "Exposition" / "samples"
                expect_ok("compile --pdf-dir writes the PDF to that dir",
                          ["bash", "scripts/compile_pdf.sh", str(chapter),
                           "--pdf-dir", str(pdfdir)])
                if (pdfdir / "golden.pdf").is_file() and (tmp / "golden.tex").is_file():
                    print("ok   - --pdf-dir PDF + flat .tex beside the chapter")
                    passed += 1
                else:
                    print("FAIL - expected Exposition/samples/golden.pdf and golden.tex")
                    failed += 1

            # The design smoke fixture exercises the report styling: title
            # page, numbered boxes, an xref hyperlink, a tagged equation, and
            # the prereq/lookahead boxes.
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                chapter = tmp / "design_smoke.md"
                shutil.copy(design_smoke, chapter)
                expect_ok("compile design smoke fixture",
                          ["bash", "scripts/compile_pdf.sh", str(chapter)])
                pdf = tmp / "design_smoke.pdf"
                if pdf.is_file():
                    print("ok   - design smoke produced a PDF")
                    passed += 1
                else:
                    print("FAIL - expected design_smoke.pdf")
                    failed += 1

            # The hazard fixture exercises the three compile hazards that broke
            # real runs: a pipe table (longtable), TeX-style \(..\) delimiters,
            # and raw Unicode math in prose / a prereq callout.
            with tempfile.TemporaryDirectory() as tmp:
                tmp = Path(tmp)
                chapter = tmp / "hazards.md"
                shutil.copy(ROOT / "samples/hazards.md", chapter)
                expect_ok("compile hazard fixture (longtable, \\(..\\), Unicode)",
                          ["bash", "scripts/compile_pdf.sh", str(chapter)])
                if (tmp / "hazards.pdf").is_file():
                    print("ok   - hazard fixture produced a PDF")
                    passed += 1
                else:
                    print("FAIL - expected hazards.pdf")
                    failed += 1

            # check_figure: render + optional --against side-by-side QA image.
            if shutil.which("pdflatex") and shutil.which("pdftoppm"):
                with tempfile.TemporaryDirectory() as tmp:
                    tmp = Path(tmp)
                    fdir = tmp / "figures"
                    fdir.mkdir()
                    (fdir / "probe.tex").write_text(
                        "\\begin{tikzpicture}\n"
                        "\\draw[->] (0,0) -- (1,0) node[right] {$x$};\n"
                        "\\end{tikzpicture}\n"
                    )
                    expect_ok("check_figure renders a snippet",
                              [PY, "scripts/check_figure.py", str(fdir),
                               "--id", "probe", "--render"])
                    render = fdir / "probe.render.png"
                    if render.is_file():
                        print("ok   - check_figure produced a render PNG")
                        passed += 1
                    else:
                        print("FAIL - expected probe.render.png")
                        failed += 1
                    expect_ok("check_figure --against builds a QA image",
                              [PY, "scripts/check_figure.py", str(fdir),
                               "--id", "probe", "--render",
                               "--against", str(render)])
                    if (fdir / "probe.qa.png").is_file():
                        print("ok   - check_figure produced a QA composite")
                        passed += 1
                    else:
                        print("FAIL - expected probe.qa.png")
                        failed += 1
                    junk = tmp / "not-an-image.txt"
                    junk.write_text("not an image\n")
                    expect_ok("check_figure --against degrades gracefully",
                              [PY, "scripts/check_figure.py", str(fdir),
                               "--id", "probe", "--render",
                               "--against", str(junk)])

                    # python engine: build_figure.py normalizes a matplotlib
                    # script to a pure-pgf <id>.tex that check_figure can compile.
                    (fdir / "pyplot.py").write_text(
                        "import matplotlib\n"
                        "matplotlib.use('Agg')\n"
                        "import matplotlib.pyplot as plt\n"
                        "import figstyle\n"
                        "figstyle.apply()\n"
                        "fig, ax = plt.subplots()\n"
                        "ax.plot([0, 1], [0, 1])\n"
                        "figstyle.save(fig, 'pyplot.pgf')\n"
                    )
                    expect_ok("build_figure normalizes a python figure",
                              [PY, "scripts/build_figure.py", str(fdir),
                               "--id", "pyplot"])
                    if (fdir / "pyplot.tex").is_file():
                        print("ok   - build_figure produced pyplot.tex")
                        passed += 1
                    else:
                        print("FAIL - expected pyplot.tex")
                        failed += 1
                    expect_ok("check_figure compiles the built python figure",
                              [PY, "scripts/check_figure.py", str(fdir),
                               "--id", "pyplot"])

                    # Rendered archetypes compile against the shared figure
                    # style (tikz, tikz-cd and pgfplots paths).
                    tparams = dict(TEMPLATE_SAMPLES)
                    for tname, tparam in tparams.items():
                        pf = fdir / f"{tname}.json"
                        pf.write_text(json.dumps(tparam))
                        run([PY, "scripts/render_template.py", tname, str(pf),
                             "--out", str(fdir / f"{tname}.tex")])
                    ids = []
                    for tname in tparams:
                        ids += ["--id", tname]
                    expect_ok("rendered archetypes compile",
                              [PY, "scripts/check_figure.py", str(fdir)] + ids)
            else:
                print("skip - check_figure render (pdflatex/pdftoppm missing)")

    # preprocess_pages.py: the conservative ingest cleanup must run in place,
    # raise contrast, keep its first stdout line machine-readable, guard a
    # blank-page trim, and honor the EXPOGENT_PREPROCESS=0 A/B control toggle.
    magick = shutil.which("magick") or shutil.which("convert")
    if magick:
        def std_of(path):
            return float(subprocess.run(
                [magick, "identify", "-format", "%[fx:standard_deviation]", str(path)],
                check=True, capture_output=True, text=True).stdout)

        with tempfile.TemporaryDirectory() as td:
            td = Path(td)
            page = td / "T-page-1.png"
            subprocess.run([magick, "-size", "400x600", "xc:gray80", "-fill",
                            "gray95", "-draw", "rectangle 100,200 300,400", str(page)],
                           check=True)
            before = std_of(page)
            code, out = run(["env", "EXPOGENT_PREPROCESS=1", PY,
                             "scripts/preprocess_pages.py", str(td), "--no-trim"])
            if (code == 0 and out.startswith("PREPROCESSED= 1")
                    and std_of(page) > before):
                print("ok   - preprocess_pages raises contrast, machine-readable first line")
                passed += 1
            else:
                print(f"FAIL - preprocess_pages contrast/first-line\n{out}")
                failed += 1

            blank = td / "B-page-1.png"
            subprocess.run([magick, "-size", "400x600", "xc:white", str(blank)],
                           check=True)
            code, out = run(["env", "EXPOGENT_PREPROCESS=1", PY,
                             "scripts/preprocess_pages.py", str(td)])
            dim = subprocess.run([magick, "identify", "-format", "%wx%h", str(blank)],
                                 check=True, capture_output=True, text=True).stdout
            if code == 0 and "trim-guard" in out and dim == "400x600":
                print("ok   - preprocess_pages guards a blank-page trim")
                passed += 1
            else:
                print(f"FAIL - preprocess_pages blank trim guard ({dim})\n{out}")
                failed += 1

            code_off, out_off = run([PY, "scripts/preprocess_pages.py", str(td)])
            code_on, out_on = run(["env", "EXPOGENT_PREPROCESS=1", PY,
                                   "scripts/preprocess_pages.py", str(td), "--dry-run"])
            if (code_off == 0 and "skipped=disabled" in out_off
                    and code_on == 0 and out_on.startswith("PREPROCESSED=")):
                print("ok   - preprocess_pages is opt-in (default skip, env enables)")
                passed += 1
            else:
                print(f"FAIL - preprocess_pages opt-in toggle\n{out_off}\n{out_on}")
                failed += 1
    else:
        print("skip - preprocess_pages (ImageMagick missing)")

    print(f"\n{passed} passed, {failed} failed")
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
