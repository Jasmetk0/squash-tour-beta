"""Real HTTP/SQLite: a proven oversize admission miss is still a strict read."""

import sqlite3

import pytest

from beta_engine.infrastructure.db import native_fork_source_projection as projection, saved_v2_store
from tests.api.test_calendar_global_slots import copy_database
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke


def _physical(path):
    with sqlite3.connect(path) as db:
        return {name: db.execute(f"SELECT * FROM {name} ORDER BY 1, 2").fetchall()
                for name in ("branch_saved_revisions", "saved_revision_nodes",
                             "branch_revision_audit_events", "branch_working_drafts",
                             "calendar_player_sporting_checkpoints", "calendar_tour_authorities")}


def test_authenticated_oversize_reads_match_original_and_reject_corrupt_head(
    tmp_path, prepared_slots_v2, monkeypatch,
):
    path = tmp_path / "oversize-inspect.db"
    copy_database(prepared_slots_v2, path)
    monkeypatch.setattr(projection, "MAX_GLOBAL_TOUR_BYTES", 512)
    monkeypatch.setattr(projection, "MAX_LIVE_COMPONENT_BYTES", 512)
    original = projection._decoded_checkpoint_exceeds_budget
    used = []
    admissions = []
    original_admission = projection.decoded_global_checkpoint_component

    def observe_admission(repository, component, **kwargs):
        text = kwargs.get("_component_text")
        admissions.append((kwargs.get("_decoded_saved_json"),
                           len(text) if type(text) is str else None))
        return original_admission(repository, component, **kwargs)

    monkeypatch.setattr(projection, "decoded_global_checkpoint_component", observe_admission)

    def observe(component, limit):
        result = original(component, limit)
        used.append(result)
        return result

    monkeypatch.setattr(projection, "_decoded_checkpoint_exceeds_budget", observe)

    def both(server, *, require_bound=False):
        before = _physical(path)
        used.clear()
        admissions.clear()
        actual = inspect(server)
        assert admissions, "warm read never reached checkpoint admission"
        assert all(enabled for enabled, _ in admissions)
        without_text = sum(length is None for _, length in admissions)
        assert len(used) == without_text, (admissions, used)
        assert all(used), "fixture without a proven span must exceed the reduced cache limit"
        assert all(length is None or length > projection.MAX_GLOBAL_TOUR_BYTES
                   for _, length in admissions)
        if require_bound:
            assert any(used), "fixture must exercise the actual bound, not only a proven span"
        with monkeypatch.context() as disabled:
            disabled.setattr(projection, "_decoded_checkpoint_exceeds_budget", lambda *args: False)
            assert inspect(server) == actual
        assert _physical(path) == before
        return actual

    with ApiServer(database_url=f"sqlite:///{path}") as server:
        inspect(server)
        saved = both(server, require_bound=True)
        assert saved["saved"]
        assert both(server, require_bound=True) == saved
        week = saved["state"]["week"]
        execute(server, command(saved, "create-edition", name="admission:create", data={
            "schema_version": "calendar_tournament_edition.v2", "simulation_seed": 17,
            "edition_id": "admission-late", "name": "Admission late",
            "week": {**week, "week": week["week"] + 2},
            "announcement_week": {**week, "week": week["week"] + 1},
            "start_slot": 1, "main_entrant_count": 4, "ranked": True, "validity_weeks": 52,
            "point_table": {"champion": 100, "finalist": 60, "semifinal": 30},
        }))
        assert not both(server)["saved"]
        save_tour(server)
        final = both(server)
        assert final["saved"]
        assert both(server) == final

    with ApiServer(database_url=f"sqlite:///{path}") as restarted:
        assert inspect(restarted) == final
        assert both(restarted) == final
        with sqlite3.connect(path) as db:
            stored, = db.execute(
                "SELECT payload_json FROM branch_saved_revisions WHERE revision_id=?",
                (final["saved_head_revision_id"],),
            ).fetchone()
            root, _ = saved_v2_store.parse_envelope(stored, run_id="run")
            trigger, = db.execute(
                "SELECT sql FROM sqlite_master WHERE type='trigger' AND name='saved_revision_nodes_no_update'"
            ).fetchone()
            # Out-of-band damage in the disposable test DB only. Restore DDL
            # before the real reader runs; do not weaken production triggers.
            db.execute("DROP TRIGGER saved_revision_nodes_no_update")
            changed = db.execute("UPDATE saved_revision_nodes SET body=body || ' ' WHERE run_id=? AND digest=?",
                                 ("run", root))
            assert changed.rowcount == 1
            db.execute(trigger)
        before = _physical(path)
        status, body = _request("GET", tour_url(restarted))
        assert status == 409
        assert body["detail"] == {"code": "calendar_tour_conflict",
                                  "message": f"v2 node {root[:12]} does not match its digest"}
        with monkeypatch.context() as disabled:
            disabled.setattr(projection, "_decoded_checkpoint_exceeds_budget", lambda *args: False)
            assert _request("GET", tour_url(restarted)) == (status, body)
        assert _physical(path) == before
