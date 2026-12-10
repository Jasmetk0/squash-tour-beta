#!/bin/bash
# Resume of batch7 full passes after a worker restart: FIN FIN NB (NB #1 = full11-NB done).
S=/tmp/claude-0/s/350872411307/scratchpad
FX=$S/fixture_dl/w16; PY=$S/venv/bin/python
declare -A WT=([NB]=$S/wt_NB [FIN]=$S/wt_FIN)
n=11
for l in FIN FIN NB; do n=$((n+1)); out=$S/ab2/full$n-$l; t0=$(date +%s.%N)
  echo "START $l $(date -u +%FT%TZ) $(git -C ${WT[$l]} rev-parse HEAD)" >> $S/ab2/batch7.log
  (cd ${WT[$l]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     taskset -c 0 $PY $S/long.py $FX $out --timeout 900 --pressure pause) > $out.stdout.log 2> $out.stderr.log
  rc=$?; echo "END $l rc=$rc wall=$(echo "$(date +%s.%N) - $t0" | bc) $(date -u +%FT%TZ)" >> $S/ab2/batch7.log
done
echo BATCH7-DONE >> $S/ab2/batch7.log
