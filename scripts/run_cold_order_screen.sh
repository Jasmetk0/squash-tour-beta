#!/usr/bin/env bash
# Same-host paired screening only: exact A and diagnostic-only scheduling B.
set -euo pipefail
WEEK="${1:?week}"
[[ "$WEEK" == 09 || "$WEEK" == 12 || "$WEEK" == 15 ]]
export WEEK
export BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 PYTHONUNBUFFERED=1
ROOT_EVIDENCE="$RUNNER_TEMP/cold-order-evidence"
mkdir -p "$ROOT_EVIDENCE" "$RUNNER_TEMP/cold-source"
cmp engine-a/.github/requirements/fast-ci-linux.lock.txt engine-b/.github/requirements/fast-ci-linux.lock.txt
python -m pip install --only-binary=:all: --require-hashes -r engine-a/.github/requirements/fast-ci-linux.lock.txt
python -m pip freeze --all > "$ROOT_EVIDENCE/dependencies.txt"
lscpu > "$ROOT_EVIDENCE/cpu.txt"
free -b > "$ROOT_EVIDENCE/memory.txt"
for arm in engine-a engine-b; do
  git -C "$arm" rev-parse HEAD HEAD:src > "$ROOT_EVIDENCE/$arm.txt"
  test "$(git -C "$arm" rev-parse HEAD)" = af3762cbaded50fc8b3422394d4f7a639365ecfa
  cp harness/scripts/profile_native_tour_inspection.py "$arm/scripts/"
  cp diag/scripts/{diagnose_cold_tour_inspect.py,diagnose_tour_inspect_origin_ab.py} "$arm/scripts/"
done
python diag/scripts/prepare_cold_order_screen.py engine-b
git -C engine-b diff -- src > "$ROOT_EVIDENCE/diagnostic-only.patch"
test "$(git -C engine-b diff --name-only -- src)" = src/beta_engine/infrastructure/db/repositories.py
git -C engine-a diff --exit-code -- src tests
python -m py_compile engine-b/src/beta_engine/infrastructure/db/repositories.py
gh api repos/"$GITHUB_REPOSITORY"/actions/artifacts/15245414522/zip > "$RUNNER_TEMP/snapshots.zip"
echo '00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60  '"$RUNNER_TEMP/snapshots.zip" | sha256sum -c
unzip -q "$RUNNER_TEMP/snapshots.zip" "after-W${WEEK}.sqlite" manifest.jsonl -d "$RUNNER_TEMP/cold-source"
export ROOT_EVIDENCE
# Opposite order between depths, screening not acceptance; hard per-GET
# diagnostic bound to avoid wasting runner time on a large regression.
ORDER=AB
if [ "$WEEK" = 15 ]; then ORDER=BA; fi
status=0
for ((i=0;i<${#ORDER};i++)); do
  variant="${ORDER:i:1}"
  engine="engine-${variant,,}"
  export EVIDENCE="$ROOT_EVIDENCE/$((i+1))-$variant"
  export COLD_COPY="$RUNNER_TEMP/cold-copy-$((i+1))-$variant"
  echo "COLD_SCREEN_ARM $variant after-W$WEEK"
  mkdir -p "$EVIDENCE" "$COLD_COPY"
  (cd "$engine" && PYTHONPATH=src:.:scripts python - <<'PY'
import os,json,shutil
from pathlib import Path
from profile_native_tour_inspection import verify_copy
from diagnose_tour_inspect_origin_ab import exact_saved_tables
root=Path(os.environ["RUNNER_TEMP"]); e=Path(os.environ["EVIDENCE"])
week=int(os.environ["WEEK"])
src=root/"cold-source"/f"after-W{week:02d}.sqlite"
rows=[json.loads(line) for line in (src.parent/"manifest.jsonl").read_text().splitlines()]
row,=[r for r in rows if r.get("completed_week")==week and r.get("database")==src.name and r.get("status")=="ok"]
db=Path(os.environ["COLD_COPY"])/"run.db"
shutil.copyfile(src,db)
assert db.stat().st_size==row["size_bytes"]
snap=verify_copy(db,row["sha256"],"run","branch")
assert snap["saved_head_revision_id"]==row["saved_head_revision_id"]
assert snap["saved_revision_count"]==row["saved_revision_count"]
(e/"snapshot.json").write_text(json.dumps({"manifest":row,"verified":snap},indent=2))
(e/"physical-before.json").write_text(json.dumps(exact_saved_tables(db),indent=2))
PY
)
  set +e
  (cd "$engine" && PYTHONPATH=src:.:scripts python ../diag/scripts/run_guarded_cold.py --out "$EVIDENCE/guard.jsonl" --max-rss-mib 5632 --max-seconds 240 -- python - <<'PY'
import os,sys,json,time
from pathlib import Path
e=Path(os.environ["EVIDENCE"])
sha=json.loads((e/"snapshot.json").read_text())["manifest"]["sha256"]
env=dict(os.environ,COLD_LAUNCH_NS=str(time.monotonic_ns()))
os.execve(sys.executable,[sys.executable,"scripts/diagnose_cold_tour_inspect.py","--root",os.environ["COLD_COPY"],"--sha256",sha,"--mode","timing","--out",str(e/"result.json")],env)
PY
  ) 2>&1 | tee "$EVIDENCE/run.log"
  rc=${PIPESTATUS[0]}
  set -e
  echo "$rc" > "$EVIDENCE/exit-code.txt"
  if [ "$rc" -ne 0 ]; then status=1; fi
  (cd "$engine" && PYTHONPATH=src:.:scripts python - <<'PY'
import os,json
from pathlib import Path
from diagnose_tour_inspect_origin_ab import exact_saved_tables
from profile_native_tour_inspection import sha256_file
root=Path(os.environ["RUNNER_TEMP"]);e=Path(os.environ["EVIDENCE"])
after=exact_saved_tables(Path(os.environ["COLD_COPY"])/"run.db")
(e/"physical-after.json").write_text(json.dumps(after,indent=2))
assert after==json.loads((e/"physical-before.json").read_text())
assert sha256_file(root/"cold-source"/f'after-W{int(os.environ["WEEK"]):02d}.sqlite')==json.loads((e/"snapshot.json").read_text())["manifest"]["sha256"]
PY
)
  rm -rf -- "$COLD_COPY"
done
git -C engine-a diff --exit-code -- src tests
git -C engine-b diff -- src > "$ROOT_EVIDENCE/diagnostic-final.patch"
cmp "$ROOT_EVIDENCE/diagnostic-only.patch" "$ROOT_EVIDENCE/diagnostic-final.patch"
python - <<'PY'
import json,os
from pathlib import Path
root=Path(os.environ["ROOT_EVIDENCE"])
rows={}
for p in sorted(root.glob("*-*/exit-code.txt")):
    label=p.parent.name
    rows[label[-1]]={"exit_code":int(p.read_text()),"result":json.loads((p.parent/"result.json").read_text()) if (p.parent/"result.json").exists() else None}
assert set(rows)=={"A","B"}
a,b=[rows[k]["result"] for k in ("A","B")]
out={"arms":rows,"status":"incomplete"}
if a is not None and b is not None:
    assert a["snapshot_sha256"]==b["snapshot_sha256"]
    assert a["complete_json_sha256"]==b["complete_json_sha256"]
    out.update(status="equal",wall_delta_pct=(b["http_wall_s"]/a["http_wall_s"]-1)*100,
               peak_rss_delta_mib=b["memory_after"]["VmHWM"]-a["memory_after"]["VmHWM"])
(root/"comparison.json").write_text(json.dumps(out,indent=2))
print(json.dumps({k:v for k,v in out.items() if k!="arms"}))
PY
exit "$status"
