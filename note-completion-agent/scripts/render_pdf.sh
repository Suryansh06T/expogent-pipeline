#!/usr/bin/env bash
#
# render_pdf.sh -- rasterize a PDF to per-page PNGs for the multimodal ingest
# stage. Deterministic shell step, no LLM involved.
#
# Usage:
#   bash scripts/render_pdf.sh <pdf> <dest_dir> [dpi]  # render pages as PNGs
#   bash scripts/render_pdf.sh --clean <dest_dir>      # remove a render scratch dir
#
# Rendering uses pdftoppm; dpi defaults to 300, which suits scanned/handwritten
# pages (the ingest stage). Pass a lower value for stages that only need layout,
# e.g. visual QA at 150 DPI, to cut image-token cost. Output files are
# named page-0001.png, page-0002.png, ... in reading order. On success the
# FIRST line of stdout is "pages=N"; the remaining lines are the sorted image
# paths, one per line, so the orchestrator can hand the ingest subagent an
# exact list. A caller must stop if "pages=N" is missing or N is 0.
#
# The clean mode exists so the orchestrator can remove scratch renders with an
# allow-listed invocation instead of a broad `rm` permission.

set -euo pipefail

if [[ $# -lt 2 || $# -gt 3 ]]; then
  echo "usage: bash scripts/render_pdf.sh <pdf> <dest_dir> [dpi]" >&2
  echo "       bash scripts/render_pdf.sh --clean <dest_dir>" >&2
  exit 2
fi

if [[ "$1" == "--clean" ]]; then
  if [[ $# -ne 2 ]]; then
    echo "usage: bash scripts/render_pdf.sh --clean <dest_dir>" >&2
    exit 2
  fi
  DEST="$2"
  if [[ -z "$DEST" || "$DEST" == "/" || "$DEST" == "$HOME" ]]; then
    echo "ERROR: refusing to clean '$DEST'" >&2
    exit 2
  fi
  rm -rf "$DEST"
  exit 0
fi

PDF="$(realpath "$1")"
DEST="$2"
DPI="${3:-300}"

if [[ ! "$DPI" =~ ^[0-9]+$ || "$DPI" -le 0 ]]; then
  echo "ERROR: dpi must be a positive integer, got '$DPI'" >&2
  exit 2
fi

if [[ ! -f "$PDF" ]]; then
  echo "ERROR: pdf not found: $PDF" >&2
  exit 2
fi

if ! command -v pdftoppm >/dev/null 2>&1; then
  echo "ERROR: pdftoppm not found (install poppler-utils)" >&2
  exit 2
fi

mkdir -p "$DEST"
STEM="$(basename "$PDF" .pdf)"

# Content-hash render cache. Rasterizing the same PDF at the same DPI is pure
# and deterministic, so a resumed or retried run should copy the pages from a
# cache instead of paying for pdftoppm again. The key folds in the PDF bytes
# (sha256) and the DPI, so any change to either invalidates cleanly; the stem
# is included only so the cached filenames match the requested ones. Cache
# writes are best-effort: a read-only or missing cache never fails the render.
CACHE_ROOT="${EXPOGENT_RENDER_CACHE:-${XDG_CACHE_HOME:-$HOME/.cache}/expogent/render}"
CACHE_DIR=""
if command -v sha256sum >/dev/null 2>&1; then
  PDF_HASH="$(sha256sum "$PDF" | cut -d' ' -f1)"
  CACHE_DIR="$CACHE_ROOT/${PDF_HASH}-${DPI}-${STEM}"
fi

if [[ -n "$CACHE_DIR" ]] && compgen -G "$CACHE_DIR/${STEM}-page-*.png" >/dev/null 2>&1; then
  cp "$CACHE_DIR"/${STEM}-page-*.png "$DEST"/
else
  # pdftoppm: -png output, requested DPI (default 300), zero-padded 4-digit page
  # numbers.
  pdftoppm -png -r "$DPI" "$PDF" "$DEST/${STEM}-page"
  # Populate the cache from this render (best-effort).
  if [[ -n "$CACHE_DIR" ]] && compgen -G "$DEST/${STEM}-page-*.png" >/dev/null 2>&1; then
    mkdir -p "$CACHE_DIR"
    cp "$DEST"/${STEM}-page-*.png "$CACHE_DIR"/ 2>/dev/null || true
  fi
fi

shopt -s nullglob
imgs=("$DEST"/${STEM}-page-*.png)
if [[ ${#imgs[@]} -eq 0 ]]; then
  echo "ERROR: pdftoppm produced no images (empty or corrupt pdf?)" >&2
  exit 1
fi

# Page-number order, not lexicographic (page-10 would otherwise precede
# page-2). The printed list is the reading order the ingest stage must use.
readarray -t ORDERED < <(printf '%s\n' "${imgs[@]}" | sort -V)

echo "pages=${#ORDERED[@]}"
printf '%s\n' "${ORDERED[@]}"
