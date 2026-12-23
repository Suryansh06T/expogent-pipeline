#!/usr/bin/env bash
#
# compile_cramsheet.sh -- compile an assembled per-subject Cramsheet .tex to PDF.
#
# Unlike compile_pdf.sh this step is pure LaTeX: the caller (build_cramsheet.py
# or build_practice.py) has already inlined a complete, standalone document, so
# this script just runs latexmk/pdflatex in a scratch build dir and copies the
# PDF out.
#
# Usage:
#   bash scripts/compile_cramsheet.sh <cramsheet.tex> [--pdf-dir DIR]
#                                     [--pdf-name NAME] [--tex-dir DIR]
#
# Writes <pdf-dir>/<pdf-name> (default <stem>.pdf beside the .tex) and keeps the
# .tex at <tex-dir>/<stem>.tex (default: next to the .tex). Scratch files live in
# <tex dir>/.build/<stem>/ and are removed on success. On failure the compiler
# log is preserved at <tex-dir>/<stem>.log and the script exits non-zero.

set -euo pipefail

TEX=""
PDF_DIR=""
PDF_NAME=""
TEX_DIR=""
while [[ $# -gt 0 ]]; do
  case "$1" in
    --pdf-dir)
      [[ $# -ge 2 ]] || { echo "ERROR: --pdf-dir needs a value" >&2; exit 2; }
      PDF_DIR="$2"; shift 2 ;;
    --pdf-name)
      [[ $# -ge 2 ]] || { echo "ERROR: --pdf-name needs a value" >&2; exit 2; }
      PDF_NAME="$2"; shift 2 ;;
    --tex-dir)
      [[ $# -ge 2 ]] || { echo "ERROR: --tex-dir needs a value" >&2; exit 2; }
      TEX_DIR="$2"; shift 2 ;;
    -*)
      echo "ERROR: unknown option: $1" >&2; exit 2 ;;
    *)
      if [[ -z "$TEX" ]]; then
        TEX="$1"
      else
        echo "ERROR: unexpected argument: $1" >&2; exit 2
      fi
      shift ;;
  esac
done

if [[ -z "$TEX" ]]; then
  echo "usage: bash scripts/compile_cramsheet.sh <cramsheet.tex> [--pdf-dir DIR] [--pdf-name NAME] [--tex-dir DIR]" >&2
  exit 2
fi

if [[ ! -f "$TEX" ]]; then
  echo "ERROR: cramsheet tex not found: $TEX" >&2
  exit 2
fi

TEX="$(realpath "$TEX")"
DIR="$(dirname "$TEX")"
STEM="$(basename "$TEX" .tex)"
PDF_DIR="${PDF_DIR:-$DIR}"
TEX_DIR="${TEX_DIR:-$DIR}"
PDF_NAME="${PDF_NAME:-$STEM.pdf}"

BUILD="$DIR/.build/$STEM"
mkdir -p "$BUILD"

# latexmk needs the source in the build dir; copy it in so scratch files never
# pollute the Exposition tree.
cp "$TEX" "$BUILD/$STEM.tex"

set +e
latexmk -pdf -interaction=nonstopmode -halt-on-error \
  -outdir="$BUILD" "$BUILD/$STEM.tex" >"$BUILD/$STEM.latexmk.out" 2>&1
LATEXMK_STATUS=$?
set -e

if [[ -f "$BUILD/$STEM.log" ]]; then
  cp "$BUILD/$STEM.log" "$TEX_DIR/$STEM.log"
fi

if [[ $LATEXMK_STATUS -ne 0 ]]; then
  echo "ERROR: Cramsheet compile failed (latexmk exit $LATEXMK_STATUS)." >&2
  echo "       Compiler log preserved at: $TEX_DIR/$STEM.log" >&2
  echo "       (build dir: $BUILD)" >&2
  exit 1
fi

PDF="$BUILD/$STEM.pdf"
if [[ ! -f "$PDF" ]]; then
  echo "ERROR: latexmk reported success but no PDF was produced." >&2
  exit 1
fi

mkdir -p "$PDF_DIR" "$TEX_DIR"
cp "$PDF" "$PDF_DIR/$PDF_NAME"
rm -f "$TEX_DIR/$STEM.log"

rm -rf "$BUILD"
rmdir "$DIR/.build" 2>/dev/null || true
echo "OK: compiled $PDF_DIR/$PDF_NAME"
echo "    tex kept at: $TEX_DIR/$STEM.tex"
