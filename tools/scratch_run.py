#!/usr/bin/env python3
"""Run the note-completion pipeline on one chapter in an isolated scratch root.

The A/B harness for cost-reduction work. It copies a single chapter's raw input
(plus the continuity inputs and a pristine figure library) into a throwaway root
under /tmp, wires up the same opencode config the real workspace uses, and
optionally launches `opencode run`. Because the root is derived from the copied
input's location, the real `Output/` and `Exposition/` are never touched.

Usage:
    python3 tools/scratch_run.py ED05 --label baseline          # stage only
    python3 tools/scratch_run.py ED05 --label baseline --run    # stage and run
    python3 tools/scratch_run.py ED05 --label t1-writer --run --timeout 3600
    python3 tools/scratch_run.py ED05 --label baseline --report # cost only

The staged root holds:
    opencode.json            copy of the real config (no relative-path surprises)
    prompts/ scripts/ schemas/ samples/ .opencode/   symlinks into the real repo
    Notes/<SUBJECT>/<STEM>.<ext>                     the raw input
    Output/<SUBJECT>/<PRIOR>/<PRIOR>.completed.md    continuity (if any)
    Output/.figure-library/                          pristine snapshot
    Output/ Exposition/                              where the run writes

After (or with `--report`) it prints the per-stage cost of the run found in the
scratch directory via tools/cost_report.py.
"""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REAL_ROOT = HERE.parent
SCRIPTS = REAL_ROOT / "note-completion-agent" / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.path.insert(0, str(HERE))

import cost_report  # noqa: E402
from note_paths import derive, _is_input_file  # noqa: E402

MSG = (
    "Input file to process: {rel}. Follow prompts/orchestrator.txt exactly, "
    "step by step, and do not skip any step."
)

# NOTE: `.opencode` is deliberately NOT linked. opencode resolves a symlinked
# `.opencode` back to its real directory and adopts the real repo as the project
# root, which would make every bash step run there. The scratch root is instead
# made a real git worktree (see stage) so opencode treats it as its own project.
LINK_NAMES = ("prompts", "scripts", "schemas", "samples")


def find_input(stem, subject=None):
    notes = REAL_ROOT / "Notes"
    for path in notes.rglob("*"):
        if (path.is_file() and path.stem == stem
                and _is_input_file(path)
                and (subject is None or path.parent.name == subject)):
            return path.resolve()
    raise SystemExit(f"ERROR: no raw input named {stem!r} under {notes}")


def stage(stem, subject, scratch, use_library=True):
    if scratch.exists():
        shutil.rmtree(scratch)
    (scratch / "Notes").mkdir(parents=True)
    (scratch / "Output").mkdir()
    (scratch / "Exposition").mkdir()

    if not (REAL_ROOT / "opencode.json").is_file():
        raise SystemExit("ERROR: real opencode.json not found")
    shutil.copy2(REAL_ROOT / "opencode.json", scratch / "opencode.json")
    for name in LINK_NAMES:
        target = REAL_ROOT / name
        if target.exists():
            os.symlink(target, scratch / name)

    # A real git worktree makes opencode scope the run to the scratch root
    # instead of searching upward for another project.
    subprocess.run(["git", "init", "-q"], cwd=str(scratch), check=False)

    inp = find_input(stem, subject)
    subj = inp.parent.name
    dest = scratch / "Notes" / subj / inp.name
    dest.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(inp, dest)

    real_paths = derive(inp, REAL_ROOT)
    prior_chapter = real_paths.get("PRIOR_CHAPTER")
    if prior_chapter and Path(prior_chapter).is_file():
        rel = Path(prior_chapter).resolve().relative_to(REAL_ROOT)
        out = scratch / rel
        out.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(prior_chapter, out)
    elif real_paths.get("PRIOR_STEM"):
        print(f"WARN: predecessor {real_paths['PRIOR_STEM']} has no completed "
              "chapter; continuity will be missing", file=sys.stderr)

    lib = REAL_ROOT / "Output" / ".figure-library"
    if use_library and lib.is_dir():
        shutil.copytree(lib, scratch / "Output" / ".figure-library")

    return dest.relative_to(scratch), subj


def run(scratch, rel_input, agent, timeout, log):
    msg = MSG.format(rel=rel_input)
    cmd = ["opencode", "run", "--agent", agent, msg]
    print(f"$ {' '.join(cmd)}   (cwd={scratch})", flush=True)
    # opencode scopes a run to $PWD, NOT to the process working directory, so a
    # chdir alone still points it at the shell's original project. Override PWD.
    env = os.environ.copy()
    env["PWD"] = str(scratch)
    env["OLDPWD"] = str(scratch)
    with open(log, "w", encoding="utf-8") as fh:
        proc = subprocess.run(
            cmd, cwd=str(scratch), env=env, stdout=fh,
            stderr=subprocess.STDOUT, timeout=timeout or None,
        )
    print(f"opencode exited rc={proc.returncode}; log={log}", flush=True)
    return proc.returncode


def report(scratch):
    conn = cost_report.connect(str(cost_report.DEFAULT_DB))
    roots = cost_report.roots_in_dir(conn, scratch, "chapter")
    if not roots:
        print("no run session found in scratch directory", file=sys.stderr)
        return 1
    rep = cost_report.enrich(
        cost_report.analyze(conn, max(
            roots,
            key=lambda rid: conn.execute(
                "SELECT time_created FROM session WHERE id = ?", (rid,)
            ).fetchone()["time_created"],
        )),
        cost_report.DEFAULT_PRICES,
    )
    cost_report.print_report(rep, 0)
    (scratch / "cost.json").write_text(json.dumps(rep, indent=2))
    return 0


def main(argv):
    ap = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("stem")
    ap.add_argument("--subject", default=None)
    ap.add_argument("--label", default="run")
    ap.add_argument("--scratch", default=None)
    ap.add_argument("--agent", default="note-completion")
    ap.add_argument("--timeout", type=float, default=0.0)
    ap.add_argument("--run", action="store_true")
    ap.add_argument("--report", action="store_true")
    ap.add_argument("--no-library", action="store_true")
    args = ap.parse_args(argv)

    scratch = Path(args.scratch).expanduser().resolve() if args.scratch else (
        Path("/tmp/opencode/ab") / f"{args.stem}-{args.label}")
    rel_input, subj = stage(args.stem, args.subject, scratch,
                            use_library=not args.no_library)
    print(f"staged: {scratch}  (input {rel_input}, subject {subj})")

    if args.run:
        run(scratch, rel_input, args.agent, args.timeout,
            scratch / "run.log")
        return report(scratch)
    if args.report:
        return report(scratch)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
