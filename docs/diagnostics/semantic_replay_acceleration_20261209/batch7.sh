#!/bin/bash
# Final: NB = buuk a4c0a8e, FIN = PR head e5ab7df. Pinned CPU 0, machine otherwise idle.
S=/tmp/claude-0/s/350872411307/scratchpad
FX=$S/fixture_dl/w16; PY=$S/venv/bin/python
declare -A WT=([NB]=$S/wt_NB [FIN]=$S/wt_FIN)
run() {
  local out=$S/ab2/$4
  (cd ${WT[$1]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     taskset -c 0 $PY $S/harness/profile_semantic_replay_ab.py $FX $out $2 --timeout $3 --label $1) >> $S/ab2/batch7.log 2>&1
  cat $out/result.jsonl >> $S/ab2/cold_final.jsonl
}
i=70
for l in NB FIN FIN NB; do i=$((i+1)); run $l review 3600 p$i-$l; done
for l in FIN; do i=$((i+1)); run $l review 120 t$i-$l; done
echo COLD-DONE >> $S/ab2/batch7.log
n=10
for l in NB FIN FIN NB; do n=$((n+1)); out=$S/ab2/full$n-$l; t0=$(date +%s.%N)
  echo "START $l $(date -u +%FT%TZ) $(git -C ${WT[$l]} rev-parse HEAD)" >> $S/ab2/batch7.log
  (cd ${WT[$l]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     taskset -c 0 $PY $S/long.py $FX $out --timeout 900 --pressure pause) > $out.stdout.log 2> $out.stderr.log
  rc=$?; echo "END $l rc=$rc wall=$(echo "$(date +%s.%N) - $t0" | bc) $(date -u +%FT%TZ)" >> $S/ab2/batch7.log
done
echo BATCH7-DONE >> $S/ab2/batch7.log
