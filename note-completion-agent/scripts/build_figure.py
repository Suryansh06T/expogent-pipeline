#!/usr/bin/env python3
"""Build "python"-engine figures into LaTeX snippets.

The note-figure agent may choose `engine: python` for a figure whose cleanest
rendering is matplotlib/networkx/etc. It writes <id>.py in the figures
directory; this helper runs it headless and normalizes the result into
<id>.tex so the rest of the pipeline (check_figure.py, section_prompt.py)
treats it exactly like a hand-written LaTeX snippet.

A figure script should:

    import figstyle
    figstyle.apply()
    ...
    figstyle.save(fig, "<id>.pgf")     # LaTeX-native (preferred), or
    figstyle.save(fig, "<id>.pdf")     # image fallback (also .png)

The script is run with cwd=<figures_dir>, MPLBACKEND=Agg and the scripts
directory on PYTHONPATH (so `import figstyle` works). Normalization, in order
of preference:

    <id>.pgf present  -> <id>.tex is the pgf picture (pure LaTeX, portable)
    <id>.pdf present  -> <id>.tex is \\includegraphics[width=\\linewidth]{<id>.pdf}
    <id>.png present  -> ... same with .png
    <id>.tex present  -> left as the script wrote it

Usage:
    python3 scripts/build_figure.py <figures_dir> [--id ID ...]

Exit status: 0 if every requested figure builds, 1 if any fails, 2 on bad
arguments (missing directory, no scripts found).
"""
import argparse
import os
import subprocess
import sys
from pathlib import Path

SCRIPTS = Path(__file__).resolve().parent
TAIL = 40


def normalize(figdir, fid):
    """Write <id>.tex from whatever the script produced. Returns (ok, info)."""
    pgf = figdir / f"{fid}.pgf"
    pdf = figdir / f"{fid}.pdf"
    png = figdir / f"{fid}.png"
    tex = figdir / f"{fid}.tex"
    if pgf.exists():
        tex.write_text(pgf.read_text(encoding="utf-8"), encoding="utf-8")
        return True, f"tex={tex} (pgf)"
    for img in (pdf, png):
        if img.exists():
            tex.write_text(
                "\\includegraphics[width=\\linewidth]{%s}\n" % img.name,
                encoding="utf-8",
            )
            return True, f"tex={tex} (image {img.name})"
    if tex.exists():
        return True, f"tex={tex} (script-authored)"
    return False, f"no {fid}.pgf/.pdf/.png/.tex produced"


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("figures_dir")
    ap.add_argument("--id", action="append", default=[],
                    help="build only this figure id (repeatable)")
    args = ap.parse_args(argv)

    figdir = Path(args.figures_dir)
    if not figdir.is_dir():
        print(f"FAIL: {figdir} is not a directory", file=sys.stderr)
        return 2
    ids = args.id or sorted(p.stem for p in figdir.glob("*.py"))
    if not ids:
        print(f"FAIL: no .py figure scripts in {figdir}", file=sys.stderr)
        return 2

    env = dict(os.environ)
    env["MPLBACKEND"] = "Agg"
    env["PYTHONPATH"] = os.pathsep.join(
        [str(SCRIPTS)] + ([env["PYTHONPATH"]] if env.get("PYTHONPATH") else [])
    )

    failures = 0
    for fid in ids:
        script = figdir / f"{fid}.py"
        if not script.exists():
            print(f"FAIL {fid}: missing {script}")
            failures += 1
            continue
        proc = subprocess.run(
            [sys.executable, str(script)], cwd=str(figdir), env=env,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
        )
        if proc.returncode != 0:
            tail = "\n".join((proc.stdout or "").splitlines()[-TAIL:])
            print(f"FAIL {fid}: script exited {proc.returncode}\n{tail}")
            failures += 1
            continue
        ok, info = normalize(figdir, fid)
        if ok:
            print(f"PASS {fid} {info}")
        else:
            print(f"FAIL {fid}: {info}")
            failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
