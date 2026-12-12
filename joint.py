def _joint(server, scope, head, *, execute, prior=None):
    import json
    from beta_engine.application.native_entry_validation import NativeEntryResolution
    from beta_engine.domain.run_packages import canonical_hash
    from tests.api.test_fax_native_opening import _http, _tour, _save, _execute

    url = _tour(server, scope)
    viewer = server.base_url + "/viewer/runs/" + scope["run_id"] + "/calendar-tour?week_ordinal=0"
    view = _http(url)
    assert view["saved_head_revision_id"] == head
    if execute:
        assert not _http(viewer)["public_events"]
        view = _execute(url, view, "resolve-live-entry", "joint-w1",
                        data={"scope": "fax-opening-week.v1"})
        assert not _http(viewer)["public_events"]
        head = _save(url, view)
    receipt, = view["state"]["receipts"]
    entry = receipt["result"]["entry"]
    assert entry["schema_version"] == "fax_opening_week.v1"
    assert entry["main_opening"]["ranking_fingerprint"] is None
    a, b = entry["main_closures"]
    assert (a["event_id"], b["event_id"]) == ("FAX-ACCEPT-WT-009", "FAX-ACCEPT-WT-010")
    assert a["ranking_fingerprint"] == b["ranking_fingerprint"] == canonical_hash(view["state"]["rankings"][0])
    assert a["ranking_authority_fingerprint"] != b["ranking_authority_fingerprint"]
    resolved = NativeEntryResolution.model_validate_json(json.dumps(entry["validation"]))
    batch = resolved.to_validated_entry_slot().to_submission_batch()
    assert entry["submission_batch_fingerprint"] == batch.fingerprint
    q = [s for s in batch.submissions if s.event_id == "FAX-ACCEPT-WT-008"]
    m = [s for s in batch.submissions if s.event_id == "FAX-ACCEPT-WT-011"]
    assert len(m) == entry["main_opening"]["application_count"] > 0
    assert len(q) == entry["qualification_count"] > 0
    assert len(m) + len(q) == len(batch.submissions)
    assert all(s.entry_window == "qualification" for s in q)
    assert all(s.entry_window == "main" for s in m)
    assert all(s.submission_week.ordinal == 0 for s in batch.submissions)
    field = entry["field"]
    assert len(field["direct_main_player_ids"]) == 26 and len(field["qualification_player_ids"]) == 24
    assert 50 + len(field["below_qualification_cut_player_ids"]) == entry["main_count"] + len(q)
    assert "opening_entry_required:W1" not in view["transition_blockers"]
    event, = _http(viewer)["public_events"]
    assert event == entry["opening_public_event"]
    assert event["announced_edition_ids"] == ["FAX-ACCEPT-WT-012"]
    assert event["week"]["week"] == 1 and event["main_open"]["week"] == 2 and event["play_week"]["week"] == 9
    assert "ranking" not in json.dumps(event) and "player_id" not in json.dumps(event)
    digest = canonical_hash(receipt)
    print("Joint W1", head, "008 Q", len(q), "009 + 010", a["archived_main_count"], b["archived_main_count"],
          "011 Main", len(m), "012 public", event["name"], digest, flush=True)
    if not execute:
        assert prior == digest
        plans = _http(url.removesuffix("/calendar-tour") + "/packages/fax-opening/adoptions?expected_revision_id=" + head)
        assert [p["event_id"] for p in plans] == [f"FAX-ACCEPT-WT-{i:03d}" for i in (1, 2, 3)]
        first = _execute(url, view, "adopt-saved-draw", "first-draw", data=plans[0])
        assert first["state"]["receipts"][0] == receipt
        _save(url, first)
    return head, digest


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
capture = directory / "w1-joint.json"
print("Physical input", scope, head)
config = json.loads((root / "fax-test-points-v1.json").read_text())
tables = {r["category"]: r["ranking_points_table"] for r in config["seasons"]["2000/2001"]}
with _restart(root) as server:
    if sys.argv[2] == "play":
        saved, digest = _joint(server, scope, head, execute=True)
        capture.write_text(json.dumps({"head": saved, "digest": digest}))
    else:
        expected = json.loads(capture.read_text())
        assert head == expected["head"]
        _joint(server, scope, head, execute=False, prior=expected["digest"])
