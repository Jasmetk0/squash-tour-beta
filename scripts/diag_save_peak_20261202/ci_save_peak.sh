#!/usr/bin/env bash
# CI wrapper: one guarded case of the Save phase A/B on a single runner.
# Usage (from the workspace holding engine/, harness/ and diag/): ci_save_peak.sh CASE
set -euo pipefail
CASE=$1
D=$(dirname "$(realpath "$0")")
T=$RUNNER_TEMP
BASE=be945627247998984b065050d9f473dd9bd172cd
test "$(git -C engine rev-parse HEAD)" = "$BASE"
test "$(git -C harness rev-parse HEAD)" = c1513a52ab725c67764ca693c4e262efd7612253
python -m venv "$T/venv"
"$T/venv/bin/python" -m pip install -q --only-binary=:all: --require-hashes -r engine/.github/requirements/fast-ci-linux.lock.txt
gh api "repos/$GITHUB_REPOSITORY/actions/artifacts/15245414522/zip" > "$T/snapshots.zip"
echo "00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60  $T/snapshots.zip" | sha256sum -c
mkdir -p "$T/snap" && unzip -q "$T/snapshots.zip" -d "$T/snap"
export TRIAL_PYTHON="$T/venv/bin/python" SNAP_DIR="$T/snap" RUNS_DIR="$T/runs"
export HARNESS_FILE="$PWD/harness/scripts/profile_native_tour_inspection.py"
EV="$T/evidence/$CASE"
mkdir -p "$EV"
case $CASE in
  w09) WEEK=09; ARMS="A1 B1 B2 A2";;
  w12) WEEK=12; ARMS="A1 B1";;
  w15-sporting) WEEK=15; ARMS="A1 B1"; export SAVE_SCENARIO=sporting HTTP_TIMEOUT_S=1800 REPORT_OVER_120S=1 WALL_SECONDS=4200;;
  *) echo "unknown case $CASE"; exit 2;;
esac
{ lscpu; free -b; "$TRIAL_PYTHON" -m pip freeze --all; } > "$EV/host.txt"
for arm in $ARMS; do
  if [[ $arm == B* ]]; then
    bash "$D/run_phase_trial.sh" engine "$BASE" "$WEEK" "$EV" "$arm" "$D/candidate.patch"
  else
    bash "$D/run_phase_trial.sh" engine "$BASE" "$WEEK" "$EV" "$arm"
  fi
done
git -C engine diff --exit-code
refs=(); for arm in $ARMS; do refs+=("$EV:$arm"); done
"$TRIAL_PYTHON" "$D/compare_trials.py" "${refs[@]}" | tee "$EV/comparison.txt"
"$TRIAL_PYTHON" "$D/ab_table.py" "$EV" $ARMS | tee "$EV/ab-table.md"
for arm in $ARMS; do "$TRIAL_PYTHON" "$D/phase_timeline.py" "$EV/$arm.log" "$EV/$arm-samples.jsonl" > "$EV/$arm-timeline.txt"; done
