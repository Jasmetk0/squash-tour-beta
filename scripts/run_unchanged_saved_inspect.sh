#!/usr/bin/env bash
# Exact baseline, real HTTP state sequence; separate instrumented and timing.
set -euo pipefail
case "${1:?case}" in
  w09-phases) WEEK=09; MODE=phases; TRIALS=1 ;;
  w12-phases) WEEK=12; MODE=phases; TRIALS=1 ;;
  w15-phases) WEEK=15; MODE=phases; TRIALS=1 ;;
  w15-aa) WEEK=15; MODE=timing; TRIALS=2 ;;
  w15-admission-screen) WEEK=15; MODE=timing; TRIALS=2 ;;
  *) exit 2 ;;
esac
export WEEK MODE TRIALS
export CASE_NAME="$1"
export BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 PYTHONUNBUFFERED=1
EVIDENCE="$RUNNER_TEMP/warm-evidence"
export EVIDENCE
mkdir -p "$EVIDENCE" "$RUNNER_TEMP/snapshots"
test "$(git -C engine rev-parse HEAD)" = af3762cbaded50fc8b3422394d4f7a639365ecfa
python -m pip install --only-binary=:all: --require-hashes -r engine/.github/requirements/fast-ci-linux.lock.txt
python -m pip freeze --all > "$EVIDENCE/dependencies.txt"
git -C engine rev-parse HEAD HEAD:src > "$EVIDENCE/engine.txt"
lscpu > "$EVIDENCE/cpu.txt"
free -b > "$EVIDENCE/memory.txt"
cp diag/scripts/{diagnose_tour_inspect_origin_ab.py,diagnose_cold_tour_inspect.py,profile_unchanged_saved_inspect.py} engine/scripts/
python engine/scripts/diagnose_tour_inspect_origin_ab.py patch harness/scripts/profile_native_tour_inspection.py engine/scripts/profile_native_tour_inspection.py
python -m py_compile engine/scripts/profile_unchanged_saved_inspect.py
sha256sum engine/scripts/{profile_native_tour_inspection.py,diagnose_tour_inspect_origin_ab.py,diagnose_cold_tour_inspect.py,profile_unchanged_saved_inspect.py} > "$EVIDENCE/diagnostic-sha256.txt"
gh api repos/"$GITHUB_REPOSITORY"/actions/artifacts/15245414522/zip > "$RUNNER_TEMP/snapshots.zip"
echo '00d901d41d70ab196d462e5770f469e3e95c4d44e90dc31d75edd365e3e2be60  '"$RUNNER_TEMP/snapshots.zip" | sha256sum -c
unzip -q "$RUNNER_TEMP/snapshots.zip" "after-W${WEEK}.sqlite" manifest.jsonl -d "$RUNNER_TEMP/snapshots"
db="$RUNNER_TEMP/snapshots/after-W${WEEK}.sqlite"
sha=$(python - <<'PY'
import os,json,hashlib
from pathlib import Path
root=Path(os.environ["RUNNER_TEMP"])/"snapshots"
week=int(os.environ["WEEK"])
src=root/f"after-W{week:02d}.sqlite"
row,=[x for x in map(json.loads,(root/"manifest.jsonl").read_text().splitlines()) if x.get("completed_week")==week and x.get("database")==src.name and x.get("status")=="ok"]
assert src.stat().st_size==row["size_bytes"]
h=hashlib.sha256()
with src.open("rb") as f:
    for block in iter(lambda:f.read(1<<20),b""):h.update(block)
assert h.hexdigest()==row["sha256"]
(Path(os.environ["EVIDENCE"])/"manifest.json").write_text(json.dumps(row,indent=2))
print(h.hexdigest())
PY
)
for ((i=1;i<=TRIALS;i++)); do
  root="$RUNNER_TEMP/warm-$i"
  echo "WARM_TRIAL $i $MODE W$WEEK"
  export WARM_INSPECT_SCREEN=""
  if [[ "$CASE_NAME" == w15-admission-screen ]]; then
    if [[ "$i" == 1 ]]; then WARM_INSPECT_SCREEN=observe-checkpoint-admission; else WARM_INSPECT_SCREEN=bypass-checkpoint-admission; fi
    export WARM_INSPECT_SCREEN
  fi
  (cd engine && PYTHONPATH=src:.:scripts WARM_INSPECT_MODE="$MODE" timeout --kill-after=20s 22m python scripts/profile_unchanged_saved_inspect.py --input "$db" --sha256 "$sha" --root "$root" --out "$EVIDENCE/trial-$i.json" --scenario states --mode timing --no-restart) 2>&1 | tee "$EVIDENCE/trial-$i.log"
  rm -rf -- "$root"
done
echo "$sha  $db" | sha256sum -c
git -C engine diff --exit-code -- src tests
python - <<'PY'
import os,json,statistics,sys
from pathlib import Path
sys.path.insert(0,"engine/scripts")
from diagnose_tour_inspect_origin_ab import digest
e=Path(os.environ["EVIDENCE"])
rows=[json.loads(p.read_text()) for p in sorted(e.glob("trial-*.json"))]
assert len(rows)==int(os.environ["TRIALS"])
def evidence(r):
    out=[]
    for x in r["requests"]:
        if x["kind"]=="POST save":
            v=json.loads(json.dumps(x["save_receipt"]))
            for field in ("audit_event","saved_revision"):
                assert isinstance(v[field].pop("created_at"),str)
            h=digest(v)
        else:h=x["complete_json_sha256"]
        out.append((x["kind"],x["label"],x["status"],h))
    return out
for r in rows:
    assert not r["src_dirty"]
    assert r["repository_head"]=="af3762cbaded50fc8b3422394d4f7a639365ecfa"
    for field in ("snapshot","history","exact_saved_tables","final_view_digest"):
        assert r[field]==rows[0][field],field
    assert evidence(r)==evidence(rows[0]),"full request evidence differs"
    requests={x["label"]:x for x in r["requests"]}
    assert requests["first-after-restart"]["complete_json_sha256"]==requests["repeat-unchanged"]["complete_json_sha256"]
    assert requests["first-after-save"]["complete_json_sha256"]==requests["repeat-after-save"]["complete_json_sha256"]
metrics={}
for i,x in enumerate(rows[0]["requests"]):
    samples=[r["requests"][i] for r in rows]
    metrics[x["label"]]={k:{"samples":[y[k] for y in samples],"median":statistics.median(y[k] for y in samples)} for k in ("wall","process_cpu","rss_mib_after","peak_rss_mib")}
if os.environ["CASE_NAME"]=="w15-admission-screen":
    sizes=[int(line.split()[1]) for line in (e/"trial-1.log").read_text().splitlines() if line.startswith("WARM_SCREEN_ADMISSION_TEXT ")]
    bypasses=sum(line.startswith("WARM_SCREEN_BYPASS_CHECKPOINT_ADMISSION ") for line in (e/"trial-2.log").read_text().splitlines())
    assert sizes and min(sizes)>64*2**20, sizes
    assert bypasses>0
    (e/"admission-screen.json").write_text(json.dumps({"arm_order":"AB","observed_a_admission_text_lengths":sizes,"b_bypasses":bypasses,"note":"diagnostic forced bypass only; not a production eligibility implementation"},indent=2))
out={"trials":len(rows),"mode":os.environ["MODE"],"metrics":metrics,"equal":True,"note":"No restart after final Save in this screening run; final acceptance includes restart. Instrumented and timing runs not directly compared."}
(e/"summary.json").write_text(json.dumps(out,indent=2))
print("WARM_SUMMARY",json.dumps(out))
PY
