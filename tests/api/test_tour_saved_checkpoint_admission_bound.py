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
    original_verdict = projection._admission_verdict
    used = []
    remembered = []
    admissions = []
    original_admission = projection.decoded_global_checkpoint_component

    def observe_admission(repository, component, **kwargs):
        text = kwargs.get("_component_text")
        admissions.append((kwargs.get("_decoded_saved_json"),
                           len(text) if type(text) is str else None,
                           type(kwargs.get("_exact_input")) is tuple))
        return original_admission(repository, component, **kwargs)

    monkeypatch.setattr(projection, "decoded_global_checkpoint_component", observe_admission)

    def observe(component, limit):
        result = original(component, limit)
        used.append(result)
        return result

    def observe_verdict(repository, key):
        result = original_verdict(repository, key)
        remembered.append(result)
        return result

    monkeypatch.setattr(projection, "_decoded_checkpoint_exceeds_budget", observe)
    monkeypatch.setattr(projection, "_admission_verdict", observe_verdict)

    def both(server, *, decided_by=None, forget=False):
        before = _physical(path)
        if forget:
            repository = server.app.state.runtime.repository
            with repository._revision_validation_lock:
                getattr(repository, "_checkpoint_admission_verdicts", {}).clear()
        used.clear()
        remembered.clear()
        admissions.clear()
        actual = inspect(server)
        assert admissions, "warm read never reached checkpoint admission"
        assert all(enabled for enabled, _, _ in admissions)
        without_text = [exact for _, length, exact in admissions if length is None]
        # The physical HEAD signature reaches every authenticated span-less read.
        assert all(without_text), admissions
        # Each span-less admission is decided by the actual lower bound or by a
        # verdict remembered for exactly the same physical Saved bytes.
        assert len(used) + sum(result is True for result in remembered) == len(without_text), (
            admissions, used, remembered)
        assert all(used), "fixture without a proven span must exceed the reduced cache limit"
        assert all(result is not False for result in remembered)
        assert all(length is None or length > projection.MAX_GLOBAL_TOUR_BYTES
                   for _, length, _ in admissions)
        if decided_by == "bound":
            assert used and not any(remembered), (used, remembered)
        elif decided_by == "verdict":
            assert not used and any(remembered), (used, remembered)
        with monkeypatch.context() as original_path:
            # Original admission: no lower bound and no remembered verdict.
            original_path.setattr(projection, "_decoded_checkpoint_exceeds_budget", lambda *args: False)
            original_path.setattr(projection, "_admission_verdict", lambda *args: None)
            original_path.setattr(projection, "_remember_admission_verdict", lambda *args: None)
            assert inspect(server) == actual
        assert _physical(path) == before
        return actual

    with ApiServer(database_url=f"sqlite:///{path}") as server:
        # First read of the process: an exact proven span or the actual bound.
        saved = both(server)
        assert saved["saved"]
        # Repeated reads of the same physical HEAD reuse only that verdict.
        assert both(server, decided_by="verdict") == saved
        # Without a remembered verdict and without a span, the bound decides.
        assert both(server, decided_by="bound", forget=True) == saved
        assert both(server, decided_by="verdict") == saved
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
        # This small just-written HEAD stays proven, so its exact span decides.
        assert both(server) == final

    with ApiServer(database_url=f"sqlite:///{path}") as restarted:
        # A new process remembers nothing; its first read decides again.
        assert both(restarted) == final
        assert both(restarted, decided_by="verdict") == final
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
            disabled.setattr(projection, "_admission_verdict", lambda *args: None)
            assert _request("GET", tour_url(restarted)) == (status, body)
        assert _physical(path) == before
