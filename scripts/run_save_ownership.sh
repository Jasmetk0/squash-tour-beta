#!/usr/bin/env bash
# Read-only diagnostic scripts, pinned combined tree; never simulate whole week.
set -euo pipefail
export BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 PYTHONUNBUFFERED=1
case "${1:?case}" in
  ownership) weeks="09"; export MEMORY_PROFILE_MODE=lifetime; seconds=900 ;;
  *) exit 2 ;;
esac
export EVIDENCE="$RUNNER_TEMP/memory-evidence"
mkdir -p "$EVIDENCE" "$RUNNER_TEMP/snapshots"
test "$(git -C engine rev-parse HEAD)" = e4d0953b59bb2a8d19906e874213ee92049189df
test "$(git -C engine rev-parse HEAD:src)" = 367bddc04f2e372e64653abf957a9c5e4617f2d3
python -m pip install --only-binary=:all: --require-hashes -r engine/.github/requirements/fast-ci-linux.lock.txt
python -m pip freeze --all > "$EVIDENCE/dependencies.txt"
git -C engine rev-parse HEAD HEAD:src > "$EVIDENCE/engine.txt"
lscpu > "$EVIDENCE/cpu.txt"
free -b > "$EVIDENCE/memory.txt"
cp diag/scripts/{diagnose_tour_inspect_origin_ab.py,profile_memory_lifetime.py,run_guarded_memory_profile.py,diagnose_save_ownership.py} engine/scripts/
python engine/scripts/diagnose_tour_inspect_origin_ab.py patch harness/scripts/profile_native_tour_inspection.py engine/scripts/profile_native_tour_inspection.py
python - <<'PY'
from pathlib import Path
p=Path("engine/scripts/profile_native_tour_inspection.py")
s=p.read_text()
old='            repeat = tour.inspect("repeat-unchanged")\n            assert normalized_view_digest(first) == normalized_view_digest(repeat)'
assert s.count(old)==1
s=s.replace(old,'''            for i in range(1):
                repeat = tour.inspect("repeat-unchanged-" + str(i+1))
                assert normalized_view_digest(first) == normalized_view_digest(repeat)''')
# Keep baseline harness command, dirty reads, Save, and final restart. Child
# uses the same diagnostic boundary observer; no extra retained response list.
old='[sys.executable, __file__, "--root", str(args.root), "--restart-child"'
assert s.count(old)==1
s=s.replace(old,'[sys.executable, str(Path(__file__).with_name("profile_memory_lifetime.py")), "--root", str(args.root), "--restart-child"')
s=s.replace("for i in range(3):\n                repeated = tour.inspect", "for i in range(1):\n                repeated = tour.inspect")
compile(s,str(p),"exec")
p.write_text(s)
PY
python -m py_compile engine/scripts/{profile_memory_lifetime.py,run_guarded_memory_profile.py,profile_native_tour_inspection.py,diagnose_save_ownership.py}
python engine/scripts/diagnose_save_ownership.py engine/src/beta_engine/infrastructure/db/repositories.py | tee "$EVIDENCE/static-last-use.log"
git -C engine diff -- src > "$EVIDENCE/observer-only.patch"
sha256sum engine/scripts/{profile_memory_lifetime.py,run_guarded_memory_profile.py,profile_native_tour_inspection.py,diagnose_tour_inspect_origin_ab.py,diagnose_save_ownership.py} > "$EVIDENCE/diagnostic-sha256.txt"
gh api repos/"$GITHUB_REPOSITORY"/actions/artifacts/15245414522/zip > "$RUNNER_TEMP/snapshots.zip"
echo '00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60  '"$RUNNER_TEMP/snapshots.zip" | sha256sum -c
unzip -q "$RUNNER_TEMP/snapshots.zip" -d "$RUNNER_TEMP/snapshots"
python - <<'PY'
import os,json,hashlib,sqlite3
from pathlib import Path
root=Path(os.environ["RUNNER_TEMP"])/"snapshots"
manifest,=root.rglob("manifest.jsonl")
rows=list(map(json.loads,manifest.read_text().splitlines()))
expected={9:"917941ef571783d971cb67fe87c742d123364bde3181b9bbfd55469aa7ad5977",12:"08442ef033da0df1571c80a35f32f145460fea03cfddcfa74f851d17c4dde9ee",15:"3f443dd390dab3a97891f04929cbca2e402efdf444f0e5a66cd4d7584593a304"}
out={}
for week,sha in expected.items():
    name=f"after-W{week:02d}.sqlite"
    row,=[r for r in rows if r.get("completed_week")==week and r.get("database")==name and r.get("status")=="ok"]
    p=manifest.parent/name
    assert row["sha256"]==sha and p.stat().st_size==row["size_bytes"]
    with p.open("rb") as f:assert hashlib.file_digest(f,"sha256").hexdigest()==sha
    with sqlite3.connect(p.resolve().as_uri()+"?mode=ro",uri=True) as db:
        assert db.execute("PRAGMA quick_check").fetchall()==[("ok",)]
        assert db.execute("SELECT saved_head_revision_id FROM run_branches WHERE run_id='run' AND branch_id='branch'").fetchone()==(row["saved_head_revision_id"],)
        assert db.execute("SELECT COUNT(*) FROM branch_saved_revisions WHERE run_id='run' AND branch_id='branch'").fetchone()==(row["saved_revision_count"],)
    out[f"{week:02d}"]={"path":str(p.resolve()),"sha256":sha,"manifest":row}
(Path(os.environ["EVIDENCE"])/"verified-inputs.json").write_text(json.dumps(out,indent=2))
PY
# Conservative group limit also includes restarted child while old process is
# resident. Do not equate group sum with engine peak or guard exit with OOM.
status=0
for week in $weeks; do
  db=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["path"])' "$EVIDENCE/verified-inputs.json" "$week")
  sha=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))[sys.argv[2]]["sha256"])' "$EVIDENCE/verified-inputs.json" "$week")
  echo "MEMORY_TRIAL W$week $MEMORY_PROFILE_MODE"
  set +e
  (cd engine && PYTHONPATH=src:.:scripts python scripts/run_guarded_memory_profile.py --out "$EVIDENCE/w$week-samples.jsonl" --limit-mib 11264 --seconds "$seconds" -- python scripts/profile_memory_lifetime.py --input "$db" --sha256 "$sha" --root "$RUNNER_TEMP/mem-$week" --out "$EVIDENCE/w$week-result.json" --scenario states --mode timing) 2>&1 | tee "$EVIDENCE/w$week.log"
  rc=${PIPESTATUS[0]}
  set -e
  printf '%s %s\n' "$week" "$rc" >> "$EVIDENCE/trial-status.txt"
  echo "$sha  $db" | sha256sum -c
  rm -rf "$RUNNER_TEMP/mem-$week"
  if [[ "$rc" != 0 ]]; then status=1; fi
done
git -C engine restore -- src/beta_engine/infrastructure/db/repositories.py
git -C engine diff --exit-code -- src tests
# Refuse to treat a run that did not reach the exact verified global append boundary as evidence.
grep "^SAVE_OWNERSHIP " "$EVIDENCE/w09.log" > "$EVIDENCE/ownership.jsonl" || status=1
exit "$status"
