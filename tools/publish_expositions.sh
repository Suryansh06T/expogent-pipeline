#!/usr/bin/env bash
# Mirror the finished Exposition PDFs to the shared Google Drive folders.
#
# One-way sync of two trees:
#   <root>/Exposition/      ->  att@drive:Expositions
#   <root>/Vam/Exposition/  ->  att@drive:VamExpositions
# The local trees are only ever read. Nothing flows cloud -> PC: a file deleted
# in Drive is simply re-uploaded on the next run. Local deletions/renames are
# mirrored to the Drive trash. Safe to run from a timer and by hand at the
# same time (flock).
#
# Override either destination with EXPOSITIONS_REMOTE / VAM_EXPOSITIONS_REMOTE,
# e.g.
#   VAM_EXPOSITIONS_REMOTE="att@drive:VamExpositions-Test" tools/publish_expositions.sh

set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
REMOTE="${EXPOSITIONS_REMOTE:-att@drive:Expositions}"
VAM_REMOTE="${VAM_EXPOSITIONS_REMOTE:-att@drive:VamExpositions}"
LOG="$ROOT/Output/.publish.log"
LOCK="$ROOT/Output/.publish.lock"

if [[ ! -d "$ROOT/Exposition" ]]; then
  echo "publish: no Exposition directory at $ROOT/Exposition" >&2
  exit 1
fi

mkdir -p "$ROOT/Output"

# Keep the log bounded (roughly a year of hourly runs).
if [[ -f "$LOG" && "$(stat -c%s "$LOG")" -gt 5000000 ]]; then
  mv -f "$LOG" "$LOG.1"
fi

# rclone itself logs at NOTICE, so a clean run would leave no trace at all.
# Every run therefore stamps a timestamped start/outcome line into the log, so
# that the file cannot be confused with a stale one.
log_line() {
  printf '%s publish: %s\n' "$(date -u '+%Y-%m-%dT%H:%M:%SZ')" "$*" >>"$LOG"
}

trap 'log_line "FAILED (exit $?)"' ERR

exec 9>"$LOCK"
if ! flock -n 9; then
  echo "publish: another run is still going, skipping" >&2
  exit 0
fi

log_line "start"

publish() {
  local src="$1" remote="$2"
  if [[ ! -d "$src" ]]; then
    echo "publish: no directory at $src, skipping" >&2
    log_line "skip: no directory at $src"
    return 0
  fi

  rclone sync "$src/" "$remote" \
    --include "*.pdf" \
    --delete-after \
    --transfers 8 \
    --checkers 8 \
    --log-file "$LOG" \
    --log-level NOTICE

  local n
  n=$(find "$src" -name '*.pdf' | wc -l)
  echo "publish: synced $n PDFs to $remote"
  log_line "synced $n PDFs from ${src#"$ROOT"/} to $remote"
}

publish "$ROOT/Exposition" "$REMOTE"
publish "$ROOT/Vam/Exposition" "$VAM_REMOTE"

log_line "done"
