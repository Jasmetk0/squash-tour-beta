#!/bin/bash
# Lineage phase A/B on committed trees (GC paused inside the harness), CPU 0.
S=/tmp/claude-0/s/350872411307/scratchpad
until grep -q BATCH2-DONE $S/ab2/batch2.log 2>/dev/null; do sleep 30; done
FX=$S/fixture_dl/w16; PY=$S/venv/bin/python
declare -A WT=([A]=$S/wt_A [B]=$S/wt_B [G]=$S/wt_G [GB]=$S/wt_GB)
i=0
for l in G GB GB G B A A B; do i=$((i+1))
  (cd ${WT[$l]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     taskset -c 0 $PY $S/harness/profile_cold_lineage_phases.py $FX $S/ab2/ph$i-$l --label $l) >> $S/ab2/batch3.log 2>&1
  cat $S/ab2/ph$i-$l/*.jsonl >> $S/ab2/phases.jsonl 2>/dev/null
done
echo BATCH3-DONE >> $S/ab2/batch3.log
