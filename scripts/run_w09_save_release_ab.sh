#!/usr/bin/env bash
# One paired W09 Save diagnostic in disposable checkouts.
set -euo pipefail
export BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 PYTHONUNBUFFERED=1
export MEMORY_PROFILE_MODE=lifetime
export EVIDENCE="$RUNNER_TEMP/memory-evidence"
mkdir -p "$EVIDENCE" "$RUNNER_TEMP/snapshots"
test "$(git -C engine rev-parse HEAD)" = e4d0953b59bb2a8d19906e874213ee92049189df
test "$(git -C engine rev-parse HEAD:src)" = 367bddc04f2e372e64653abf957a9c5e4617f2d3
python -m pip install --only-binary=:all: --require-hashes -r engine/.github/requirements/fast-ci-linux.lock.txt
python -m pip freeze --all > "$EVIDENCE/dependencies.txt"
git -C engine rev-parse HEAD HEAD:src > "$EVIDENCE/engine.txt"
lscpu > "$EVIDENCE/cpu.txt"
free -b > "$EVIDENCE/memory.txt"
cp diag/scripts/{diagnose_tour_inspect_origin_ab.py,profile_memory_lifetime.py,run_guarded_memory_profile.py,compare_w09_save_lifetime.py} engine/scripts/
python engine/scripts/diagnose_tour_inspect_origin_ab.py patch harness/scripts/profile_native_tour_inspection.py engine/scripts/profile_native_tour_inspection.py
python - <<'PY'
from pathlib import Path
p=Path("engine/scripts/profile_native_tour_inspection.py")
s=p.read_text()
old="request.urlopen(http_request, timeout=7200)"
assert s.count(old)==1
s=s.replace(old,"request.urlopen(http_request, timeout=120)")
old='            repeat = tour.inspect("repeat-unchanged")\n            assert normalized_view_digest(first) == normalized_view_digest(repeat)'
assert s.count(old)==1
s=s.replace(old,'''            for i in range(1):
                repeat = tour.inspect("repeat-unchanged-" + str(i+1))
                assert normalized_view_digest(first) == normalized_view_digest(repeat)''')
# Keep baseline harness command, dirty reads, Save, and final restart. Child
# uses the same lifetime wrapper and normal HTTP timeout.
old='[sys.executable, __file__, "--root", str(args.root), "--restart-child"'
assert s.count(old)==1
s=s.replace(old,'[sys.executable, str(Path(__file__).with_name("profile_memory_lifetime.py")), "--root", str(args.root), "--restart-child"')
s=s.replace("for i in range(3):\n                repeated = tour.inspect", "for i in range(1):\n                repeated = tour.inspect")
compile(s,str(p),"exec")
p.write_text(s)
PY
gh api repos/"$GITHUB_REPOSITORY"/actions/artifacts/15245414522/zip > "$RUNNER_TEMP/snapshots.zip"
echo '00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60  '"$RUNNER_TEMP/snapshots.zip" | sha256sum -c
unzip -q "$RUNNER_TEMP/snapshots.zip" -d "$RUNNER_TEMP/snapshots"
python - <<'PY'
import os,json,hashlib,sqlite3
from pathlib import Path
root=Path(os.environ["RUNNER_TEMP"])/"snapshots"
manifest,=root.rglob("manifest.jsonl")
rows=list(map(json.loads,manifest.read_text().splitlines()))
expected={9:"917941ef571783d971cb67fe87c742d123364bde3181b9bbfd55469aa7ad5977"}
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

repository_src=src/beta_engine/infrastructure/db/repositories.py
trap 'git -C engine restore -- "$repository_src"' EXIT
db=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["09"]["path"])' "$EVIDENCE/verified-inputs.json")
sha=917941ef571783d971cb67fe87c742d123364bde3181b9bbfd55469aa7ad5977
status=0
for variant in A B; do
  git -C engine restore -- "$repository_src"
  test "$(git -C engine hash-object "$repository_src")" = 296c5051c7c38deb408a25fe0d473702ff08b5ca
  python engine/scripts/compare_w09_save_lifetime.py patch "engine/$repository_src" "$variant"
  git -C engine diff -- src > "$EVIDENCE/$variant.patch"
  python -m py_compile "engine/$repository_src" engine/scripts/{compare_w09_save_lifetime.py,profile_native_tour_inspection.py,profile_memory_lifetime.py}
  set +e
  (cd engine && PYTHONPATH=src:.:scripts python scripts/run_guarded_memory_profile.py \
    --out "$EVIDENCE/$variant-samples.jsonl" --limit-mib 8192 --seconds 540 -- \
    python scripts/profile_memory_lifetime.py --input "$db" --sha256 "$sha" \
    --root "$RUNNER_TEMP/w09-save-$variant" --out "$EVIDENCE/$variant-result.json" \
    --scenario states --mode timing) 2>&1 | tee "$EVIDENCE/$variant.log"
  rc=${PIPESTATUS[0]}
  set -e
  printf '%s %s\n' "$variant" "$rc" >> "$EVIDENCE/trial-status.txt"
  echo "$sha  $db" | sha256sum -c
  if [[ "$rc" != 0 ]]; then
    status=1
    break
  fi
done
git -C engine restore -- "$repository_src"
git -C engine diff --exit-code -- src tests
if [[ "$status" == 0 ]]; then
  python engine/scripts/compare_w09_save_lifetime.py compare "$EVIDENCE"
fi
exit "$status"
