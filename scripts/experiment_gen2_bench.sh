#!/usr/bin/env bash
# EXPERIMENT — DO NOT MERGE. Gen II-L scaling benchmark (run sequentially, nothing else running).
#   experiment_gen2_bench.sh PYTHON OUT FIXTURE [FIXTURE...]
# For every fixture (a production SQLite copy with an open next slot):
#   reference slice (real engine over HTTP on a copy), one-time import (timed),
#   prototype phases A/B/C in separate processes (equivalence + timings), and
#   fresh-process cold opens (integrity only / + sporting fold), 2 repetitions.
set -euo pipefail
PY=$1; OUT=$2; shift 2
HERE=$(cd "$(dirname "$0")" && pwd)
for FX in "$@"; do
  name=$(basename "$FX" .sqlite)
  R=$OUT/$name
  mkdir -p "$R"
  echo "== $name $(date -u +%FT%TZ)"
  [ -f "$R/reference.json" ] || "$PY" "$HERE/experiment_gen2_slice.py" reference "$FX" "$R" --steps 1 > "$R/reference.log" 2>&1
  rm -f "$R/proto.g2" "$R/fresh.g2"
  "$PY" "$HERE/experiment_gen2_slice.py" import "$FX" "$R/proto.g2" ${FAST_IMPORT:+--fast} > "$R/import.json"
  cp "$R/proto.g2" "$R/fresh.g2"
  for phase in A B C; do
    "$PY" "$HERE/experiment_gen2_slice.py" phase "$R/proto.g2" "$R" $phase > "$R/phase-$phase.log" 2>&1
  done
  : > "$R/bench-open.jsonl"
  for rep in 1 2; do
    "$PY" "$HERE/experiment_gen2_slice.py" bench-open "$R/fresh.g2" >> "$R/bench-open.jsonl"
    "$PY" "$HERE/experiment_gen2_slice.py" bench-open "$R/fresh.g2" --semantic >> "$R/bench-open.jsonl"
  done
  echo "   done $(date -u +%FT%TZ)"
done
