"""Real Saved v2 HTTP/SQLite Save regression for deferred Tour origin rows.

The staged origin gate of a global Tour Save checks every played historical
Edition against its actual Saved origin. It needs each origin row's identity
and the authenticated digest of its stored text, not the materialized text.
These cases compare the deferred rows with the previous complete row loads,
including rollback before HEAD installation, rollback between installation and
commit, retry and a restart.
"""

from itertools import count
from uuid import NAMESPACE_URL, uuid5

import pytest
from sqlalchemy import event

from beta_engine.infrastructure.db import calendar_tour
from beta_engine.infrastructure.db import native_fork_runtime_state as physical
from beta_engine.infrastructure.db.exact_text_digest import unloaded_column
from beta_engine.infrastructure.db.models import BranchSavedRevisionModel
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.sqlite_reader import read_only_database

pytestmark = pytest.mark.smoke

_TABLES = {
    "revisions": "SELECT revision_id, run_id, branch_id, sequence, parent_revision_id, kind, "
                 "payload_schema_version, content_hash_algorithm, content_hash, payload_json, "
                 "change_summary_json FROM branch_saved_revisions ORDER BY revision_id",
    "audit": "SELECT audit_event_id, run_id, branch_id, saved_revision_id, event_kind, payload_json "
             "FROM branch_revision_audit_events ORDER BY audit_event_id",
    "nodes": "SELECT run_id, digest, body FROM saved_revision_nodes ORDER BY run_id, digest",
    "drafts": "SELECT draft_id, run_id, branch_id, base_revision_id, status, change_count, draft_version, "
              "draft_schema_version, changes_json FROM branch_working_drafts ORDER BY draft_id",
    "branches": "SELECT * FROM run_branches ORDER BY branch_id",
    "viewer": "SELECT run_id, official_branch_id FROM runs ORDER BY run_id",
}


def _tables(path):
    with read_only_database(path) as db:
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
        return {name: db.execute(query).fetchall() for name, query in _TABLES.items()}


def _deterministic_ids(monkeypatch, seed):
    from beta_engine.api import deps

    numbers = count()
    monkeypatch.setattr(deps, "uuid4", lambda: uuid5(NAMESPACE_URL, f"{seed}:{next(numbers)}"))


def _save(server, view):
    return _request("POST", tour_url(server) + "/save", {
        "expected_draft_version": view["draft_version"],
        "expected_calendar_tour_fingerprint": view["tour_fingerprint"],
    })


def _without_timestamps(receipt):
    receipt = {**receipt, "audit_event": dict(receipt["audit_event"]),
               "saved_revision": dict(receipt["saved_revision"])}
    for field in ("audit_event", "saved_revision"):
        assert receipt[field].pop("created_at")
    return receipt


def _run_arm(path, monkeypatch, *, legacy):
    """Two rejected Saves, the successful retry and a restart on one copy."""
    observed = []
    saving = []
    original_authority = calendar_tour._played_origin_authority

    def observe(row, cache, edition_id):
        if saving:
            observed.append((physical._proofs.get() is not None, unloaded_column(row, "payload_json")))
        return original_authority(row, cache, edition_id)

    with monkeypatch.context() as patch:
        _deterministic_ids(patch, "deferred-origin-rows")
        patch.setattr(calendar_tour, "_played_origin_authority", observe)
        if legacy:
            # The previous behaviour: every origin row loads its complete text.
            patch.setattr(calendar_tour, "_origin_source_row",
                          lambda session, revision_id: session.get(BranchSavedRevisionModel, revision_id))
        with ApiServer(database_url=f"sqlite:///{path}") as server:
            saved = inspect(server)
            assert any(e.get("played_saved_head") and e.get("canonical_binding") is None
                       for e in saved["state"]["editions"]), "fixture must have played Editions"
            week = saved["state"]["week"]
            execute(server, command(saved, "create-edition", name="deferred:create", data={
                "schema_version": "calendar_tournament_edition.v2", "simulation_seed": 23,
                "edition_id": "deferred-late", "name": "Deferred late",
                "week": {**week, "week": week["week"] + 2},
                "announcement_week": {**week, "week": week["week"] + 1},
                "start_slot": 1, "main_entrant_count": 4, "ranked": True, "validity_weeks": 52,
                "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
            }))
            dirty = inspect(server)
            assert not dirty["saved"]
            before = _tables(path)

            # 1. A failure inside the staged origin gate, before HEAD installation.
            def reject_in_staged_gate(row, cache, edition_id):
                if physical._proofs.get() is not None:
                    raise ValueError("controlled staged origin failure")
                return observe(row, cache, edition_id)

            saving.append(True)
            with monkeypatch.context() as failing:
                failing.setattr(calendar_tour, "_played_origin_authority", reject_in_staged_gate)
                status, body = _save(server, dirty)
            assert status == 409 and "controlled staged origin failure" in str(body), body
            assert _tables(path) == before
            assert inspect(server) == dirty

            # 2. A late write between HEAD installation and commit.
            repo = server.app.state.runtime.repository

            def damage_flushed_draft(connection, _cursor, statement, _params, _context, _many):
                if statement.startswith("UPDATE run_branches SET saved_head_revision_id"):
                    connection.exec_driver_sql(
                        "UPDATE branch_working_drafts SET change_count=change_count+1 WHERE branch_id='branch'")

            event.listen(repo._engine, "after_cursor_execute", damage_flushed_draft)
            try:
                status, body = _save(server, dirty)
            finally:
                event.remove(repo._engine, "after_cursor_execute", damage_flushed_draft)
            assert status == 409, body
            assert _tables(path) == before
            assert inspect(server) == dirty

            # 3. The unchanged retry succeeds.
            observed.clear()
            status, receipt = _save(server, dirty)
            saving.clear()
            assert status == 201, receipt
            final = inspect(server)
            assert final["saved"] and final["saved_head_revision_id"] == receipt["saved_revision"]["revision_id"]
        with ApiServer(database_url=f"sqlite:///{path}") as restarted:
            assert inspect(restarted) == final
    return _without_timestamps(receipt), final, _tables(path), observed


def test_deferred_origin_rows_keep_save_bytes_rollback_retry_and_restart(
    tmp_path, prepared_slots_v2, monkeypatch,
):
    monkeypatch.setenv("BETA_ENGINE_NEW_RUN_SAVED_STORAGE", "saved_v2")
    candidate_path = tmp_path / "deferred.db"
    legacy_path = tmp_path / "complete-load.db"
    copy_database(prepared_slots_v2, candidate_path)
    copy_database(prepared_slots_v2, legacy_path)

    candidate = _run_arm(candidate_path, monkeypatch, legacy=False)
    legacy = _run_arm(legacy_path, monkeypatch, legacy=True)

    scoped = [unloaded for in_scope, unloaded in candidate[3] if in_scope]
    assert scoped and all(scoped), candidate[3]
    # The comparison arm really loaded complete origin texts in the same gate.
    assert not any(unloaded for in_scope, unloaded in legacy[3] if in_scope), legacy[3]
    assert candidate[0] == legacy[0]
    assert candidate[1] == legacy[1]
    assert candidate[2] == legacy[2]
