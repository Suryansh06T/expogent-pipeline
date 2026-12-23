#!/usr/bin/env bash
#
# compile_pdf.sh -- compile a completed Obsidian markdown chapter to PDF.
#
# Pipeline (deterministic shell step, no LLM involved):
#   1. Python pre-pass on the markdown: outside fenced code blocks, drop
#      Obsidian "^block-id" marker lines, capture each callout's item id as an
#      attribute, and rewrite "[[#^id|text]]" wikilinks into bracketed spans the
#      Lua filter turns into hyperlinks.
#   2. Python metadata pass: read the chapter title (and optional
#      course/subtitle from the sibling manifest) and emit meta.tex for the
#      title page.
#   3. pandoc (+ Lua filter) -> .tex: Obsidian callouts become numbered
#      tcolorbox theorem environments; fenced ```latex blocks become inline
#      LaTeX pictures. The shared figure style (tex/figstyle.tex) is included
#      before the preamble; if .build/<stem>-figures/ exists, image-fallback
#      artifacts are copied beside the public .tex and a \graphicspath is
#      injected so \includegraphics resolves.
#   4. latexmk/xelatex -> PDF.
#
# Usage:
#   bash scripts/compile_pdf.sh <chapter.md> [--pdf-dir DIR] [--tex-dir DIR]
#
# Writes the PDF to <pdf-dir>/<stem>.pdf (default: next to the chapter) and
# keeps the standalone LaTeX source (pandoc output, preamble inlined) at
# <tex-dir>/<stem>.tex (default: next to the chapter, flat). The *public* stem
# strips a trailing `.completed`, so a chapter named `<stem>.completed.md`
# yields `<stem>.pdf` / `<stem>.tex` / `<stem>.log`. The pipeline passes
# `--pdf-dir <exposition dir>` so the PDF lands in the separate Exposition tree
# while the build files stay with the chapter. Scratch build files live in
# <chapter dir>/.build/<stem>/ and are removed on success. On failure the
# compiler log is preserved at <chapter dir>/<stem>.log (and inside the build
# dir) and the script exits non-zero so the note-pdf agent can diagnose it.

set -euo pipefail

CHAPTER=""
PDF_DIR=""
TEX_DIR=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --pdf-dir)
      [[ $# -ge 2 ]] || { echo "ERROR: --pdf-dir needs a value" >&2; exit 2; }
      PDF_DIR="$2"; shift 2 ;;
    --tex-dir)
      [[ $# -ge 2 ]] || { echo "ERROR: --tex-dir needs a value" >&2; exit 2; }
      TEX_DIR="$2"; shift 2 ;;
    -*)
      echo "ERROR: unknown option: $1" >&2; exit 2 ;;
    *)
      if [[ -z "$CHAPTER" ]]; then
        CHAPTER="$1"
      else
        echo "ERROR: unexpected argument: $1" >&2; exit 2
      fi
      shift ;;
  esac
done

if [[ -z "$CHAPTER" ]]; then
  echo "usage: bash scripts/compile_pdf.sh <chapter.md> [--pdf-dir DIR] [--tex-dir DIR]" >&2
  exit 2
fi

CHAPTER="$(realpath "$CHAPTER")"
DIR="$(dirname "$CHAPTER")"
STEM="$(basename "$CHAPTER" .md)"
PDF_DIR="${PDF_DIR:-$DIR}"
TEX_DIR="${TEX_DIR:-$DIR}"

# Public artifact stem: a chapter `<stem>.completed.md` publishes as
# `<stem>.pdf` / `<stem>.tex` / `<stem>.log`.
OUT_STEM="$STEM"
case "$OUT_STEM" in
  *.completed) OUT_STEM="${OUT_STEM%.completed}" ;;
esac

if [[ ! -f "$CHAPTER" ]]; then
  echo "ERROR: chapter not found: $CHAPTER" >&2
  exit 2
fi

BUILD="$DIR/.build/$STEM"
mkdir -p "$BUILD"

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PRE="$BUILD/$STEM.pre.md"
TEX="$BUILD/$STEM.tex"
META="$BUILD/$STEM.meta.tex"

# --- 1. Pre-pass: strip Obsidian-only syntax and normalize callouts --------
python3 - "$CHAPTER" "$PRE" "$SCRIPT_DIR" <<'PY'
import re
import sys

sys.path.insert(0, sys.argv[3])
import _nc_text

src, dst = sys.argv[1], sys.argv[2]

# Make model-written math pdflatex-safe outside fenced code blocks: `\(..\)` /
# `\[..\]` -> `$..$` / `$$..$$`, and Unicode math glyphs -> LaTeX.
norm = _nc_text.normalize_latex_text

WIKI = re.compile(r"\[\[(.*?)\]\]")
MARK = re.compile(r"^\^([a-z0-9]+(?:-[a-z0-9]+)*)\s*$")
CALLOUT = re.compile(r"^\[!([A-Za-z]+)[+%-]?\](.*)$")
CALLTYPES = {"axiom", "definition", "theorem", "lemma",
             "proof", "example", "counterexample", "exercise", "solution",
             "remark", "prereq", "lookahead"}
# Label prefixes must match the \newtcbtheorem prefixes in tex/preamble.tex.
PREFIX = {"axiom": "axm", "definition": "def", "theorem": "thm",
          "lemma": "lem", "example": "exa", "counterexample": "cex",
          "exercise": "ex", "solution": "sol", "remark": "rem",
          "proof": "prf"}


def marker_of(inner):
    """Return the block-id on an already-de-blockquoted line, or None."""
    m = MARK.match(inner.strip())
    return m.group(1) if m else None


lines = open(src, encoding="utf-8").read().splitlines()
n = len(lines)

# --- Pass 1: map item id -> callout type (for cross-reference prefixes) ----
id2type = {}
i = 0
in_fence = False
while i < n:
    line = lines[i]
    stripped = line.lstrip()
    if stripped.startswith("```"):
        in_fence = not in_fence
        i += 1
        continue
    if not in_fence and stripped.startswith(">"):
        m = CALLOUT.match(stripped[1:].lstrip())
        if m and m.group(1) in CALLTYPES:
            ctype = m.group(1)
            last = None
            j = i + 1
            while j < n and lines[j].lstrip().startswith(">"):
                inner = lines[j].lstrip()[1:]
                if inner.startswith(" "):
                    inner = inner[1:]
                mk = marker_of(inner)
                if mk:
                    last = mk
                j += 1
            if last:
                id2type[last] = ctype
            i = j
            continue
    i += 1


def xref(inside):
    """Rewrite one [[...]] wikilink as a bracketed span the Lua filter reads."""
    if "|" in inside:
        target_part, alias = inside.split("|", 1)
    else:
        target_part, alias = inside, ""
    target_part = target_part.strip()
    alias = alias.strip()
    if "#^" in target_part:
        chapter, tid = target_part.split("#^", 1)
        chapter = chapter.strip()
        text = alias or tid
        if chapter in ("", "#"):
            pre = PREFIX.get(id2type.get(tid, ""), "")
            return f'[{text}]{{.xref target="{tid}" xrefprefix="{pre}"}}'
        return f'[{text}]{{.xref target="{tid}" xrefchapter="{chapter}"}}'
    return alias or target_part


def wiki_repl(m):
    return xref(m.group(1))


# --- Pass 2: emit preprocessed markdown ------------------------------------
out = []
i = 0
in_fence = False
while i < n:
    line = lines[i]
    stripped = line.lstrip()

    if stripped.startswith("```"):
        in_fence = not in_fence
        out.append(line)
        i += 1
        continue

    if not in_fence and stripped.startswith(">"):
        m = CALLOUT.match(stripped[1:].lstrip())
        if m and m.group(1) in CALLTYPES:
            ctype, title = m.group(1), m.group(2).strip()
            block = []
            j = i + 1
            while j < n and lines[j].lstrip().startswith(">"):
                inner = lines[j].lstrip()[1:]
                if inner.startswith(" "):
                    inner = inner[1:]
                block.append(inner)
                j += 1
            # The item's own id is the last block-id inside the callout; any
            # earlier ones are gap anchors.
            cid = ""
            for inner in block:
                mk = marker_of(inner)
                if mk:
                    cid = mk
            attrs = [f'callouttype="{ctype}"']
            if title and '"' not in title:
                attrs.append(f'callouttitle="{title}"')
            if cid:
                attrs.append(f'calloutid="{cid}"')
            out.append("::: {.callout-box " + " ".join(attrs) + "}")
            for inner in block:
                if marker_of(inner):
                    continue  # drop ^block-id marker lines
                out.append(norm(WIKI.sub(wiki_repl, inner)))
            out.append(":::")
            i = j
            continue
        # normal blockquote: keep as-is (after wiki/^id cleanup below)
        if marker_of(stripped[1:]):
            i += 1
            continue
        out.append(norm(WIKI.sub(wiki_repl, line)))
        i += 1
        continue

    if in_fence:
        out.append(line)
        i += 1
        continue

    if marker_of(stripped):
        i += 1
        continue  # drop ^block-id marker lines outside callouts
    out.append(norm(WIKI.sub(wiki_repl, line)))
    i += 1

with open(dst, "w", encoding="utf-8") as fh:
    fh.write("\n".join(out) + "\n")
print(f"preprocessed -> {dst}")
PY

# --- 2. Title-page metadata ------------------------------------------------
# Best effort: prefer the sibling manifest (chapter_title/course/subtitle),
# fall back to the chapter's first level-1 heading. Values are LaTeX-escaped
# outside $...$ math segments.
python3 - "$CHAPTER" "$OUT_STEM" "$DIR" "$META" "$SCRIPT_DIR" <<'PY'
import json
import os
import re
import sys

sys.path.insert(0, sys.argv[5])
import _nc_text

chapter_path, stem, outdir, dst = sys.argv[1:5]


def esc(s):
    # Normalize Unicode math / TeX delimiters first, then escape LaTeX specials
    # outside `$...$` so the title-page metadata is compile-safe too.
    s = _nc_text.normalize_latex_text(s)
    out, in_math = [], False
    for ch in s:
        if ch == "$":
            in_math = not in_math
            out.append(ch)
        elif in_math:
            out.append(ch)
        elif ch in "\\&%#_{}":
            out.append("\\" + ch)
        elif ch == "~":
            out.append("\\textasciitilde{}")
        elif ch == "^":
            out.append("\\textasciicircum{}")
        else:
            out.append(ch)
    return "".join(out)


title = ""
for line in open(chapter_path, encoding="utf-8"):
    m = re.match(r"^#\s+(.*\S)\s*$", line)
    if m:
        title = m.group(1).strip()
        break

course = ""
subtitle = ""
manifest = os.path.join(outdir, stem + ".manifest.json")
if os.path.isfile(manifest):
    try:
        data = json.load(open(manifest, encoding="utf-8"))
        title = (data.get("chapter_title") or title).strip() or title
        course = (data.get("course") or "").strip()
        subtitle = (data.get("subtitle") or "").strip()
    except (OSError, json.JSONDecodeError):
        pass

with open(dst, "w", encoding="utf-8") as fh:
    fh.write("\\renewcommand{\\ncNoteId}{%s}\n" % esc(stem))
    fh.write("\\renewcommand{\\ncCourse}{%s}\n" % esc(course))
    fh.write("\\renewcommand{\\ncTitle}{%s}\n" % esc(title))
    fh.write("\\renewcommand{\\ncSubtitle}{%s}\n" % esc(subtitle))
    fh.write("\\renewcommand{\\ncDate}{\\today}\n")
print(f"metadata -> {dst}")
PY

# --- 2.5. Title-page figure ------------------------------------------------
# The title page shows a figure drawn from this chapter's own exposition,
# chosen deterministically from the chapter stem (so a chapter's title page is
# stable across recompiles while different chapters differ), inlined where the
# template carries the %%NC_TITLE_FIGURE%% placeholder. Falls back to a generic
# motif only when the chapter has no fenced figures at all.
TITLEPAGE="$BUILD/$STEM.titlepage.tex"
python3 "$SCRIPT_DIR/pick_title_figure.py" "$PRE" "$OUT_STEM" > "$BUILD/$STEM.titlefig.tex"
python3 - "$SCRIPT_DIR/tex/titlepage.tex" "$BUILD/$STEM.titlefig.tex" "$TITLEPAGE" <<'PY'
import sys

template, figure, dst = sys.argv[1:4]
body = open(template, encoding="utf-8").read()
fig = open(figure, encoding="utf-8").read().strip("\n")
if "%%NC_TITLE_FIGURE%%" not in body:
    raise SystemExit("titlepage template is missing %%NC_TITLE_FIGURE%%")
open(dst, "w", encoding="utf-8").write(body.replace("%%NC_TITLE_FIGURE%%", fig))
print(f"title page -> {dst}")
PY

# --- 3. Markdown -> LaTeX ------------------------------------------------
# figstyle.tex must precede preamble.tex: it defines the palette and TikZ
# styles that the chapter styling and any inlined figure snippets rely on.
PANDOC_HEADERS=(--include-in-header "$SCRIPT_DIR/tex/figstyle.tex"
                --include-in-header "$SCRIPT_DIR/tex/preamble.tex")

# Figure artifacts (note-figure writes <id>.tex plus an optional image fallback
# <id>.pdf/.png in <chapter dir>/.build/<stem>-figures/). LaTeX-native snippets
# carry their own drawing; image-fallback snippets are \includegraphics calls,
# so copy the images next to the public .tex and point \graphicspath at them.
FIG_DIR="$DIR/.build/$OUT_STEM-figures"
if [[ -d "$FIG_DIR" ]]; then
  IMG_DEST="$TEX_DIR/$OUT_STEM.figures"
  if compgen -G "$FIG_DIR/*.pdf" >/dev/null || compgen -G "$FIG_DIR/*.png" >/dev/null; then
    mkdir -p "$IMG_DEST"
    for f in "$FIG_DIR"/*.pdf "$FIG_DIR"/*.png; do
      [[ -e "$f" ]] || continue
      case "$(basename "$f")" in
        *.render.png|*.qa.png) continue ;;
      esac
      cp "$f" "$IMG_DEST/"
    done
  fi
  FIGPATH="$BUILD/$STEM.figpath.tex"
  printf '\\graphicspath{{%s/}{%s/}}\n' "$IMG_DEST" "$FIG_DIR" > "$FIGPATH"
  PANDOC_HEADERS+=(--include-in-header "$FIGPATH")
fi

pandoc "$PRE" \
  --from markdown+smart \
  --to latex \
  --standalone \
  --top-level-division=chapter \
  --number-sections \
  --toc --toc-depth=2 \
  --lua-filter "$SCRIPT_DIR/md2tex.lua" \
  "${PANDOC_HEADERS[@]}" \
  --include-in-header "$META" \
  --include-before-body "$TITLEPAGE" \
  -V documentclass=report \
  -V classoption=11pt \
  -V geometry:a4paper \
  -V toc-title=Contents \
  -o "$TEX"

# --- 3.5 Colored hyperlinks ------------------------------------------------
# pandoc's template emits \hypersetup{hidelinks,...} in the preamble, and a
# later \hypersetup cannot re-enable colorlinks (hyperref has already consumed
# the boolean option). Rewrite that single option in place instead.
python3 - "$TEX" <<'PY'
import sys

path = sys.argv[1]
text = open(path, encoding="utf-8").read()
text = text.replace(
    "hidelinks,",
    "colorlinks=true,linkcolor=navy,citecolor=navy,urlcolor=teal,"
    "bookmarksnumbered=true,",
)
open(path, "w", encoding="utf-8").write(text)
print("colored hyperlinks -> ok")
PY

# --- 4. LaTeX -> PDF -------------------------------------------------------
set +e
latexmk -pdf -interaction=nonstopmode -halt-on-error \
  -outdir="$BUILD" "$TEX" >"$BUILD/$STEM.latexmk.out" 2>&1
LATEXMK_STATUS=$?
set -e

# Preserve the log next to the chapter regardless of outcome (note-pdf reads it).
if [[ -f "$BUILD/$STEM.log" ]]; then
  cp "$BUILD/$STEM.log" "$DIR/$OUT_STEM.log"
fi

if [[ $LATEXMK_STATUS -ne 0 ]]; then
  echo "ERROR: PDF compile failed (latexmk exit $LATEXMK_STATUS)." >&2
  echo "       Compiler log preserved at: $DIR/$OUT_STEM.log" >&2
  echo "       (build dir: $BUILD)" >&2
  exit 1
fi

PDF="$BUILD/$STEM.pdf"
if [[ ! -f "$PDF" ]]; then
  echo "ERROR: latexmk reported success but no PDF was produced." >&2
  exit 1
fi

mkdir -p "$PDF_DIR"
cp "$PDF" "$PDF_DIR/$OUT_STEM.pdf"
rm -f "$DIR/$OUT_STEM.log"

# Keep the standalone LaTeX source as a deliverable so the chapter can be
# recompiled from the .tex alone (preamble is inlined by pandoc).
mkdir -p "$TEX_DIR"
cp "$TEX" "$TEX_DIR/$OUT_STEM.tex"

# Scratch build files are intermediate; drop them now that pdf + tex + log
# are settled. Kept on failure above so note-pdf can inspect the build dir.
rm -rf "$BUILD"
rmdir "$DIR/.build" 2>/dev/null || true
echo "OK: compiled $PDF_DIR/$OUT_STEM.pdf"
echo "    tex kept at: $TEX_DIR/$OUT_STEM.tex"
