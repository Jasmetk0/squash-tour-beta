#!/bin/bash
# Alternating fresh-process A/B. B = buuk 6dc89a3, F = this branch. W16 41755a18...
# One measured process at a time; machine otherwise idle unless noted in the log.
S=/tmp/claude-0/s/780797720982/scratchpad
FX=$S/w16; PY=$S/venv/bin/python
declare -A WT=([N]=$S/wt/base2 [M]=$S/wt/merged)
run() {  # arm mode timeout label pin(yes|no)
  local out=$S/ab/$4
  local pin="taskset -c 0"; [ "$5" = no ] && pin=""
  echo "START $4 $(date -u +%FT%TZ) $(git -C ${WT[$1]} rev-parse HEAD)" >> $S/ab/batch.log
  (cd ${WT[$1]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     $pin $PY scripts/profile_semantic_replay_ab.py $FX $out $2 --timeout $3 --label $1-$2-$3-$([ "$5" = no ] && echo 4cpu || echo cpu0)) >> $S/ab/batch.log 2>&1
  cat $out/result.jsonl >> $S/ab/cold.jsonl
}
i=100
echo "NOTE merged batch $(date -u +%FT%TZ): regression pytest on CPUs 1-3 throughout" >> $S/ab/batch.log
for l in M N M N; do i=$((i+1)); run $l review 120 c$i-$l-review120 yes; done
for l in M N; do i=$((i+1)); run $l inspect 120 c$i-$l-inspect120 yes; done
echo MERGED-COLD-DONE >> $S/ab/batch.log
