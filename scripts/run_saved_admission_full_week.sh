#!/usr/bin/env bash
# Diagnostic only. Invoked from the shared checkout root with pinned engine A/B.
set -euo pipefail
mkdir -p "$RUNNER_TEMP/admission-evidence"
SCENARIO=states
TRIAL_LIMIT=22m
case "${1:?case required}" in
  regression)
    cd engine-b
    python -m pip install --only-binary=:all: --require-hashes -r .github/requirements/fast-ci-linux.lock.txt
    export PYTHONPATH=src:.
    python -m pytest -q tests/infrastructure/test_saved_checkpoint_admission_bound.py tests/infrastructure/test_native_fork_source_projection.py tests/infrastructure/test_calendar_global_part_decoding.py tests/infrastructure/test_calendar_checkpoint_decoded_body.py tests/infrastructure/test_committed_global_source_oversize.py tests/infrastructure/test_cold_tour_read_reuse.py tests/infrastructure/test_saved_v2_text_digest_reuse.py 2>&1 | tee "$RUNNER_TEMP/admission-evidence/unit.log"
    python -m pytest -q tests/api/test_saved_checkpoint_admission_bound.py tests/api/test_calendar_tour_inspection_decode.py tests/api/test_tour_compact_played_origin.py tests/api/test_tour_execute_saved_source_reuse.py tests/api/test_save_committed_oversize_text.py tests/api/test_saved_revision_history_api.py 2>&1 | tee "$RUNNER_TEMP/admission-evidence/http.log"
    exit 0
    ;;
  w09-screen) WEEK=09; MODE=timing; ORDER=AB ;;
  w15-screen) WEEK=15; MODE=timing; ORDER=BA ;;
  w12-repeat) WEEK=12; MODE=timing; ORDER=ABBA ;;
  w15-repeat) WEEK=15; MODE=timing; ORDER=ABBAABBAAB ;;
  w15-attribution) WEEK=15; MODE=phases; ORDER=BA ;;
  w13-full) WEEK=12; MODE=timing; ORDER=AB; SCENARIO=week; TRIAL_LIMIT=80m ;;
  w16-full) WEEK=15; MODE=timing; ORDER=BA; SCENARIO=week; TRIAL_LIMIT=100m ;;
  *) exit 2 ;;
esac
export WEEK MODE
export BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2
export BETA_ENGINE_MATCH_WORKERS=0
export PYTHONHASHSEED=0
export PYTHONUNBUFFERED=1
        set -euo pipefail
mkdir -p "$RUNNER_TEMP/admission-evidence"
cmp engine-a/.github/requirements/fast-ci-linux.lock.txt engine-b/.github/requirements/fast-ci-linux.lock.txt
python -m pip install --only-binary=:all: --require-hashes -r engine-a/.github/requirements/fast-ci-linux.lock.txt
python -m pip freeze --all > "$RUNNER_TEMP/admission-evidence/dependencies.txt"
test "$(git -C engine-a rev-parse HEAD)" = af3762cbaded50fc8b3422394d4f7a639365ecfa
test "$(git -C engine-b rev-parse HEAD)" = ce67f17cc2873dfd94d324f96d989d5f97472ec8
git -C engine-a rev-parse HEAD HEAD:src > "$RUNNER_TEMP/admission-evidence/engine-a.txt"
git -C engine-b rev-parse HEAD HEAD:src > "$RUNNER_TEMP/admission-evidence/engine-b.txt"
lscpu > "$RUNNER_TEMP/admission-evidence/cpu.txt"
free -b > "$RUNNER_TEMP/admission-evidence/memory.txt"

        set -euo pipefail
gh api repos/"$GITHUB_REPOSITORY"/actions/artifacts/15245414522/zip > "$RUNNER_TEMP/snapshots.zip"
echo '00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60  '"$RUNNER_TEMP/snapshots.zip" | sha256sum -c
mkdir "$RUNNER_TEMP/snapshots"
unzip -q "$RUNNER_TEMP/snapshots.zip" -d "$RUNNER_TEMP/snapshots"
python - <<'PY'
import hashlib, json, os, re, sqlite3
from pathlib import Path
root = Path(os.environ["RUNNER_TEMP"])
manifest, = (root / "snapshots").rglob("manifest.jsonl")
rows = [json.loads(line) for line in manifest.read_text().splitlines() if line.strip()]
evidence = root / "admission-evidence"
verified = {}
for week in (int(os.environ["WEEK"]),):
    filename = f"after-W{week:02d}.sqlite"
    row, = [r for r in rows if r.get("completed_week") == week and r.get("database") == filename and r.get("status") == "ok"]
    db = manifest.parent / filename
    expected = row["sha256"]
    assert re.fullmatch(r"[a-f0-9]{64}", expected)
    with db.open("rb") as f:
        assert hashlib.file_digest(f, "sha256").hexdigest() == expected
    assert db.stat().st_size == row["size_bytes"]
    with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as c:
        assert c.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        head, = c.execute("SELECT saved_head_revision_id FROM run_branches WHERE run_id='run' AND branch_id='branch'").fetchone()
        assert head == row["saved_head_revision_id"]
    verified[f"{week:02d}"] = {"path": str(db.resolve()), "sha256": expected, "manifest": row}
(evidence / "verified-inputs.json").write_text(json.dumps(verified, indent=2))
print(json.dumps(verified, indent=2))
PY

        set -euo pipefail
for engine in engine-a engine-b; do
  cp diag/scripts/{diagnose_tour_inspect_origin_ab.py,diagnose_cold_tour_inspect.py,profile_saved_admission_candidate.py} "$engine/scripts/"
done
for engine in engine-a engine-b; do
  python engine-b/scripts/diagnose_tour_inspect_origin_ab.py patch harness/scripts/profile_native_tour_inspection.py "$engine/scripts/profile_native_tour_inspection.py"
  git -C "$engine" diff --exit-code -- src tests
done
cmp engine-a/scripts/profile_native_tour_inspection.py engine-b/scripts/profile_native_tour_inspection.py
cmp engine-a/scripts/diagnose_tour_inspect_origin_ab.py engine-b/scripts/diagnose_tour_inspect_origin_ab.py
sha256sum engine-a/scripts/profile_native_tour_inspection.py engine-a/scripts/diagnose_tour_inspect_origin_ab.py > "$RUNNER_TEMP/admission-evidence/harness-sha256.txt"

        set -euo pipefail
evidence="$RUNNER_TEMP/admission-evidence"
db=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["path"])' "$evidence/verified-inputs.json" "$WEEK")
sha=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["sha256"])' "$evidence/verified-inputs.json" "$WEEK")
status=0
for ((i=0; i<${#ORDER}; i++)); do
  variant="${ORDER:i:1}"
  label="$((i+1))-$variant"
  engine="engine-${variant,,}"
  root="$RUNNER_TEMP/inspect-$label"
  echo "TRIAL $label W$WEEK $MODE"
  driver=scripts/profile_native_tour_inspection.py
  if [[ "$MODE" == phases ]]; then driver=scripts/profile_saved_admission_candidate.py; fi
  set +e
  (cd "$engine" && PYTHONPATH=src:.:scripts WARM_INSPECT_MODE="$MODE" timeout --kill-after=20s "$TRIAL_LIMIT" python "$driver" --input "$db" --sha256 "$sha" --root "$root" --out "$evidence/$label.json" --scenario "$SCENARIO" --mode timing) 2>&1 | tee "$evidence/$label.log"
  rc=${PIPESTATUS[0]}
  set -e
  printf '%s %s\n' "$label" "$rc" >> "$evidence/trial-status.txt"
  rm -rf -- "$root"
  if [ "$rc" -ne 0 ]; then status=1; fi
done
echo "$sha  $db" | sha256sum -c
python engine-b/scripts/diagnose_tour_inspect_origin_ab.py compare "$evidence" "$ORDER" || status=1
exit "$status"
