#!/usr/bin/env bash
# Preliminary diagnostic only; compare only identical source revisions after merge.
set -euo pipefail
case "${1:?case}" in
  w09-phases) WEEK=09; MODE=phases ;;
  w12-phases) WEEK=12; MODE=phases ;;
  w15-phases) WEEK=15; MODE=phases ;;
  w15-profile) WEEK=15; MODE=profile ;;
  w09-alloc) WEEK=09; MODE=alloc ;;
  w12-fingerprints) WEEK=12; MODE=fingerprints ;;
  w15-fingerprints) WEEK=15; MODE=fingerprints ;;
  w15-identities) WEEK=15; MODE=identities ;;
  w12-aa) WEEK=12; MODE=timing ;;
  w15-aa) WEEK=15; MODE=timing ;;
  w15-replay) WEEK=15; MODE=replay ;;
  w12-prewarm) WEEK=12; MODE=prewarm ;;
  w15-prewarm) WEEK=15; MODE=prewarm ;;
  *) exit 2 ;;
esac
export WEEK MODE
export BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2
export BETA_ENGINE_MATCH_WORKERS=0
export PYTHONHASHSEED=0
export PYTHONUNBUFFERED=1
EVIDENCE="$RUNNER_TEMP/cold-evidence"
mkdir -p "$EVIDENCE" "$RUNNER_TEMP/cold-source" "$RUNNER_TEMP/cold-copy"
export EVIDENCE
python -m pip install --only-binary=:all: --require-hashes -r engine/.github/requirements/fast-ci-linux.lock.txt
python -m pip freeze --all > "$EVIDENCE/dependencies.txt"
git -C engine rev-parse HEAD HEAD:src > "$EVIDENCE/engine.txt"
lscpu > "$EVIDENCE/cpu.txt"
free -b > "$EVIDENCE/memory.txt"
cp harness/scripts/profile_native_tour_inspection.py engine/scripts/
cp diag/scripts/diagnose_cold_tour_inspect.py diag/scripts/diagnose_tour_inspect_origin_ab.py engine/scripts/
python -m py_compile engine/scripts/diagnose_cold_tour_inspect.py
sha256sum engine/scripts/{profile_native_tour_inspection.py,diagnose_cold_tour_inspect.py,diagnose_tour_inspect_origin_ab.py} > "$EVIDENCE/diagnostic-sha256.txt"
gh api repos/"$GITHUB_REPOSITORY"/actions/artifacts/15245414522/zip > "$RUNNER_TEMP/snapshots.zip"
echo '00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60  '"$RUNNER_TEMP/snapshots.zip" | sha256sum -c
unzip -q "$RUNNER_TEMP/snapshots.zip" "after-W${WEEK}.sqlite" manifest.jsonl -d "$RUNNER_TEMP/cold-source"
# Repeat timing cases sequentially, with one dependency install and snapshot
# extraction. Never call this acceptance A/A until the engine pin is integrated.
ROOT_EVIDENCE="$EVIDENCE"
TRIALS=1
if [ "$MODE" = timing ]; then
  TRIALS="${COLD_TRIALS:-5}"
  [[ "$TRIALS" =~ ^[1-9][0-9]*$ ]] && [ "$TRIALS" -le 10 ] || exit 2
fi
run_trial() {
(cd engine && PYTHONPATH=src:.:scripts python - <<'PY'
import os, json, shutil
from pathlib import Path
from profile_native_tour_inspection import verify_copy
from diagnose_tour_inspect_origin_ab import exact_saved_tables
root = Path(os.environ["RUNNER_TEMP"])
evidence = Path(os.environ["EVIDENCE"])
week = int(os.environ["WEEK"])
src = root / "cold-source" / f"after-W{week:02d}.sqlite"
rows = [json.loads(x) for x in (src.parent/"manifest.jsonl").read_text().splitlines()]
row, = [r for r in rows if r.get("completed_week")==week and r.get("database")==src.name and r.get("status")=="ok"]
db = Path(os.environ["COLD_COPY"])/"run.db"
shutil.copyfile(src,db)
assert db.stat().st_size == row["size_bytes"]
snapshot = verify_copy(db,row["sha256"],"run","branch")
assert snapshot["saved_head_revision_id"] == row["saved_head_revision_id"]
assert snapshot["saved_revision_count"] == row["saved_revision_count"]
(evidence/"snapshot.json").write_text(json.dumps({"manifest":row,"verified":snapshot},indent=2))
(evidence/"physical-before.json").write_text(json.dumps(exact_saved_tables(db),indent=2))
PY
)
# Parent monotonic timestamp before exec counts interpreter imports and app startup.
# Prepare/copy/verify and post-run evidence are outside measured process.
set +e
(cd engine && PYTHONPATH=src:.:scripts timeout --kill-after=20s 42m python - <<'PY'
import json, os, sys, time
from pathlib import Path
e = Path(os.environ["EVIDENCE"])
sha = json.loads((e/"snapshot.json").read_text())["manifest"]["sha256"]
env = dict(os.environ, COLD_LAUNCH_NS=str(time.monotonic_ns()))
os.execve(sys.executable,[sys.executable,"scripts/diagnose_cold_tour_inspect.py","--root",os.environ["COLD_COPY"],"--sha256",sha,"--mode",os.environ["MODE"],"--out",str(e/"result.json")],env)
PY
) 2>&1 | tee "$EVIDENCE/run.log"
rc=${PIPESTATUS[0]}
set -e
echo "$rc" > "$EVIDENCE/exit-code.txt"
(cd engine && PYTHONPATH=src:.:scripts python - <<'PY'
import json, os
from pathlib import Path
from diagnose_tour_inspect_origin_ab import exact_saved_tables
from profile_native_tour_inspection import sha256_file
root=Path(os.environ["RUNNER_TEMP"])
e=Path(os.environ["EVIDENCE"])
after=exact_saved_tables(Path(os.environ["COLD_COPY"])/"run.db")
(e/"physical-after.json").write_text(json.dumps(after,indent=2))
assert after==json.loads((e/"physical-before.json").read_text()),"cold GET changed physical Saved history"
assert sha256_file(root/"cold-source"/f'after-W{int(os.environ["WEEK"]):02d}.sqlite')==json.loads((e/"snapshot.json").read_text())["manifest"]["sha256"]
PY
)
git -C engine diff --exit-code -- src tests
return "$rc"
}
for ((i=1; i<=TRIALS; i++)); do
  export COLD_COPY="$RUNNER_TEMP/cold-copy/trial-$i"
  if [ "$TRIALS" -gt 1 ]; then
    export EVIDENCE="$ROOT_EVIDENCE/trial-$i"
  fi
  mkdir -p "$COLD_COPY" "$EVIDENCE"
  run_trial
  rm -rf -- "$COLD_COPY"
done
if [ "$TRIALS" -gt 1 ]; then
  export EVIDENCE="$ROOT_EVIDENCE"
  python - <<'PY'
import os,json,statistics
from pathlib import Path
root=Path(os.environ["EVIDENCE"])
rows=[json.loads(p.read_text()) for p in sorted(root.glob("trial-*/result.json"))]
assert len(rows)==int(os.environ.get("COLD_TRIALS","5"))
assert len({r["complete_json_sha256"] for r in rows})==1
assert len({r["snapshot_sha256"] for r in rows})==1
assert all(r["mode"]=="timing" for r in rows)
keys=["http_wall_s","http_process_cpu_s","process_launch_to_complete_s","process_launch_to_ready_s"]
out={k:{"samples":[r[k] for r in rows],"median":statistics.median(r[k] for r in rows),"min":min(r[k] for r in rows),"max":max(r[k] for r in rows)} for k in keys}
out["peak_rss_mib"]=[r["memory_after"]["VmHWM"] for r in rows]
out["after_rss_mib"]=[r["memory_after"]["VmRSS"] for r in rows]
out["over_standard_120s"]=sum(r["over_standard_120s"] for r in rows)
out["complete_json_sha256"]=rows[0]["complete_json_sha256"]
out["snapshot_sha256"]=rows[0]["snapshot_sha256"]
out["note"]="Same runner, independent processes and copies; OS page cache is not explicitly flushed. Preliminary pre-merge measurement unless engine pin has been verified as integrated buuk."
(root/"aa-summary.json").write_text(json.dumps(out,indent=2))
print(json.dumps(out,indent=2))
PY
fi
