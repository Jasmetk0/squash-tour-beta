#!/bin/bash
# Alternating fresh-process A/B, pinned to CPU 0. A=buuk 5a15b08, B=A+a9f2791,
# G=buuk+#2024+#2038 (0072130), GB=G+change (4df04d5).
S=/tmp/claude-0/s/350872411307/scratchpad
FX=$S/fixture_dl/w16
PY=$S/venv/bin/python
declare -A WT=([A]=$S/wt_A [B]=$S/wt_B [G]=$S/wt_G [GB]=$S/wt_GB)
run() { # label mode timeout tag
  local out=$S/ab2/$4
  (cd ${WT[$1]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     taskset -c 0 $PY $S/harness/profile_semantic_replay_ab.py $FX $out $2 --timeout $3 --label $1) \
     >> $S/ab2/batch1.log 2>&1
  cat $out/result.jsonl >> $S/ab2/cold.jsonl
}
phases() { # label tag
  (cd ${WT[$1]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     taskset -c 0 $PY $S/harness/profile_cold_lineage_phases.py $FX $S/ab2/$2 --label $1) >> $S/ab2/batch1.log 2>&1
}
i=0
for l in A B B A G GB GB G; do i=$((i+1)); run $l review 3600 p$i-$l; done
for l in B A A B GB G G GB; do i=$((i+1)); run $l inspect 3600 i$i-$l; done
for l in GB G GB G; do i=$((i+1)); run $l review 120 t$i-$l; done
echo BATCH1-DONE >> $S/ab2/batch1.log
