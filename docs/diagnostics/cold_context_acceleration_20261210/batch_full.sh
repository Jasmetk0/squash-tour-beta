#!/bin/bash
S=/tmp/claude-0/s/780797720982/scratchpad
FX=$S/w16; PY=$S/venv/bin/python
declare -A WT=([B]=$S/wt/base [F]=$S/wt/fin)
n=0
for l in "$@"; do n=$((n+1)); out=$S/ab/full$n-$l; t0=$(date +%s.%N)
  echo "START full $l $(date -u +%FT%TZ) $(git -C ${WT[$l]} rev-parse HEAD)" >> $S/ab/batch.log
  (cd ${WT[$l]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     taskset -c 0 $PY $S/harness/long.py $FX $out --timeout 900 --pressure pause) > $out.stdout.log 2> $out.stderr.log
  rc=$?; echo "END full $l rc=$rc wall=$(echo "$(date +%s.%N) - $t0" | bc) $(date -u +%FT%TZ)" >> $S/ab/batch.log
done
echo FULL-DONE >> $S/ab/batch.log
