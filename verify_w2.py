"""Run in two independent processes, on a fresh artifact copy."""
import json
import sqlite3
import sys
from pathlib import Path

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_fax_native_opening import _restart, _http, _tour, _verify_native
from tests.api.test_fax_native_following import EVENTS, _play_week

directory = Path(sys.argv[1])
candidates = tuple(directory.rglob("pair.db"))
print("Input candidates", candidates)
db, = (p for p in candidates if p.parent.name.endswith("0"))
root = db.parent
with sqlite3.connect(f"{db.as_uri()}?mode=ro", uri=True) as conn:
    run, branch, head = conn.execute(
        "SELECT run_id,branch_id,revision_id FROM branch_saved_revisions ORDER BY sequence DESC LIMIT 1"
    ).fetchone()
scope = {"run_id": run, "branch_id": branch}
capture = directory / "w1-to-w2.json"
print("Physical input", scope, head)
config = json.loads((root / "fax-test-points-v1.json").read_text())
tables = {r["category"]: r["ranking_points_table"] for r in config["seasons"]["2000/2001"]}
from tests.api.test_fax_native_eleven_notice import _verify_w2
from tests.api.test_fax_native_opening import _digest
meta = json.loads(capture.read_text())
assert meta["head"] == head
prior = _digest(root)
_verify_w2(root, scope, head, meta["receipt"], tables)
assert prior == _digest(root)
print("Reopened W2 unchanged", prior.hex(), head, meta["receipt"])
