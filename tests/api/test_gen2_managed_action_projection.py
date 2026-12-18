"""Real authenticated Managed HTTP witness using only a disposable signed career."""

import json
import os
from hashlib import sha256

from tests.api.test_gen2_managed_profiles import SNAPSHOT, _operate
from tests.support.gen2_managed import call, create, route, serve_managed


def _durable_bytes(database):
    # The SQLite shared-memory WAL index is ephemeral and may be touched by
    # readers. The database and WAL themselves must not change.
    paths = (database, database.with_name(database.name + "-wal"))
    return tuple(sha256(path.read_bytes()).hexdigest() if path.exists() else None for path in paths)


def _assert_wire_parity(full, action):
    expected = full.json()
    assert expected.pop("schema_version") == "calendar_tour_inspection.v1"
    state = expected.pop("state")
    current_ranking = state["rankings"][-1]
    skipped = {"schema_version", "rankings", "receipts", "transitions"}
    assert skipped <= state.keys()
    assert action.json() == {
        **expected,
        "schema_version": "gen2_calendar_tour_action_inspection.v1",
        "action_state": {key: value for key, value in state.items() if key not in skipped},
        "current_ranking": current_ranking,
    }
    assert full.headers[SNAPSHOT]
    assert action.headers.get_all(SNAPSHOT) == full.headers.get_all(SNAPSHOT) == [full.headers[SNAPSHOT]]
    assert action.headers["Cache-Control"] == full.headers["Cache-Control"] == "no-store"
    return expected, state


def test_signed_managed_action_inspection_retains_live_authority_and_never_writes(tmp_path, tmp_path_factory):
    root = tmp_path / "owned"
    with serve_managed(root) as (client, _, _):
        run = create(client, "Action projection witness", "synthetic-w52-two-round-q-v1", "action-projection")
        url = route(run, "calendar-tour")
        compact = url + "/action-inspection"
        baseline = call(client, "GET", url, 200)
        database, = root.rglob("career.sqlite")
        before = _durable_bytes(database)
        result = call(client, "GET", compact, 200)
        full, _ = _assert_wire_parity(baseline, result)
        assert full["branch_id"] == run["branch_id"] and full["run_id"] == run["run_id"]
        assert full["saved_head_revision_id"] and full["saved"]
        assert full["checkpoint_fingerprint"] and full["tour_fingerprint"]

        # Both routes reach the same current authority without a write.
        preview = {
            "action": "transition",
            "command_id": "action-projection-preview-only",
            "expected_saved_head": result.json()["saved_head_revision_id"],
            "expected_checkpoint_fingerprint": result.json()["checkpoint_fingerprint"],
            "expected_tour_fingerprint": result.json()["tour_fingerprint"],
            "operator_label": "Admin",
            "audit_reason": "Verify read projection binds the ordinary review path",
            "data": {},
            "edition_id": None,
            "seed": 231,
        }
        def review(token):
            return call(client, "POST", url + "/preview", 200, data=preview, snapshot=token)
        normal_review = review(baseline.headers[SNAPSHOT])
        action_review = review(result.headers[SNAPSHOT])
        assert normal_review.json() == action_review.json()
        assert action_review.json()["preview_fingerprint"]
        assert action_review.headers[SNAPSHOT] == result.headers[SNAPSHOT]

        for invalid in ("?revision=other", "?projection=full&projection=action"):
            rejected = call(client, "GET", compact + invalid, 422)
            assert SNAPSHOT not in rejected.headers
        assert SNAPSHOT not in call(client, "POST", compact, 404, data={}).headers
        assert SNAPSHOT not in call(
            client, "GET", compact.replace(run["branch_id"], "other-branch"), 404
        ).headers
        assert call(client, "GET", url, 200).text == baseline.text
        assert _durable_bytes(database) == before

        # One explicit setup Execute creates substantive ranking/transition
        # history and a dirty Draft. The second pair of reads remains inert.
        _operate(client, url, "action-projection-draft-fixture", "transition")
        draft = call(client, "GET", url, 200)
        before = _durable_bytes(database)
        projected_draft = call(client, "GET", compact, 200)
        dirty, state = _assert_wire_parity(draft, projected_draft)
        assert len(state["rankings"]) >= 2 and state["transitions"]
        assert dirty["draft_version"] > full["draft_version"] and not dirty["saved"]
        assert dirty["saved_head_revision_id"] == full["saved_head_revision_id"]
        assert draft.headers[SNAPSHOT] != baseline.headers[SNAPSHOT]
        assert call(client, "GET", url, 200).text == draft.text
        assert _durable_bytes(database) == before

    # Optional bridge for the independent TypeScript decoder. Only capture the
    # actual HTTP text and header from this disposable, asserted fixture, and
    # only after the signed SQLite witness and server shutdown succeeded.
    if os.environ.get("SQUASH_CAPTURE_SYNTHETIC_ACTION_WIRE") == "1":
        capture = {
            "scope": {"run": run["run_id"], "branch": run["branch_id"]},
            "clean": {"body": result.text, "snapshot": result.headers[SNAPSHOT]},
            "dirty": {"body": projected_draft.text, "snapshot": projected_draft.headers[SNAPSHOT]},
        }
        destination = tmp_path_factory.getbasetemp() / "managed-action-wire.json"
        with destination.open("x", encoding="utf-8") as output:
            json.dump(capture, output, ensure_ascii=False)
