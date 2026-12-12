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
from tests.api.test_fax_native_eight_main import _check_draw_contract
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
    assert state["week"]["week"] == 1
    assert (entry["main_count"], entry["qualification_count"]) == (412, 121)
    saved = server.app.state.runtime.repository.get_branch_saved_revision(revision_id=head)
    _check_draw_contract(receipt, saved.payload, scope)
    path = url.removesuffix("/calendar-tour") + "/packages/fax-opening/"
    plans = _http(path + "adoptions?expected_revision_id=" + head)
    assert [p["event_id"] for p in plans] == list(EVENTS[1:3])
    _http(path + "opening-main-review?expected_revision_id=" + head, expected=409)
assert before == _digest(root)
print("Reopened v4 intact on combined v5 and latest 2109", before.hex(), head)
