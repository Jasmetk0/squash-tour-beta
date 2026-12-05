#!/usr/bin/env bash
# [EXPERIMENT · DO NOT MERGE · PR #1991] End-to-end A/S/S/A: complete produced Run + Full Simulation.
# Usage: experiment_e2e_matrix.sh PYTHON A_WORKTREE OUT_DIR FULL_SIMULATION_INPUT_DIR CYCLES [B_ARM]
#   B_ARM S (default) = structural copy; X = frozen history + proof-based sharing + structural copy;
#   Y = X + interned deep-immutable history. A B_ARM with spaces is the whole sequence ("A X Y Y X A").
set -euo pipefail
PY=$1; AWT=$2; OUT=$3; FSIN=$4; CYCLES=${5:-1}; B_ARM=${6:-S}
B=$(cd "$(dirname "$0")/.." && pwd)
mkdir -p "$OUT"
case "$B_ARM" in *" "*) SEQ=$B_ARM ;; *) SEQ="A $B_ARM $B_ARM A" ;; esac
i=0
for arm in $SEQ; do
  i=$((i+1))
  if [ $arm = A ]; then
    dir=$AWT; envs=(env -u BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY -u BETA_ENGINE_EXPERIMENT_SHARED_HISTORY
                    -u BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY -u BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY
                    EXPERIMENT_CHECKOUT="$AWT" PYTHONPATH="$AWT/src")
  elif [ $arm = X ]; then
    dir=$B; envs=(env BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1 BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=1
                  BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY=1)
  elif [ $arm = Y ]; then
    dir=$B; envs=(env BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1 BETA_ENGINE_EXPERIMENT_SHARED_HISTORY=1
                  BETA_ENGINE_EXPERIMENT_FROZEN_HISTORY=1 BETA_ENGINE_EXPERIMENT_INTERNED_HISTORY=1)
  else
    dir=$B; envs=(env BETA_ENGINE_EXPERIMENT_STRUCTURAL_COPY=1)
  fi
  # 1. Complete produced Run (ready + every slot/confirm/transition + growth cycles, each explicitly Saved).
  (cd "$dir" && "${envs[@]}" "$PY" "$B/scripts/experiment_incremental_history.py" build \
      --output "$OUT/build-c$CYCLES-$i-$arm.sqlite" --population 32 --weeks 1 --cycles "$CYCLES") \
      > "$OUT/build-c$CYCLES-$i-$arm.log" 2>&1 || echo "FAILED build $i $arm" | tee -a "$OUT/failures.txt"
  echo "done build $i $arm"
  # 2. Short Full Simulation over Task Center from the identical prepared 32-player input.
  (cd "$dir" && "${envs[@]}" "$PY" "$dir/scripts/profile_native_full_simulation_step.py" \
      --root "$OUT/fs-$i-$arm" --clock global --input "$FSIN" --label "fs-$i-$arm") \
      > "$OUT/fs-$i-$arm.log" 2>&1 || echo "FAILED fs $i $arm" | tee -a "$OUT/failures.txt"
  echo "done fs $i $arm"
done
