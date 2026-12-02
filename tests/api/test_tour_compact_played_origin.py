"""Real Saved v2 HTTP/SQLite regression for compact historical origin inputs."""

import sqlite3

import pytest

from beta_engine.infrastructure.db import calendar_tour, saved_v2_store
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke


def _compact_keys(repo):
    with repo._revision_validation_lock:
        return [k for k in getattr(repo, "_origin_projection_values", {})
                if calendar_tour._is_compact_played_origin(k)]


def test_changed_draft_compact_origins_equal_uncached_and_reject_physical_corruption(
    tmp_path, prepared_slots_v2, monkeypatch,
):
    path = tmp_path / "played-origin.db"
    copy_database(prepared_slots_v2, path)
    calls = []
    original = calendar_tour._origin_inputs

    def counted(row, cache, **kwargs):
        calls.append(row.revision_id)
        return original(row, cache, **kwargs)

    monkeypatch.setattr(calendar_tour, "_origin_inputs", counted)
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        saved = inspect(server)
        played = [e["played_saved_head"] for e in saved["state"]["editions"]
                  if e.get("played_saved_head") and e.get("canonical_binding") is None]
        assert played, "fixture must have played historical Editions"
        repo = server.app.state.runtime.repository
        week = saved["state"]["week"]
        execute(server, command(saved, "create-edition", name="compact:create", data={
            "schema_version": "calendar_tournament_edition.v2", "simulation_seed": 17,
            "edition_id": "compact-late", "name": "Compact late",
            "week": {**week, "week": week["week"] + 2},
            "announcement_week": {**week, "week": week["week"] + 1},
            "start_slot": 1, "main_entrant_count": 4, "ranked": True, "validity_weeks": 52,
            "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
        }))
        draft = inspect(server)
        assert not draft["saved"] and _compact_keys(repo)
        calls.clear()
        assert inspect(server) == draft
        compact_calls = len(calls)

        # Original behavior: no compact cross-request input may exist.
        with monkeypatch.context() as disabled:
            disabled.setattr(calendar_tour, "_MAX_RETAINED_PLAYED_ORIGIN_BYTES", 0)
            with repo._revision_validation_lock:
                for key in list(repo._origin_projection_values):
                    if calendar_tour._is_compact_played_origin(key):
                        repo._origin_projection_values.pop(key)
            calls.clear()
            assert inspect(server) == draft
            assert len(calls) > compact_calls
            assert not _compact_keys(repo)

        save_tour(server)
        final = inspect(server)
        assert final["saved"]
    with ApiServer(database_url=f"sqlite:///{path}") as restarted:
        assert inspect(restarted) == final
        # Exercise a second changed Draft on the restarted process so the
        # cross-request compact inputs are certainly warm before corruption.
        week = final["state"]["week"]
        execute(restarted, command(final, "create-edition", name="compact:restart-create", data={
            "schema_version": "calendar_tournament_edition.v2", "simulation_seed": 19,
            "edition_id": "compact-restart", "name": "Compact restart",
            "week": {**week, "week": week["week"] + 3},
            "announcement_week": {**week, "week": week["week"] + 2},
            "start_slot": 1, "main_entrant_count": 4, "ranked": True, "validity_weeks": 52,
            "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
        }))
        assert not inspect(restarted)["saved"]
        assert any(k[3] == played[0] for k in _compact_keys(restarted.app.state.runtime.repository))
        # The real physical Saved v2 node of an earlier played origin is
        # changed after a successful read. No retained decode can authorize it.
        with sqlite3.connect(path) as db:
            stored, = db.execute(
                "SELECT payload_json FROM branch_saved_revisions WHERE revision_id=?",
                (played[0],),
            ).fetchone()
            root, _ = saved_v2_store.parse_envelope(stored, run_id="run")
            sql = "UPDATE saved_revision_nodes SET body=body || ' ' WHERE run_id=? AND digest=?"
            with pytest.raises(sqlite3.IntegrityError, match="insert-only"):
                db.execute(sql, ("run", root))
            # Deliberately simulate out-of-band damage in THIS disposable copy.
            # Restore the actual trigger before asking the production reader
            # to authenticate the corrupted bytes; never change engine DDL.
            trigger, = db.execute(
                "SELECT sql FROM sqlite_master WHERE type='trigger' AND name='saved_revision_nodes_no_update'"
            ).fetchone()
            expected_trigger = (
                "CREATE TRIGGER saved_revision_nodes_no_update BEFORE UPDATE ON "
                "saved_revision_nodes BEGIN SELECT RAISE(ABORT, 'saved_revision_nodes is insert-only'); END"
            )
            assert trigger == expected_trigger
            db.execute("DROP TRIGGER saved_revision_nodes_no_update")
            result = db.execute(sql, ("run", root))
            assert result.rowcount == 1
            db.execute(expected_trigger)
            assert db.execute(
                "SELECT sql FROM sqlite_master WHERE type='trigger' AND name='saved_revision_nodes_no_update'"
            ).fetchone() == (trigger,)
        status, body = _request("GET", tour_url(restarted))
        assert status == 409, (status, body)
        assert body["detail"] == {
            "code": "calendar_tour_conflict",
            "message": f"v2 node {root[:12]} does not match its digest",
        }
