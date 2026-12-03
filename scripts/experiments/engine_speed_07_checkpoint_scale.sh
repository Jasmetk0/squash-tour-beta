#!/usr/bin/env bash
# Experiment 07 H2b: bounded population scaling, no automatic dispatch.
# Run only after the targeted H2b regression gate passes.
set -euo pipefail
if [[ $# != 1 || -e "$1" ]]; then
  echo "usage: $0 <fresh absolute output directory>" >&2
  exit 2
fi
root="$1"
[[ "$root" = /* ]]
test "$(git rev-parse HEAD:src)" = 3e72eb4a55cb6c80a0dbe128cfb3b228c4f86989
git diff --exit-code HEAD -- src
export PYTHONHASHSEED=0 BETA_ENGINE_NEW_RUN_SAVED_STORAGE=saved_v2 PYTHONPATH=src:. PYTHONUNBUFFERED=1
mkdir -p "$root"
python scripts/profile_native_full_simulation_step.py --clock global --population 32 --root "$root/input" --prepare
python - "$root/input" <<'PY'
import json
import sqlite3
import sys
from contextlib import closing
from pathlib import Path
root = Path(sys.argv[1])
assert json.loads((root / "input.json").read_text())["population"] == 32
path = root / "start.db"
with closing(sqlite3.connect(path)) as db:
    busy, log, done = db.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    assert busy == 0 and log == done
    assert db.execute("PRAGMA quick_check").fetchone() == ("ok",)
wal = Path(str(path) + "-wal")
assert not wal.exists() or wal.stat().st_size == 0
PY
script=scripts/experiments/engine_speed_07_checkpoint_ab.py
python "$script" audit --clock global --input "$root/input" --root "$root/audit"
for case in A1 B1 B2 A2; do
  python "$script" "${case:0:1}" --clock global --input "$root/input" --root "$root/$case"
  python "$script" reopen "$root/$case"
  python - "$root/$case/cold-inspection.json" <<'PY'
import json
import sys
from pathlib import Path
view = json.loads(Path(sys.argv[1]).read_text())
assert len(view["players"]) == 32, len(view["players"])
assert view["state"]["week"]["week"] == 5
PY
done
python "$script" compare "$root"
git diff --exit-code HEAD -- src
