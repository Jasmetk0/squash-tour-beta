#!/usr/bin/env bash
# [EXPERIMENT · DO NOT MERGE · PR #1991] Sequential A/B/B/A matrix, one new process per attempt.
# Usage: experiment_ab_matrix.sh PYTHON A_WORKTREE OUT_DIR FIXTURE_DIR
#   A = pinned base checkout (EXPERIMENT_CHECKOUT, PYTHONPATH, cwd = A worktree), no flags.
#   S = this checkout with BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1.
#   T = this checkout with BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=trust-diagnostic (attribution only).
#   H = this checkout with BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=1 (proof-based sharing).
set -euo pipefail
PY=$1; AWT=$2; OUT=$3; FX=$4
B=$(cd "$(dirname "$0")/.." && pwd)
HARNESS="$B/scripts/experiment_incremental_history.py"
mkdir -p "$OUT"

run() {  # arm label subcommand args...
  local arm=$1 label=$2; shift 2
  local root="$OUT/$label"
  case $arm in
    A) (cd "$AWT" && env -u BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY -u BETA_ENGINE_EXPERIMENT_SHARED_HISTORY \
          EXPERIMENT_CHECKOUT="$AWT" PYTHONPATH="$AWT/src" "$PY" "$HARNESS" "$@" --root "$root" --label "$label") ;;
    S) (cd "$B" && BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1 "$PY" "$HARNESS" "$@" --root "$root" --label "$label") ;;
    T) (cd "$B" && BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=trust-diagnostic "$PY" "$HARNESS" "$@" --root "$root" --label "$label") ;;
    H) (cd "$B" && BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=1 "$PY" "$HARNESS" "$@" --root "$root" --label "$label") ;;
  esac > "$root.log" 2>&1 || echo "FAILED $label" | tee -a "$OUT/failures.txt"
  echo "done $label"
}

for depth in p32c4 p32c1; do
  i=0
  for arm in A S S A; do
    i=$((i+1)); run $arm "save-$depth-$i-$arm" save --input "$FX/$depth-v2.sqlite"
  done
  i=0
  for arm in A S S A; do
    i=$((i+1)); run $arm "inspect-$depth-$i-$arm" inspect --input "$FX/$depth-v2.sqlite"
  done
done
run T "save-p32c4-5-T" save --input "$FX/p32c4-v2.sqlite"
run H "save-p32c4-6-H" save --input "$FX/p32c4-v2.sqlite"
