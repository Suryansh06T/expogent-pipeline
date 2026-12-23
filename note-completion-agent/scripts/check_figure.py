#!/usr/bin/env python3
"""Compile-check (and optionally render) note-figure LaTeX snippets.

Each <id>.tex in the figures directory is wrapped in a standalone document
that mirrors the packages and styling loaded for the final chapter (via
tex/figstyle.tex) and compiled with pdflatex. The note-figure agent uses this
to self-check its own work, and the orchestrator uses it as a gate before any
section is written. With --render it also produces <id>.render.png next to the
snippet so the figure can be inspected for legibility and style. With --against
PAGE.png it additionally builds <id>.qa.png, a labeled side-by-side of the
source page and the render, as an optional reference for correct labels and
notation (best effort: if Pillow is unavailable the compile result is
unaffected).

Usage:
    python3 scripts/check_figure.py <figures_dir> [--id ID ...] [--render]
                                     [--against PAGE.png]

Exit status: 0 if every checked snippet compiles, 1 if any fails, 2 on bad
arguments (missing directory, no snippets).
"""
import argparse
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

FSTYLE = Path(__file__).resolve().parent / "tex" / "figstyle.tex"

BASE = r"""\documentclass[border=2pt]{standalone}
\usepackage{xcolor}
\usepackage{amsmath,amssymb}"""


def preamble(figdir):
    """Standalone preamble: chapter packages, shared figure style, image path."""
    return (BASE + "\n" + FSTYLE.read_text(encoding="utf-8")
            + "\n\\graphicspath{{" + str(figdir).rstrip("/") + "/}}")


def compile_one(snippet, workdir, render, render_out, pre):
    doc = (pre + "\n\\begin{document}\n" + snippet.strip()
           + "\n\\end{document}\n")
    (workdir / "figure.tex").write_text(doc, encoding="utf-8")
    proc = subprocess.run(
        ["pdflatex", "-interaction=nonstopmode", "-halt-on-error",
         "-file-line-error", "figure.tex"],
        cwd=workdir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        text=True,
    )
    if proc.returncode != 0:
        log = workdir / "figure.log"
        lines = log.read_text(errors="replace").splitlines() \
            if log.exists() else []
        hits = [line for line in lines
                if line.startswith("!") or line.startswith("./figure.tex:")
                or "Fatal error" in line]
        detail = "\n".join((hits or lines)[-8:]) or (proc.stdout or "")[-600:]
        return False, detail
    if not render:
        return True, ""
    subprocess.run(
        ["pdftoppm", "-png", "-r", "150", "-singlefile",
         "figure.pdf", "figure"],
        cwd=workdir, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
        check=True,
    )
    png = workdir / "figure.png"
    if png.exists():
        shutil.copy(png, render_out)
    return True, str(render_out)


def make_side_by_side(render_png, page_png, out_png, max_w=1400, max_h=1400):
    """Compose source page + render into one labeled PNG. Best effort.

    Each image is scaled to fit a bounded box (never more than 6x upscaled) and
    the two are placed side by side, so both stay legible regardless of aspect
    ratio. Returns the output path on success and None if Pillow is missing or
    either input cannot be read, so a QA-image failure never changes the
    compile gate.
    """
    try:
        from PIL import Image, ImageDraw, ImageFont
    except Exception:
        return None
    try:
        page = Image.open(page_png).convert("RGB")
        render = Image.open(render_png).convert("RGB")
    except Exception:
        return None

    def fitted(img):
        ratio = min(max_w / img.width, max_h / img.height, 6.0)
        return img.resize((max(1, round(img.width * ratio)),
                           max(1, round(img.height * ratio))), Image.LANCZOS)

    page = fitted(page)
    render = fitted(render)
    try:
        font = ImageFont.truetype("DejaVuSans-Bold.ttf", 28)
    except Exception:
        font = ImageFont.load_default()
    gap = 30
    label_h = 40
    body_h = max(page.height, render.height)
    canvas = Image.new("RGB", (page.width + gap + render.width,
                               body_h + label_h), "white")
    canvas.paste(page, (0, label_h))
    canvas.paste(render, (page.width + gap, label_h))
    draw = ImageDraw.Draw(canvas)
    draw.text((6, 6), "SOURCE", fill="black", font=font)
    draw.text((page.width + gap + 6, 6), "FIGURE", fill="black", font=font)
    out_png = Path(out_png)
    canvas.save(out_png)
    return out_png


def main(argv):
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("figures_dir")
    ap.add_argument("--id", action="append", default=[],
                    help="check only this figure id (repeatable)")
    ap.add_argument("--render", action="store_true",
                    help="also render each snippet to <id>.render.png")
    ap.add_argument("--against", metavar="PAGE.png", default=None,
                    help="with --render, also build <id>.qa.png comparing "
                         "a reference page against the render (best effort)")
    args = ap.parse_args(argv)

    fdir = Path(args.figures_dir)
    if not fdir.is_dir():
        print(f"FAIL: {fdir} is not a directory", file=sys.stderr)
        return 2
    ids = args.id or sorted(p.stem for p in fdir.glob("*.tex"))
    if not ids:
        print(f"FAIL: no .tex snippets in {fdir}", file=sys.stderr)
        return 2

    pre = preamble(fdir)
    failures = 0
    for fid in ids:
        src = fdir / f"{fid}.tex"
        if not src.exists():
            print(f"FAIL {fid}: missing {src}")
            failures += 1
            continue
        tmp = Path(tempfile.mkdtemp(prefix=f"chkfig-{fid}-"))
        try:
            out = fdir / f"{fid}.render.png" if args.render else None
            ok, info = compile_one(src.read_text(encoding="utf-8"), tmp,
                                   args.render, out, pre)
        except subprocess.CalledProcessError as exc:
            ok, info = False, str(exc)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
        if ok:
            line = f"PASS {fid}"
            if args.render:
                line += f" render={info}"
                if args.against:
                    qa = make_side_by_side(Path(info), Path(args.against),
                                           fdir / f"{fid}.qa.png")
                    if qa:
                        line += f" qa={qa}"
            print(line)
        else:
            print(f"FAIL {fid}: {info}")
            failures += 1

    return 1 if failures else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
