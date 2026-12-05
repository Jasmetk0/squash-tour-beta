#!/usr/bin/env bash
# [EXPERIMENT · DO NOT MERGE · PR #1991] Sequential A/B/B/A matrix, one new process per attempt.
# Usage: experiment_ab_matrix.sh PYTHON A_WORKTREE OUT_DIR FIXTURE_DIR
#   A = pinned base checkout (EXPERIMENT_CHECKOUT, PYTHONPATH, cwd = A worktree), no flags.
#   S = this checkout with BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1.
#   T = this checkout with BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=trust-diagnostic (attribution only).
#   H = this checkout with BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=1 (proof-based sharing).
#   X = this checkout with frozen history models + proof-based sharing + structural copy (F+H+S).
#   Y = X + content-addressed interned deep-immutable history (BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY=1).
# Optional 5th argument: arm of the B side (default "S"), e.g. "X"; or a whole
# space separated sequence such as "A X Y Y X A" (run in that order, per depth).
# Environment: DEPTHS (fixture names, default "p32c4 p32c1"), SAVE_ARGS (e.g. "--step auto"),
# SKIP_INSPECT=1 (Save probes only).
set -euo pipefail
PY=$1; AWT=$2; OUT=$3; FX=$4; B_ARM=${5:-S}
B=$(cd "$(dirname "$0")/.." && pwd)
HARNESS="$B/scripts/experiment_incremental_history.py"
mkdir -p "$OUT"

run() {  # arm label subcommand args...
  local arm=$1 label=$2; shift 2
  local root="$OUT/$label"
  case $arm in
    A) (cd "$AWT" && env -u BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY -u BETA_ENGINE_EXPERIMENT_SHARED_HISTORY -u BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY \
          -u BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY EXPERIMENT_CHECKOUT="$AWT" PYTHONPATH="$AWT/src" "$PY" "$HARNESS" "$@" --root "$root" --label "$label") ;;
    S) (cd "$B" && BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1 "$PY" "$HARNESS" "$@" --root "$root" --label "$label") ;;
    T) (cd "$B" && BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=trust-diagnostic "$PY" "$HARNESS" "$@" --root "$root" --label "$label") ;;
    H) (cd "$B" && BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=1 "$PY" "$HARNESS" "$@" --root "$root" --label "$label") ;;
    X) (cd "$B" && BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY=1 BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=1 \
          BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1 "$PY" "$HARNESS" "$@" --root "$root" --label "$label") ;;
    Y) (cd "$B" && BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY=1 BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=1 \
          BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1 BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY=1 \
          "$PY" "$HARNESS" "$@" --root "$root" --label "$label") ;;
  esac > "$root.log" 2>&1 || echo "FAILED $label" | tee -a "$OUT/failures.txt"
  echo "done $label"
}

case "$B_ARM" in *" "*) SEQ=$B_ARM ;; *) SEQ="A $B_ARM $B_ARM A" ;; esac
for depth in ${DEPTHS:-p32c4 p32c1}; do
  i=0
  for arm in $SEQ; do
    i=$((i+1)); run $arm "save-$depth-$i-$arm" save --input "$FX/$depth-v2.sqlite" ${SAVE_ARGS:-}
  done
  [ "${SKIP_INSPECT:-}" = 1 ] && continue
  i=0
  for arm in $SEQ; do
    i=$((i+1)); run $arm "inspect-$depth-$i-$arm" inspect --input "$FX/$depth-v2.sqlite"
  done
done
if [ "$B_ARM" = S ]; then
  run T "save-p32c4-5-T" save --input "$FX/p32c4-v2.sqlite"
  run H "save-p32c4-6-H" save --input "$FX/p32c4-v2.sqlite"
fi
