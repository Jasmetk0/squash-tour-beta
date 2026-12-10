#!/bin/bash
S=/tmp/claude-0/s/780797720982/scratchpad
FX=$S/w16; PY=$S/venv/bin/python
declare -A WT=([B]=$S/wt/base [F]=$S/wt/fin)
for l in "$@"; do out=$S/ab/spy-$l; mkdir -p $out
  cp $FX/input.sqlite $out/work.sqlite
  echo "SPY START $l $(date -u +%FT%TZ) $(sha256sum < $out/work.sqlite | cut -c1-12)" >> $S/ab/batch.log
  (cd ${WT[$l]} && PYTHONPATH=src:.:tests/api BETA_ENGINE_MATCH_WORKERS=0 PYTHONHASHSEED=0 \
     taskset -c 1 $S/venv/bin/py-spy record --rate 50 --format raw --nonblocking -o $out/spy.txt -- \
     taskset -c 0 $PY $S/harness/long.py $FX $out --timeout 900 --pressure pause --phase before-restart) > $out.stdout.log 2> $out.stderr.log
  echo "SPY END $l rc=$? $(date -u +%FT%TZ)" >> $S/ab/batch.log
done
echo SPY-DONE >> $S/ab/batch.log
