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
from tests.api.test_fax_native_opening import _digest
before = _digest(root)
with _restart(root) as server:
    url = _tour(server, scope)
    view = _http(url)
    assert view["saved_head_revision_id"] == head
    state = view["state"]
    receipt = state["receipts"][0]
    entry = receipt["result"]["entry"]
    assert entry["main_count"] > 0 and entry["qualification_count"] > 0
    fp = canonical_hash(receipt)
    print("Original receipt", fp, entry["main_count"], entry["qualification_count"])
    if sys.argv[2] == "play":
        assert state["week"]["week"] == 1
        ids = tuple(a["edition"]["edition_id"] for a in state["editions"])
        assert ids in ((), EVENTS[:1])
        print("Adopted", ids, "Pending", view["transition_blockers"])
        new_head = _play_week(url, view, 1, EVENTS[:2], expected=EVENTS[len(ids):3])
        capture.write_text(json.dumps({"start": head, "head": new_head, "receipt": fp}))
        print("Saved after W1", new_head)
    else:
        expected = json.loads(capture.read_text())
        assert head == expected["head"] and fp == expected["receipt"]
        assert state["week"]["week"] == 2
        _verify_native(server, scope, view, tables)
        print("Verified 8 slots, 86 real matches, original live receipt, 1000 players, ranking + lifecycle + health + viewer", view["tour_fingerprint"], view["transition_blockers"])

assert before == _digest(root)
assert "pending_opening_entry" not in view
print("v4 W2 unmodified", head, before.hex())
