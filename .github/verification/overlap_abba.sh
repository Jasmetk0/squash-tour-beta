#!/usr/bin/env bash
set -euo pipefail
root="$PWD"
stage="$1"
temp="$RUNNER_TEMP"
base="$temp/base"

case "$stage" in
  generate)
    cd "$base"
    PYTHONPATH="$base/src:$base" python tools/bench_fax_v03_full_season.py --players 1040 --seed 2030001 --planned-seasons 2 --target-ordinal 68 --no-reopen-check --db "$temp/cutoff.sqlite" --json-out "$temp/cutoff.json"
    test ! -s "$temp/cutoff.sqlite-wal"
    (cd "$temp" && sha256sum cutoff.sqlite cutoff.meta.json > cutoff.sha256)
    ;;
  play)
    for label in a1 b1 b2 a2; do
      code="$root"
      if [[ "$label" == a* ]]; then code="$base"; fi
      mkdir "$temp/$label"
      cp "$temp/cutoff.sqlite" "$temp/$label/run.sqlite"
      cp "$temp/cutoff.meta.json" "$temp/$label/run.meta.json"
      (cd "$code" && PYTHONPATH="$code/src:$code" python tools/bench_fax_v03_full_season.py --players 1040 --seed 2030001 --planned-seasons 2 --target-ordinal 78 --no-reopen-check --db "$temp/$label/run.sqlite" --json-out "$temp/$label.json")
      test ! -s "$temp/$label/run.sqlite-wal"
      if [[ "$label" == a1 ]]; then
        cp "$temp/$label/run.sqlite" "$temp/end.sqlite"
        cp "$temp/$label/run.meta.json" "$temp/end.meta.json"
      else
        python - "$temp/a1.json" "$temp/$label.json" <<'PY'
import json, sys
a, b = [json.load(open(path)) for path in sys.argv[1:]]
for key in ("saved_state_digest", "sporting_counts", "finals_reservations"):
    assert a[key] == b[key], key
for key in ("final_head_id", "final_head_root", "final_ranking_fingerprint", "final_week"):
    assert a["integrity"][key] == b["integrity"][key], key
print("LEG parity passed", sys.argv[2], flush=True)
PY
      fi
      rm -r "$temp/$label"
      (cd "$temp" && sha256sum -c cutoff.sha256)
    done
    (cd "$temp" && sha256sum end.sqlite end.meta.json > end.sha256)
    ;;
  reopen)
    for label in a1 b1 b2 a2; do
      code="$root"
      if [[ "$label" == a* ]]; then code="$base"; fi
      mkdir "$temp/open-$label"
      cp "$temp/end.sqlite" "$temp/open-$label/run.sqlite"
      cp "$temp/end.meta.json" "$temp/open-$label/run.meta.json"
      (cd "$code" && PYTHONPATH="$code/src:$code" python "$root/.github/verification/combined_open.py" "$temp/open-$label/run.sqlite" "$temp/open-$label.json")
      rm -r "$temp/open-$label"
      (cd "$temp" && sha256sum -c end.sha256)
    done
    ;;
  *) exit 2 ;;
esac
