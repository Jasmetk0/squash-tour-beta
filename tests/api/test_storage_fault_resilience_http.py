"""Critical storage faults through the real HTTP/SQLite stack.

Every fault is real SQLite behaviour on a disposable database: ``SQLITE_FULL``
from a page limit at the exact current size, ``SQLITE_BUSY`` from an actual
second writer holding the lock. Each failed attempt must leave the database
logically identical and intact, answer with a structured diagnostic instead of
an anonymous 500, and the same command repeated afterwards must produce exactly
the state of an uninterrupted control run (no duplicate or missing sport).
Injected Saved v2 read, archive temporary-space and configuration filesystem
faults are labelled separately.
"""

from __future__ import annotations

import errno
import json
import sqlite3
from contextlib import closing, contextmanager
from types import SimpleNamespace
from urllib import error, request

import pytest

from tests.api.test_calendar_global_slots import ready
from tests.api.test_calendar_tour_flow import command, inspect, tour_url
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.sqlite_seed import SQLiteSeed, finish_seed_server
from tests.support.storage_faults import (
    StorageFaultInjector,
    changed_tables,
    compact_copy,
    engine_of,
    integrity,
    logical_dump,
)

pytestmark = [pytest.mark.pr_critical, pytest.mark.smoke]

HISTORY = "/run-containers/run/branches/branch/saved-revisions"


class Ids:
    """Deterministic engine IDs that a rolled-back attempt may rewind."""

    def __init__(self, start=1):
        self.next = start

    def __call__(self):
        value = self.next
        self.next += 1
        return SimpleNamespace(hex=f"{value:032x}")


@contextmanager
def deterministic_ids(monkeypatch):
    import beta_engine.api.deps as deps

    ids = Ids(start=1_000_000)  # above every ID used while preparing the base
    monkeypatch.setattr(deps, "uuid4", ids)
    yield ids


def call(method, url, payload=None):
    """(status, JSON-or-raw body, headers); never hides a non-JSON error."""
    body = None if payload is None else json.dumps(payload).encode()
    http_request = request.Request(url, data=body, method=method)
    http_request.add_header("content-type", "application/json")
    try:
        with request.urlopen(http_request, timeout=600) as response:
            raw, status, headers = response.read(), response.status, dict(response.headers)
    except error.HTTPError as exc:
        raw, status, headers = exc.read(), exc.code, dict(exc.headers)
    try:
        return status, json.loads(raw) if raw else {}, headers
    except ValueError:
        return status, raw, headers


def without_wall_clock(value):
    if isinstance(value, dict):
        return {k: without_wall_clock(v) for k, v in value.items() if k != "created_at"}
    if isinstance(value, list):
        return [without_wall_clock(v) for v in value]
    return value


def history(server):
    status, body, _ = call("GET", server.base_url + HISTORY)
    assert status == 200, body
    return without_wall_clock(body)


@pytest.fixture(scope="module")
def prepared(storage_fault_seed):
    if not isinstance(storage_fault_seed, SQLiteSeed):
        raise TypeError("Storage fault cases require the immutable W6 seed")
    return storage_fault_seed


def build_storage_fault_seed(directory):
    source, base = directory / "prepared.db", directory / "base.db"
    with pytest.MonkeyPatch.context() as patch:
        from beta_engine.api import deps

        patch.setattr(deps, "uuid4", Ids())
        server = ApiServer(database_url=f"sqlite:///{source}")
        try:
            with server:
                ready(server, 6)
                receipt = inspect(server)
        finally:
            finish_seed_server(server)
    if receipt["saved"] is not True or receipt["run_calendar"]["weeks_per_year"] != 6:
        raise AssertionError("Storage faults require a saved W6 Run")
    compact_copy(source, base)
    return SQLiteSeed.capture(base, expected_head=receipt["saved_head_revision_id"])


def _execute_request(server, name):
    cmd = command(inspect(server), "next-match", name=name)
    status, preview, _ = call("POST", tour_url(server) + "/preview", cmd)
    assert status == 200, preview
    return {"command": cmd, "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True}


def _save_request(server):
    view = inspect(server)
    return {"expected_draft_version": view["draft_version"],
            "expected_calendar_tour_fingerprint": view["tour_fingerprint"]}


def _restore_request(server):
    target = history(server)["saved_revisions"][-2]["revision_id"]
    url = server.base_url + f"{HISTORY}/{target}/restore"
    status, preflight, _ = call("GET", url + "-preflight")
    assert status == 200 and preflight["can_restore"], preflight
    return url, {
        "expected_head_saved_revision_id": preflight["saved_head_revision_id"],
        "expected_draft_version": preflight["draft_version"],
        "expected_current_viewer_branch_id": "branch", "explicit_confirmation": True,
    }


def _operations(server):
    """Execute -> Save -> Restore, each yielding (method, url, body, success status)."""
    yield "POST", tour_url(server) + "/execute", _execute_request(server, "fault-match"), 201
    yield "POST", tour_url(server) + "/save", _save_request(server), 201
    url, body = _restore_request(server)
    yield "POST", url, body, 201


def _final(server):
    view = inspect(server)
    return {"view": view, "history": history(server)}


def test_storage_health_endpoint_is_read_only_and_reports_integrity(prepared, tmp_path):
    database = tmp_path / "health.db"
    compact_copy(prepared, database)
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        before = logical_dump(database)
        status, report, _ = call("GET", server.base_url + "/admin/storage/health?integrity=quick")
        assert status == 200, report
        assert report["schema_version"] == "engine_storage_health.v1"
        assert report["integrity"] == {"mode": "quick", "ok": True, "messages": ["ok"]}
        assert report["sqlite"]["journal_mode"] == "wal"
        assert report["database"]["path"] == str(database.resolve())
        assert report["status"] in {"ok", "warning", "critical"}  # free space is the host's
        assert all(reason["code"].startswith("free_space") for reason in report["reasons"])
        assert call("GET", server.base_url + "/admin/storage/health?integrity=repair")[0] == 422
        assert logical_dump(database) == before


def test_disk_full_during_execute_save_and_restore_rolls_back_and_exact_retry_matches_control(
    prepared, tmp_path, monkeypatch,
):
    control_db, fault_db = tmp_path / "control.db", tmp_path / "fault.db"
    compact_copy(prepared, control_db)
    compact_copy(prepared, fault_db)

    with deterministic_ids(monkeypatch):
        with ApiServer(database_url=f"sqlite:///{control_db}") as server:
            for method, url, body, success in _operations(server):
                status, result, _ = call(method, url, body)
                assert status == success, result
            control = _final(server)

    with deterministic_ids(monkeypatch) as ids:
        with ApiServer(database_url=f"sqlite:///{fault_db}") as server:
            faults = StorageFaultInjector(engine_of(server))
            for method, url, body, success in _operations(server):
                before, mark = logical_dump(fault_db), ids.next
                with faults.full_disk():
                    status, result, _ = call(method, url, body)
                assert status == 507, result
                detail = result["detail"]
                assert detail["code"] == "storage_full"
                assert detail["source"] == "SQLITE_FULL"
                assert detail["failed_operation"] == "not_committed_rolled_back"
                assert detail["retryable"] is False and detail["message_cs"]
                assert changed_tables(before, logical_dump(fault_db)) == set()
                assert integrity(fault_db) == [("ok",)]
                ids.next = mark  # nothing of the failed attempt was committed
                status, result, _ = call(method, url, body)
                assert status == success, result
            assert _final(server) == control


def test_writer_lock_timeout_is_retryable_503_and_the_retry_plays_exactly_once(
    prepared, tmp_path, monkeypatch,
):
    control_db, fault_db = tmp_path / "control.db", tmp_path / "busy.db"
    compact_copy(prepared, control_db)
    compact_copy(prepared, fault_db)
    url_suffix = "/execute"

    with deterministic_ids(monkeypatch):
        with ApiServer(database_url=f"sqlite:///{control_db}") as server:
            body = _execute_request(server, "busy-match")
            status, control_result, _ = call("POST", tour_url(server) + url_suffix, body)
            assert status == 201, control_result
            control = _final(server)

    with deterministic_ids(monkeypatch):
        with ApiServer(database_url=f"sqlite:///{fault_db}") as server:
            body = _execute_request(server, "busy-match")
            faults = StorageFaultInjector(engine_of(server))
            before = logical_dump(fault_db)
            with closing(sqlite3.connect(fault_db, isolation_level=None)) as other_writer:
                other_writer.execute("BEGIN IMMEDIATE")
                with faults.short_writer_wait(150):
                    status, result, headers = call("POST", tour_url(server) + url_suffix, body)
                other_writer.execute("ROLLBACK")
            assert status == 503, result
            assert result["detail"]["code"] == "storage_busy"
            assert result["detail"]["retryable"] is True
            assert headers.get("retry-after") == "5"
            assert changed_tables(before, logical_dump(fault_db)) == set()
            status, retried, _ = call("POST", tour_url(server) + url_suffix, body)
            assert status == 201, retried
            assert retried == control_result
            # An exact repeat after success replays the receipt; no second match.
            assert call("POST", tour_url(server) + url_suffix, body)[:2] == (201, control_result)
            assert _final(server) == control


def _assert_unconfirmed_write(detail, *, code):
    assert detail["code"] == code
    assert detail["failed_operation"] == "unknown_verify_after_restart"
    assert detail["retryable"] is False
    assert "rolled back" not in detail["message"].lower()
    assert "vrácena zpět" not in detail["message_cs"].lower()
    assert "verify" in detail["message"].lower()
    assert "ověřte" in detail["message_cs"].lower()


@pytest.mark.parametrize("after_replace", [False, True])
def test_configuration_disk_full_does_not_claim_rollback_without_transaction_proof(
    tmp_path, monkeypatch, after_replace,
):
    from beta_engine.infrastructure import atomic_json_file
    from tests.api import test_countries_api as countries

    path = tmp_path / "countries.json"
    countries._write_fixture(path)
    payload = countries._base_country_upsert_payload()
    with countries.ApiServer(database_url=f"sqlite:///{tmp_path / 'countries.db'}",
                             countries_config_path=str(path)) as server:
        def full(_file_or_directory):
            raise OSError(errno.ENOSPC, "No space left on device")

        if after_replace:
            monkeypatch.setattr(atomic_json_file, "fsync_directory", full)
        else:
            monkeypatch.setattr(atomic_json_file.os, "fsync", full)
        status, response, headers = call("POST", server.base_url + "/world/countries", payload)
        assert status == 507, response
        names = {country["code"] for country in json.loads(path.read_text())["countries"]}
        assert (payload["code"] in names) is after_replace
        _assert_unconfirmed_write(response["detail"], code="storage_full")
        assert "retry-after" not in {key.lower() for key in headers}


def test_bootstrap_http_fault_after_committed_child_does_not_claim_full_rollback(tmp_path):
    from tests.infrastructure.test_storage_faults import _exhaust_pages, _parent_copies

    db = _parent_copies(tmp_path, ("bootstrap",))["bootstrap"]
    with ApiServer(database_url=f"sqlite:///{db}") as server:
        repository = server.app.state.runtime.repository
        original = repository.replace_next_season_players

        def disk_full(**kwargs):
            if kwargs.get("run_id") == "run-child":
                _exhaust_pages(engine_of(server))
            return original(**kwargs)

        repository.replace_next_season_players = disk_full
        url = server.base_url + "/runs/run-parent/bootstrap-next-season"
        payload = {"child_run_id": "run-child"}
        status, response, _ = call("POST", url, payload)
        assert status == 507, response
        assert repository.get_simulation_run(run_id="run-child") is not None
        assert repository.load_season_state(run_id="run-child") is None
        _assert_unconfirmed_write(response["detail"], code="storage_full")
        repository.replace_next_season_players = original
        status, resumed, _ = call("POST", url, payload)
        assert status == 200 and not resumed["bootstrap"]["already_bootstrapped"], resumed
        assert repository.load_season_state(run_id="run-child") is not None
        status, repeat, _ = call("POST", url, payload)
        assert status == 200 and repeat["bootstrap"]["already_bootstrapped"], repeat


def test_saved_v2_read_io_and_memory_faults_are_not_reported_as_integrity_failures(
    tmp_path, monkeypatch,
):
    """DBAPI-level injection: a node fetch fails while reading a v2 Saved payload."""
    from beta_engine.infrastructure.db import saved_v2_store
    from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE

    monkeypatch.setenv(ENVIRONMENT_VARIABLE, "saved_v2")
    database = tmp_path / "saved-v2-read.db"
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        status, run, _ = call("POST", server.base_url + "/run-containers", {"display_name": "Storage read"})
        assert status == 201, run
        run_id, branch_id = run["run_id"], run["viewer_branch_id"]
        root = server.base_url + f"/run-containers/{run_id}/branches/{branch_id}/saved-revisions"
        status, listed, _ = call("GET", root)
        assert status == 200, listed
        detail_url = root + "/" + listed["saved_revisions"][-1]["revision_id"]
        status, expected, _ = call("GET", detail_url)
        assert status == 200, expected
        original_fetch = saved_v2_store.connection_fetch

        def failing(error_factory):
            def connection_fetch(_connection):
                def fetch(_run_id, _digests):
                    raise error_factory()
                return fetch
            return connection_fetch

        def disk_io_error():
            exc = sqlite3.OperationalError("disk I/O error")
            exc.sqlite_errorcode, exc.sqlite_errorname = 10 | (4 << 8), "SQLITE_IOERR_SHORT_READ"
            return exc

        for factory, code, http_status in (
            (disk_io_error, "storage_io_error", 503),
            (MemoryError, "memory_exhausted", 503),
        ):
            monkeypatch.setattr(saved_v2_store, "connection_fetch", failing(factory))
            status, body, _ = call("GET", detail_url)
            assert status == http_status, body
            assert body["detail"]["code"] == code
            assert "integrity" not in json.dumps(body).lower()
            monkeypatch.setattr(saved_v2_store, "connection_fetch", original_fetch)
            assert call("GET", detail_url)[:2] == (200, expected)

        # Genuine physical tampering still fails closed as an integrity conflict.
        with closing(sqlite3.connect(database)) as connection:
            connection.execute("DROP TRIGGER IF EXISTS saved_revision_nodes_no_update")
            connection.execute("UPDATE saved_revision_nodes SET body = body || ' ' WHERE run_id = ?", (run_id,))
            connection.commit()
        status, body, _ = call("GET", detail_url)
        assert status == 409, body


def test_archive_validation_out_of_temporary_space_is_not_reported_as_an_invalid_archive(
    tmp_path, monkeypatch,
):
    """DBAPI-level SQLITE_FULL on the disposable validation database only."""
    from sqlalchemy import event

    from beta_engine.infrastructure.db import engine as engine_module
    from tests.api.test_run_branch_archive_api import archive_root, export, raw_request

    with ApiServer(database_url=f"sqlite:///{tmp_path / 'source.db'}") as source:
        status, run, _ = call("POST", source.base_url + "/run-containers", {"display_name": "Archived"})
        assert status == 201, run
        raw, _ = export(source, run["run_id"], run["viewer_branch_id"])

    original_create = engine_module.create_sqlite_engine

    def validation_engine_with_full_disk(settings):
        created = original_create(settings)
        if "run-branch-archive-" in settings.url:
            @event.listens_for(created, "before_cursor_execute")
            def _full(_conn, _cursor, statement, *_args):
                # The small archive fits in already allocated pages, so the
                # exhausted temporary volume is injected at the DBAPI level.
                if statement.lstrip().upper().startswith("INSERT"):
                    exc = sqlite3.OperationalError("database or disk is full")
                    exc.sqlite_errorcode, exc.sqlite_errorname = 13, "SQLITE_FULL"
                    raise exc
        return created

    with ApiServer(database_url=f"sqlite:///{tmp_path / 'target.db'}") as target:
        target_before = logical_dump(tmp_path / "target.db")
        monkeypatch.setattr(engine_module, "create_sqlite_engine", validation_engine_with_full_disk)
        status, body = raw_request(archive_root(target) + "/import/preview", raw)
        result = json.loads(body)
        assert status == 409, result
        assert result["detail"]["code"] == "insufficient_temporary_space", result
        assert "invalid_archive" not in json.dumps(result)
        assert logical_dump(tmp_path / "target.db") == target_before
        monkeypatch.setattr(engine_module, "create_sqlite_engine", original_create)
        status, body = raw_request(archive_root(target) + "/import/preview", raw)
        assert status == 200, body[:2000]
        assert json.loads(body)["can_restore"] is True


_FULL_SIMULATION_WORKER = "full-simulation-tasks"


def _full_simulation_base(tmp_path):
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from tests.api.test_calendar_tour_flow import setup

    source, base = tmp_path / "setup.db", tmp_path / "base.db"
    with pytest.MonkeyPatch.context() as patch:
        import beta_engine.api.deps as deps

        patch.setattr(deps, "uuid4", Ids())
        with ApiServer(database_url=f"sqlite:///{source}") as server:
            setup(server, RunCalendar(5, 4, 2040, 2), count=4)
        engine_of(server).dispose()
    compact_copy(source, base)
    return base


def _fill_disk_at_first_worker_checkpoint(server, faults):
    """Arm a full disk at the worker's first sporting child write."""
    import threading

    from sqlalchemy import event

    def arm(_conn, _cursor, statement, *_args):
        on_worker = threading.current_thread().name == _FULL_SIMULATION_WORKER
        if on_worker and statement.startswith("UPDATE calendar_player_sporting_checkpoints"):
            faults.disk_full = True

    event.listen(engine_of(server), "before_cursor_execute", arm)
    return arm


_RECOVER = {"request_id": "recover", "action": "recover",
            "audit_reason": "Disk space freed; recover the original task"}
_RESUME = {"request_id": "after-save", "action": "resume",
           "audit_reason": "Saved and reviewed; continue the original task"}


def _continue_task(server, task, step):
    from tests.api.test_native_full_simulation_tasks import scope, wait

    body = {**step, "expected_revision": task["revision"], "operator_label": "Admin"}
    status, result, _ = call("POST", scope(server) + "/tasks/" + task["task_id"] + "/continue", body)
    assert status == 202, result
    return wait(server, task["task_id"])


def _recover_from_disk_full(server, task, before):
    assert task["state"] == "failed", task
    assert task["error"].startswith("storage_full (SQLITE_FULL)"), task["error"]
    assert inspect(server)["state"] == before["state"]
    return _continue_task(server, task, _RECOVER)


def _run_full_simulation(tmp_path, monkeypatch, base, *, disk_full):
    from sqlalchemy import event

    from tests.api.test_native_full_simulation_tasks import reviewed, save_tour, scope, wait

    database = tmp_path / ("fault.db" if disk_full else "control.db")
    compact_copy(base, database)
    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        faults = StorageFaultInjector(engine_of(server))
        armer = _fill_disk_at_first_worker_checkpoint(server, faults) if disk_full else None
        before = inspect(server)
        command_body = reviewed(server, {"season_index": 0, "week": 4}, name="disk-full-native")
        status, ack, _ = call("POST", scope(server) + "/tasks", {"request_id": "start", "command": command_body})
        assert status == 202, ack
        task = wait(server, ack["task_id"], allow_failed=True)
        if armer is not None:
            event.remove(engine_of(server), "before_cursor_execute", armer)
            faults.disk_full = False
            assert integrity(database) == [("ok",)]
            task = _recover_from_disk_full(server, task, before)
        assert task["state"] == "awaiting_operator", task
        save_tour(server)
        task = _continue_task(server, task, _RESUME)
        final = inspect(server)
        return task["current_week"], final["state"], final["tour_fingerprint"], final["checkpoint_fingerprint"]


def test_full_simulation_task_stops_on_disk_full_and_explicit_recovery_matches_control(tmp_path, monkeypatch):
    """Real SQLITE_FULL inside the server worker's first sporting child write."""
    base = _full_simulation_base(tmp_path)
    faulted = _run_full_simulation(tmp_path, monkeypatch, base, disk_full=True)
    control = _run_full_simulation(tmp_path, monkeypatch, base, disk_full=False)
    assert faulted == control
