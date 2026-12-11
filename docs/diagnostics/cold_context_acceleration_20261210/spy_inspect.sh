#!/bin/bash
S=/tmp/claude-0/s/780797720982/scratchpad; FX=$S/w16; PY=$S/venv/bin/python
declare -A WT=([F]=$S/wt/fin [M]=$S/wt/merged)
for l in "$@"; do out=$S/ab/spyi-$l; rm -rf $out
  echo "SPYI START $l $(date -u +%FT%TZ)" >> $S/ab/batch.log
  (cd ${WT[$l]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     taskset -c 1 $S/venv/bin/py-spy record --rate 100 --format raw --nonblocking -o $S/ab/spyi-$l.txt -- \
     taskset -c 0 $PY scripts/profile_semantic_replay_ab.py $FX $out inspect --timeout 3600 --label spy-$l) > $S/ab/spyi-$l.log 2>&1
  echo "SPYI END $l rc=$? $(date -u +%FT%TZ)" >> $S/ab/batch.log
done
echo SPYI-DONE >> $S/ab/batch.log
