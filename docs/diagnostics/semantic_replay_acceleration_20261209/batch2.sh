#!/bin/bash
# Whole W16 Full Simulation pass (long.py, 900 s diagnostic transport, GC pause
# pressure as in #2006/#2024 evidence), fresh process per arm, CPU 0 only.
S=/tmp/claude-0/s/350872411307/scratchpad
true
FX=$S/fixture_dl/w16
PY=$S/venv/bin/python
declare -A WT=([A]=$S/wt_A [B]=$S/wt_B [G]=$S/wt_G [GB]=$S/wt_GB)
for spec in B:1 A:2 GB:3 G:4; do
  l=${spec%%:*}; n=${spec##*:}; out=$S/ab2/full$n-$l
  echo "START $l $(date -u +%FT%TZ) $(git -C ${WT[$l]} rev-parse HEAD)" >> $S/ab2/batch2.log
  t0=$(date +%s.%N)
  (cd ${WT[$l]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     taskset -c 0 $PY $S/long.py $FX $out --timeout 900 --pressure pause) > $out.stdout.log 2> $out.stderr.log
  rc=$?; echo "END $l rc=$rc wall=$(echo "$(date +%s.%N) - $t0" | bc) $(date -u +%FT%TZ)" >> $S/ab2/batch2.log
done
echo BATCH2-DONE >> $S/ab2/batch2.log
