"""Cold signed W2 owners retain the Health inputs used before W3 backfill."""

import json
from copy import deepcopy

import pytest
from sqlalchemy import select

from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.run_revisions import saved_revision_content_hash
from beta_engine.infrastructure.db import calendar_native_competition as competition
from beta_engine.infrastructure.db.models import BranchSavedRevisionModel
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import inspect, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke


def _owners(session):
    owners = {}
    for row in session.scalars(select(BranchSavedRevisionModel).order_by(BranchSavedRevisionModel.sequence)):
        content = json.loads(row.payload_json)["content"]
        tour = content.get("calendar_tour_authority", {}).get("state", {})
        if tour.get("schema_version") == "calendar_tour_authority.v5":
            owners[tour["receipts"][-1]["command_id"]] = (row, content)
    return owners


def _rehash(row, body):
    row.payload_json = json.dumps(body, sort_keys=True, separators=(",", ":"))
    row.content_hash = saved_revision_content_hash(
        revision_id=row.revision_id, run_id=row.run_id, branch_id=row.branch_id,
        sequence=row.sequence, parent_revision_id=row.parent_revision_id,
        kind=row.kind, payload_schema_version=row.payload_schema_version,
        payload=body, change_summary=json.loads(row.change_summary_json),
    )


def test_cold_w2_reuses_only_an_authenticated_pre_backfill_owner(tmp_path, prepared_slots_w52, monkeypatch):
    seed, expected = prepared_slots_w52
    path = tmp_path / "verified.db"
    copy_database(seed, path)
    calls = []
    authenticate = competition.authenticated_global_prefix

    def observe(payload, checkpoint, state, prefix):
        accepted = authenticate(payload, checkpoint, state, prefix)
        if state.receipts[-1].command_id == "parallel-b:create":
            calls.append(accepted)
        return accepted

    monkeypatch.setattr(competition, "authenticated_global_prefix", observe)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        repo = server.app.state.runtime.repository
        with repo._session_factory() as session:
            owners = _owners(session)
            parent, before = owners["parallel-a:create"]
            successor, after = owners["parallel-b:create"]
            _, later = owners["week-3"]
            assert successor.parent_revision_id == parent.revision_id
            tour = after["calendar_tour_authority"]["state"]
            assert tour["week"]["week"] == 2
            assert tour["receipts"][-1]["request"]["command"]["expected_saved_head"] == parent.revision_id
            assert tour["receipts"][:-1] == before["calendar_tour_authority"]["state"]["receipts"]
            assert after["player_health_state"] == before["player_health_state"]
            health = before["player_health_state"]["states"]
            assert len(health) == 1
            backfilled = later["player_health_state"]["states"]
            assert backfilled[:1] == health and backfilled[1]["week"]["week"] == 2
            transition = later["calendar_tour_authority"]["state"]["receipts"][-1]
            assert transition["result"]["impact"]["source_health_state_count"] == 1
        assert inspect(server) == expected
        assert len(calls) == 1 and calls[0] is not None
        parent_tour, parent_checkpoint = calls[0]
        assert parent_tour.fingerprint == before["calendar_tour_authority"]["fingerprint"]
        assert parent_checkpoint.fingerprint == before["calendar_player_sporting_checkpoint"]["fingerprint"]

    # Explicitly lose the optimization on a fresh repository. The independent
    # replay must return the entire same response, not just the same slot number.
    monkeypatch.setattr(competition, "authenticated_global_prefix", lambda *args: None)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        assert inspect(server) == expected


@pytest.mark.parametrize("target", ["health", "command", "owner"])
def test_w2_rehashed_ancestor_is_still_checked(tmp_path, prepared_slots_w52, target):
    seed, expected = prepared_slots_w52
    path = tmp_path / "mutated.db"
    copy_database(seed, path)
    url = f"sqlite:///{path}"
    with ApiServer(database_url=url) as server:
        assert inspect(server) == expected
        repo = server.app.state.runtime.repository
        with repo._session_factory.begin() as session:
            owners = _owners(session)
            row, _ = owners["parallel-b:create"]
            original = row.payload_json, row.content_hash
            revision_id = row.revision_id
            body = json.loads(row.payload_json)
            if target == "health":
                component = body["content"]["player_health_state"]
                component["states"][0]["source_initial_world_fingerprint"] = "0" * 64
                component["fingerprint"] = canonical_hash(component["states"])
            else:
                component = body["content"]["calendar_tour_authority"]
                receipts = component["state"]["receipts"]
                if target == "command":
                    receipts[-2]["request"]["command"]["seed"] += 1
                else:
                    receipts[-1]["request"]["command"]["expected_saved_head"] = owners["week-3"][0].revision_id
                component["fingerprint"] = canonical_hash(component["state"])
            _rehash(row, body)
            assert row.content_hash != original[1]
        assert _request("GET", tour_url(server))[0] == 409
    with ApiServer(database_url=url) as server:
        assert _request("GET", tour_url(server))[0] == 409
        with server.app.state.runtime.repository._session_factory.begin() as session:
            row = session.get(BranchSavedRevisionModel, revision_id)
            row.payload_json, row.content_hash = original
        assert inspect(server) == expected


def test_w2_historical_probe_rejects_near_misses(tmp_path, prepared_slots_w52, monkeypatch):
    """Test the optional proof using inputs captured from a real cold lineage."""
    from beta_engine.infrastructure.db.canonical_text import verify_canonical_text

    seed, expected = prepared_slots_w52
    path = tmp_path / "proof.db"
    copy_database(seed, path)
    original = competition.historical_edition_prefix
    checked = []

    def probe(parent, payload, proofs, *, parent_proof, payload_proof):
        def attempt(body, *, left=parent_proof, right=payload_proof):
            return original(parent, body, proofs, parent_proof=left, payload_proof=right)

        accepted = attempt(payload)
        if accepted is None:
            return None
        assert attempt(payload, left=None) is None
        assert attempt(payload, right=None) is None
        for target in ("health", "inherited", "append"):
            altered = deepcopy(payload)
            content = altered["content"]
            if target == "health":
                part = content["player_health_state"]
                part["states"][0]["audit_reason"] += " changed"
                part["fingerprint"] = canonical_hash(part["states"])
            else:
                part = content["calendar_tour_authority"]
                index = -2 if target == "inherited" else -1
                part["state"]["receipts"][index]["request"]["command"]["seed"] += 1
                part["fingerprint"] = canonical_hash(part["state"])
            # Prove the changed text itself, not the original snapshot.
            raw = json.dumps(altered, sort_keys=True, separators=(",", ":"))
            fresh = verify_canonical_text(raw)
            assert fresh is not None
            assert attempt(altered, right=fresh) is None, target

        # A frozen model may still have mutable nested dictionaries. Its
        # replay-scoped fingerprint may have been memoized before this edit.
        command = accepted[1].receipts[-1].request["command"]
        saved = command["seed"]
        try:
            command["seed"] += 1
            assert attempt(payload) is None, "cached parent command changed"
        finally:
            command["seed"] = saved
        checked.append(parent.revision_id)
        return accepted

    monkeypatch.setattr(competition, "historical_edition_prefix", probe)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        assert inspect(server) == expected
    assert len(checked) == 1
