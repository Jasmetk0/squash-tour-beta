"""V2: a storage fault never promises a rollback after the request committed.

Real HTTP/SQLite. Save commits its revision and then still reads (its audit
trail and Run state); a memory or lock failure there used to be answered with
"rolled back ... repeat the same command" although the Save had taken effect.
"""

from __future__ import annotations

import sqlite3

import pytest
from sqlalchemy import event

from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_storage_fault_resilience_http import (
    _execute_request,
    _save_request,
    call,
    deterministic_ids,
    history,
    prepared,  # noqa: F401 - module-scoped prepared database fixture
)
from tests.api.test_calendar_tour_flow import tour_url
from tests.support.storage_faults import compact_copy, engine_of, integrity

pytestmark = [pytest.mark.pr_critical, pytest.mark.smoke]

_WRITES = ("INSERT", "UPDATE", "DELETE")


def _busy():
    exc = sqlite3.OperationalError("database is locked")
    exc.sqlite_errorcode, exc.sqlite_errorname = 5, "SQLITE_BUSY"
    return exc


class _AfterWriteCommit:
    """Raise once at the first statement after a write transaction committed."""

    def __init__(self, engine, make_error):
        self.make_error, self.wrote, self.committed, self.fired = make_error, False, False, False
        event.listen(engine, "before_cursor_execute", self.before)
        event.listen(engine, "commit", self.commit)

    def before(self, _conn, _cursor, statement, *_args):
        if self.committed and not self.fired:
            self.fired = True
            raise self.make_error()
        if statement.lstrip().upper().startswith(_WRITES):
            self.wrote = True

    def commit(self, _conn):
        if self.wrote:
            self.committed = True


def _saved_count(server):
    return len(history(server)["saved_revisions"])


def _unsaved_database(prepared, tmp_path, monkeypatch):  # noqa: F811
    database = tmp_path / "unsaved.db"
    compact_copy(prepared, database)
    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        assert call("POST", tour_url(server) + "/execute", _execute_request(server, "v2-match"))[0] == 201
    return database


# A SQLite fault after the commit replaces its rollback promise with "committed";
# a raw MemoryError already asks for verification (owner rule, #2040).
@pytest.mark.parametrize(
    ("make_error", "code", "outcome", "advice"),
    [
        (MemoryError, "memory_exhausted", "unknown_verify_after_restart", "Verify the current state"),
        (_busy, "storage_busy", "committed_before_failure_verify_state", "Do not repeat it blindly"),
    ],
    ids=["memory", "busy"],
)
def test_fault_after_save_committed_never_promises_rollback(prepared, tmp_path, monkeypatch, make_error, code, outcome, advice):  # noqa: F811
    database = _unsaved_database(prepared, tmp_path, monkeypatch)
    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        before = _saved_count(server)
        body = _save_request(server)
        injector = _AfterWriteCommit(engine_of(server), make_error)
        status, result, headers = call("POST", tour_url(server) + "/save", body)
        assert injector.fired
        assert status == 503, result
        detail = result["detail"]
        assert detail["code"] == code
        assert detail["failed_operation"] == outcome, detail
        assert detail["retryable"] is False and "Retry-After" not in headers
        assert "rolled back" not in detail["message"] and advice in detail["message"]
        # The truth the response now admits: the Save did take effect, once.
        assert _saved_count(server) == before + 1
        status, result, _ = call("POST", tour_url(server) + "/save", body)
        assert status == 409, result
        assert _saved_count(server) == before + 1
    assert integrity(database) == [("ok",)]


def _sqlite_busy():
    exc = sqlite3.OperationalError("database is locked")
    exc.sqlite_errorcode, exc.sqlite_errorname = 5, "SQLITE_BUSY"
    return exc


# Owner rule (merged with #2040, 95d7180b): only a transaction-scoped SQLite
# failure may promise rollback; a raw MemoryError discloses no write phase, so
# it asks for verification even before anything was committed.
@pytest.mark.parametrize(("fault", "status", "outcome", "retryable"), [
    (_sqlite_busy, 503, "not_committed_rolled_back", True),
    (MemoryError, 503, "unknown_verify_after_restart", False),
])
def test_fault_before_commit_never_claims_a_commit(prepared, tmp_path, monkeypatch, fault, status, outcome, retryable):  # noqa: F811
    database = _unsaved_database(prepared, tmp_path, monkeypatch)
    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        before = _saved_count(server)
        body = _save_request(server)
        fired = []

        def first_write(_conn, _cursor, statement, *_args):
            if not fired and statement.lstrip().upper().startswith(_WRITES):
                fired.append(statement)
                raise fault()

        event.listen(engine_of(server), "before_cursor_execute", first_write)
        answer, result, _ = call("POST", tour_url(server) + "/save", body)
        event.remove(engine_of(server), "before_cursor_execute", first_write)
        assert answer == status and result["detail"]["failed_operation"] == outcome, result
        assert result["detail"]["retryable"] is retryable
        assert _saved_count(server) == before
        assert call("POST", tour_url(server) + "/save", body)[0] == 201
        assert _saved_count(server) == before + 1


def test_failed_commit_itself_is_not_counted_as_committed(prepared, tmp_path, monkeypatch):  # noqa: F811
    """Synthetic (labelled): the DBAPI COMMIT reports SQLITE_FULL and rolls back."""
    database = _unsaved_database(prepared, tmp_path, monkeypatch)
    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        before = _saved_count(server)
        body = _save_request(server)
        dialect = engine_of(server).dialect
        original = dialect.do_commit
        state = {"armed": True, "wrote": set()}

        def mark_write(conn, _cursor, statement, *_args):
            if statement.lstrip().upper().startswith(_WRITES):
                state["wrote"].add(id(conn.connection.driver_connection))

        def failing_commit(dbapi_connection):
            raw = getattr(dbapi_connection, "driver_connection", dbapi_connection)
            if state["armed"] and id(raw) in state["wrote"]:
                state["armed"] = False
                raw.rollback()
                exc = sqlite3.OperationalError("database or disk is full")
                exc.sqlite_errorcode, exc.sqlite_errorname = 13, "SQLITE_FULL"
                raise exc
            return original(dbapi_connection)

        event.listen(engine_of(server), "before_cursor_execute", mark_write)
        monkeypatch.setattr(dialect, "do_commit", failing_commit)
        status, result, _ = call("POST", tour_url(server) + "/save", body)
        monkeypatch.setattr(dialect, "do_commit", original)
        event.remove(engine_of(server), "before_cursor_execute", mark_write)
        assert not state["armed"]
        assert status == 507, result
        assert result["detail"]["failed_operation"] == "not_committed_rolled_back", result
        assert _saved_count(server) == before
        assert call("POST", tour_url(server) + "/save", body)[0] == 201


def test_online_integrity_checks_run_one_at_a_time_and_are_bounded(prepared, tmp_path, monkeypatch):  # noqa: F811
    import threading

    from beta_engine.api.routers import admin_storage_health

    database = tmp_path / "health.db"
    compact_copy(prepared, database)
    entered, release = threading.Event(), threading.Event()
    real = admin_storage_health._bounded_inspection

    def slow(database_path, integrity):
        entered.set()
        assert release.wait(30)
        return real(database_path, integrity)

    monkeypatch.setattr(admin_storage_health, "_bounded_inspection", slow)
    url_quick = "/admin/storage/health?integrity=quick"
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        first = {}
        worker = threading.Thread(target=lambda: first.update(response=call("GET", server.base_url + url_quick)))
        worker.start()
        assert entered.wait(30)
        status, result, _ = call("GET", server.base_url + "/admin/storage/health?integrity=full")
        assert status == 409 and result["detail"]["code"] == "storage_check_in_progress", result
        assert call("GET", server.base_url + "/admin/storage/health")[0] == 200  # cheap report never waits
        release.set()
        worker.join(30)
        status, report, _ = first["response"]
        assert status == 200 and report["integrity"]["ok"] is True, report
        assert admin_storage_health.ONLINE_INTEGRITY_BUDGET_SECONDS > 0
        status, report, _ = call("GET", server.base_url + url_quick)  # the lock was released
        assert status == 200 and report["integrity"]["ok"] is True
