#!/usr/bin/env bash
# SPDX-License-Identifier: Apache-2.0
# GEMINI.md -> OMP bundle -> GEMINI.md (byte diff) -> OMP bundle (record diff).
#   scripts/roundtrip.sh [GEMINI.md]      default: examples/GEMINI.md
# Re-runs itself in Docker as the calling user, offline; writes only under out/.
set -euo pipefail
if [ ! -f /.dockerenv ]; then
  here="$(cd "$(dirname "$0")/.." && pwd)"
  mkdir -p "$here/out/home"
  args=() mounts=()
  if [ $# -gt 0 ]; then mounts=(-v "$(realpath "$1")":/in/GEMINI.md:ro); args=(/in/GEMINI.md); fi
  exec docker run --rm --network none --user "$(id -u):$(id -g)" -e HOME=/w/out/home \
    -e PYTHONDONTWRITEBYTECODE=1 -v "$here":/w:ro -v "$here/out":/w/out "${mounts[@]}" -w /w \
    "${IMAGE:-python:3.12-slim}" bash scripts/roundtrip.sh "${args[@]}"
fi
SRC="${1:-examples/GEMINI.md}"
OUT=out/roundtrip
omp() { PYTHONPATH=src python -m gemini_cli_adapter "$@"; }
rm -rf "$OUT" && mkdir -p "$OUT/src" && cp -p "$SRC" "$OUT/src/GEMINI.md"
fails=0
check() { if "${@:2}" >"$OUT/check.log" 2>&1; then echo "PASS  $1"; else echo "FAIL  $1"; cat "$OUT/check.log"; fails=$((fails + 1)); fi; }

omp export "$OUT/src/GEMINI.md" "$OUT/a"
omp import "$OUT/a" "$OUT/b/GEMINI.md"
check "GEMINI.md byte-identical after export + import" cmp "$SRC" "$OUT/b/GEMINI.md"
omp export "$OUT/b/GEMINI.md" "$OUT/c"
check "memories.jsonl identical after re-export" cmp "$OUT/a/memories.jsonl" "$OUT/c/memories.jsonl"
[ "$fails" -eq 0 ] && echo "RESULT: PASS  ($(wc -l < "$OUT/a/memories.jsonl") memories)" || { echo "RESULT: FAIL"; exit 1; }
