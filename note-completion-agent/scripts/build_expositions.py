#!/usr/bin/env python3
"""Batch-run the note-completion pipeline over every unbuilt chapter.

Usage:
    python3 scripts/build_expositions.py [NOTES_DIR] [options]

Scans a notes tree (default `<root>/Notes`) for raw inputs (`.md`/`.pdf`, not
pipeline artifacts), skips any chapter whose final PDF already exists under
`<root>/Exposition/<SUBJECT>/<STEM>.pdf`, and runs the rest through the
`note-completion` agent one at a time, in natural stem order (so `CM2` precedes
`CM10` and `CM02`). A run that produces no PDF is retried up to `--attempts`
times; transient failures (an empty planner turn, a dropped model call) then
recover without manual intervention. The whole thing is idempotent: re-running
it only touches chapters still missing a PDF.

The script shells out to the `opencode` CLI, so it expects `opencode` on PATH
and `DEEPSEEK_API_KEY` in the environment (see the repository README). Each
attempt's combined stdout/stderr is written to `--log-dir` (default
`<root>/Output/.build-logs`).

Options:
    --root DIR        workspace root holding Notes/, Output/, Exposition/
                      (default: the parent of NOTES_DIR, else cwd)
    --cwd DIR         directory to run opencode in (default: ROOT). The input
                      path in the prompt is made relative to it, so a workspace
                      nested inside a repo (e.g. Vam/) can still resolve
                      scripts/ and prompts/ from the repo root.
    --attempts N      max attempts per chapter (default: 2)
    --subject SUBJ    only chapters whose subject folder matches
    --only S1,S2,...  only these stems
    --log-dir DIR     where per-attempt logs are written
    --agent NAME      opencode agent to run (default: note-completion)
    --timeout SECS    kill an attempt after this long (0 = no limit)
    --jobs N          build up to N subjects concurrently (default: 1).
                      Chapters within a subject always run in order, since
                      each one uses the previous chapter as continuity context.
    --dry-run         list the queue and exit without running anything

Exit status is 0 when every queued chapter ends with a PDF, 1 otherwise.
"""

import argparse
import shutil
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from note_paths import _is_input_file, _stem_key, derive  # noqa: E402

MSG = (
    "Input file to process: {rel}. Follow prompts/orchestrator.txt exactly, "
    "step by step, and do not skip any step."
)


def discover(notes_dir, subject=None, only=None):
    """Return the sorted list of raw note inputs under `notes_dir`."""
    inputs = [p for p in notes_dir.rglob("*") if p.is_file() and _is_input_file(p)]
    if subject:
        inputs = [p for p in inputs if p.parent.name == subject]
    if only:
        wanted = {s.strip() for s in only if s.strip()}
        inputs = [p for p in inputs if p.stem in wanted]
    return sorted(inputs, key=lambda p: _stem_key(p.stem))


def main(argv):
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("notes_dir", nargs="?", default=None,
                        help="notes tree to scan (default: <root>/Notes)")
    parser.add_argument("--root", default=None,
                        help="workspace root holding Notes/, Output/, Exposition/")
    parser.add_argument("--cwd", default=None,
                        help="directory to run opencode in (default: --root)")
    parser.add_argument("--attempts", type=int, default=2,
                        help="max attempts per chapter (default: 2)")
    parser.add_argument("--subject", default=None,
                        help="only chapters in this subject folder")
    parser.add_argument("--only", default=None,
                        help="comma-separated stem allow-list")
    parser.add_argument("--log-dir", default=None,
                        help="where per-attempt logs are written")
    parser.add_argument("--agent", default="note-completion",
                        help="opencode agent to run (default: note-completion)")
    parser.add_argument("--timeout", type=float, default=0.0,
                        help="kill an attempt after SECS (0 = no limit)")
    parser.add_argument("--jobs", type=int, default=1,
                        help="build up to N subjects concurrently (default: 1)")
    parser.add_argument("--dry-run", action="store_true",
                        help="list the queue and exit")
    args = parser.parse_args(argv)

    if args.attempts < 1:
        print("ERROR: --attempts must be >= 1", file=sys.stderr)
        return 2
    if args.jobs < 1:
        print("ERROR: --jobs must be >= 1", file=sys.stderr)
        return 2

    if args.notes_dir:
        notes_dir = Path(args.notes_dir).expanduser().resolve()
    else:
        root_hint = Path(args.root).expanduser().resolve() if args.root else Path.cwd()
        notes_dir = root_hint / "Notes"
    if not notes_dir.is_dir():
        print(f"ERROR: notes directory not found: {notes_dir}", file=sys.stderr)
        return 2

    root = (Path(args.root).expanduser().resolve() if args.root
            else notes_dir.parent)
    workdir = (Path(args.cwd).expanduser().resolve() if args.cwd else root)
    if not workdir.is_dir():
        print(f"ERROR: working directory not found: {workdir}", file=sys.stderr)
        return 2
    log_dir = (Path(args.log_dir).expanduser().resolve() if args.log_dir
               else root / "Output" / ".build-logs")

    only = args.only.split(",") if args.only else None
    inputs = discover(notes_dir, args.subject, only)

    queue = []
    for inp in inputs:
        try:
            paths = derive(inp, root)
        except ValueError as exc:
            print(f"WARN: skipping {inp}: {exc}", file=sys.stderr)
            continue
        if Path(paths["EXPO_PDF"]).is_file():
            continue
        queue.append((inp, paths))

    print(f"root: {root}")
    print(f"notes: {notes_dir}")
    if workdir != root:
        print(f"cwd: {workdir}")
    print(f"queue ({len(queue)} unbuilt): "
          f"{[p.stem for p, _ in queue]}", flush=True)
    if args.dry_run or not queue:
        return 0

    if shutil.which("opencode") is None:
        print("ERROR: `opencode` not found on PATH", file=sys.stderr)
        return 2

    log_dir.mkdir(parents=True, exist_ok=True)

    def build_chapter(inp, paths, prefix=""):
        stem = paths["STEM"]
        rel = inp.relative_to(workdir) if inp.is_relative_to(workdir) else inp
        pdf = Path(paths["EXPO_PDF"])
        built = False
        attempts_used = 0
        last_rc = None
        started = time.time()
        for attempt in range(1, args.attempts + 1):
            attempts_used = attempt
            log_path = log_dir / f"{stem}.attempt{attempt}.log"
            cmd = ["opencode", "run", "--agent", args.agent,
                   MSG.format(rel=rel)]
            with open(log_path, "w", encoding="utf-8") as fh:
                try:
                    last_rc = subprocess.call(
                        cmd, cwd=str(workdir), stdout=fh,
                        stderr=subprocess.STDOUT,
                        timeout=args.timeout or None,
                    )
                except subprocess.TimeoutExpired:
                    last_rc = -1
                    fh.write(f"\n[build_expositions] attempt timed out after "
                             f"{args.timeout}s\n")
            if pdf.is_file():
                built = True
                break
            print(f"{prefix}  {stem}: attempt {attempt} produced no PDF "
                  f"(rc={last_rc}); log={log_path}", flush=True)
        minutes = (time.time() - started) / 60
        print(f"{prefix}DONE {stem} attempts={attempts_used} rc={last_rc} "
              f"pdf={built} {minutes:.1f}min", flush=True)
        return (stem, attempts_used, last_rc, built, minutes)

    groups = {}
    for inp, paths in queue:
        groups.setdefault(paths["SUBJECT"], []).append((inp, paths))
    # Parallelism is per subject: a chapter's planner reads the previous
    # chapter of the same subject, so intra-subject order must be preserved.

    def run_group(subject, items):
        prefix = f"[{subject}] " if args.jobs > 1 else ""
        return [build_chapter(inp, paths, prefix) for inp, paths in items]

    if args.jobs == 1:
        results = run_group("", queue)
    else:
        print("subjects: " + ", ".join(
            f"{subject}({len(items)})" for subject, items in groups.items()),
            flush=True)
        results = []
        with ThreadPoolExecutor(max_workers=args.jobs) as pool:
            futures = [pool.submit(run_group, subject, items)
                       for subject, items in groups.items()]
            for future in as_completed(futures):
                results.extend(future.result())
        results.sort(key=lambda r: _stem_key(r[0]))

    print("\n=== summary ===")
    for stem, attempts_used, rc, built, minutes in results:
        print(f"{'built ' if built else 'FAILED'} {stem:12s} "
              f"attempts={attempts_used} rc={rc} {minutes:.1f}min")
    built_n = sum(1 for *_, built, _ in results if built)
    print(f"{built_n}/{len(results)} built")
    return 0 if built_n == len(results) else 1


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
