#!/bin/bash
# Alternating fresh-process A/B. B = buuk 6dc89a3, F = this branch. W16 41755a18...
# One measured process at a time; machine otherwise idle unless noted in the log.
S=/tmp/claude-0/s/780797720982/scratchpad
FX=$S/w16; PY=$S/venv/bin/python
declare -A WT=([B]=$S/wt/base [F]=$S/wt/fin)
run() {  # arm mode timeout label pin(yes|no)
  local out=$S/ab/$4
  local pin="taskset -c 0"; [ "$5" = no ] && pin=""
  echo "START $4 $(date -u +%FT%TZ) $(git -C ${WT[$1]} rev-parse HEAD)" >> $S/ab/batch.log
  (cd ${WT[$1]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     $pin $PY scripts/profile_semantic_replay_ab.py $FX $out $2 --timeout $3 --label $1-$2-$3-$([ "$5" = no ] && echo 4cpu || echo cpu0)) >> $S/ab/batch.log 2>&1
  cat $out/result.jsonl >> $S/ab/cold.jsonl
}
i=0
for l in B F F B; do i=$((i+1)); run $l review 3600 c$i-$l-review yes; done
for l in F B F; do i=$((i+1)); run $l review 120 c$i-$l-review120 yes; done
for l in B F F B; do i=$((i+1)); run $l inspect 3600 c$i-$l-inspect yes; done
for l in F; do i=$((i+1)); run $l inspect 120 c$i-$l-inspect120 yes; done
for l in F B; do i=$((i+1)); run $l review 3600 c$i-$l-review-4cpu no; done
for l in F; do i=$((i+1)); run $l review 120 c$i-$l-review120-4cpu no; done
echo COLD-DONE >> $S/ab/batch.log
