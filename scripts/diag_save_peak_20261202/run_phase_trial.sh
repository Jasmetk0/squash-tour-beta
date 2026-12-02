#!/usr/bin/env bash
# One guarded real HTTP/SQLite states trial with Save phase marks.
# Usage: run_phase_trial.sh ENGINE_DIR EXPECTED_HEAD WEEK OUT_DIR LABEL [CANDIDATE_PATCH]
# The engine checkout must be clean on entry; it is restored on exit.
set -euo pipefail
ENGINE=$(realpath "$1"); EXPECTED_HEAD=$2; WEEK=$3; OUT=$(realpath -m "$4"); LABEL=$5; CANDIDATE=${6:-}
HERE=$(dirname "$(realpath "$0")")
S=$(dirname "$HERE")
PY=${TRIAL_PYTHON:-$S/venv/bin/python}
SNAP=${SNAP_DIR:-$S/snap}
HARNESS=${HARNESS_FILE:-$S/harness/profile_native_tour_inspection.py}
RUNS=${RUNS_DIR:-$S/runs}
mkdir -p "$RUNS"
export BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 PYTHONUNBUFFERED=1
export MEMORY_PROFILE_MODE=lifetime
mkdir -p "$OUT"
exec 9>"$RUNS/.trial.lock"
flock -n 9 || { echo "another trial is running"; exit 3; }
test "$(git -C "$ENGINE" rev-parse HEAD)" = "$EXPECTED_HEAD"
git -C "$ENGINE" diff --quiet && git -C "$ENGINE" diff --cached --quiet
test -z "$(git -C "$ENGINE" status --porcelain --untracked-files=no)"
case $WEEK in
  09) SHA=917941ef571783d971cb67fe87c742d123364bde3181b9bbfd55469aa7ad5977;;
  12) SHA=08442ef033da0df1571c80a35f32f145460fea03cfddcfa74f851d17c4dde9ee;;
  15) SHA=3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304;;
  *) echo "unknown week"; exit 2;;
esac
DB=$SNAP/after-W$WEEK.sqlite
echo "$SHA  $DB" | sha256sum -c --quiet
cleanup() {
  git -C "$ENGINE" checkout -q -- src
  rm -f "$ENGINE"/scripts/{save_phase_probe.py,profile_memory_lifetime.py,run_guarded_memory_profile.py,diagnose_tour_inspect_origin_ab.py,profile_native_tour_inspection.py}
  git -C "$ENGINE" checkout -q -- scripts 2>/dev/null || true
}
trap cleanup EXIT
if [[ -n "$CANDIDATE" ]]; then
  git -C "$ENGINE" apply --check "$CANDIDATE"
  git -C "$ENGINE" apply "$CANDIDATE"
fi
git -C "$ENGINE" diff -- src > "$OUT/$LABEL-candidate.patch"
"$PY" "$HERE/patch_save_phases.py" "$ENGINE"
git -C "$ENGINE" diff -- src > "$OUT/$LABEL-instrumented.patch"
cp "$HERE/save_phase_probe.py" "$HERE/profile_memory_lifetime.py" "$HERE/run_guarded_memory_profile.py" "$HERE/diagnose_tour_inspect_origin_ab.py" "$ENGINE/scripts/"
"$PY" "$ENGINE/scripts/diagnose_tour_inspect_origin_ab.py" patch "$HARNESS" "$ENGINE/scripts/profile_native_tour_inspection.py"
"$PY" "$HERE/patch_harness_states.py" "$ENGINE/scripts/profile_native_tour_inspection.py"
{ git -C "$ENGINE" rev-parse HEAD HEAD:src; "$PY" --version; uname -a; nproc; free -b; } > "$OUT/$LABEL-host.txt"
ROOT=$(mktemp -d "$RUNS/$LABEL.XXXX")
rmdir "$ROOT"
set +e
(cd "$ENGINE" && PYTHONPATH=src:.:scripts "$PY" scripts/run_guarded_memory_profile.py \
    --out "$OUT/$LABEL-samples.jsonl" --limit-mib ${LIMIT_MIB:-12288} --seconds ${WALL_SECONDS:-900} -- \
    "$PY" scripts/profile_memory_lifetime.py --input "$DB" --sha256 "$SHA" \
    --root "$ROOT" --out "$OUT/$LABEL-result.json" --scenario states --mode timing) > "$OUT/$LABEL.log" 2>&1
rc=$?
set -e
echo "$LABEL rc=$rc root=$ROOT" | tee -a "$OUT/trial-status.txt"
echo "$SHA  $DB" | sha256sum -c --quiet
exit $rc
