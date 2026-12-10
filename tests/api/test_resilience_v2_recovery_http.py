"""V2: repeated storage faults and a fault during recovery itself.

Real HTTP/SQLite server worker, real ``SQLITE_FULL`` (page limit at the
current size). Three runs on copies of one base are compared with an
uninterrupted control: the fault must never leave a half-advanced task or
sporting state, a failing recovery command must leave the task recoverable,
and the final Tour must be byte-for-byte the control's.
"""

from __future__ import annotations

import threading

import pytest
from sqlalchemy import event

from tests.api.test_calendar_tour_flow import inspect
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_storage_fault_resilience_http import (
    _FULL_SIMULATION_WORKER,
    _RESUME,
    _continue_task,
    _full_simulation_base,
    call,
    deterministic_ids,
)
from tests.support.storage_faults import StorageFaultInjector, compact_copy, engine_of, integrity

pytestmark = [pytest.mark.pr_critical, pytest.mark.smoke]

_RECOVER = {"action": "recover", "audit_reason": "Disk space freed; recover the original task"}


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    return _full_simulation_base(tmp_path_factory.mktemp("v2-recovery"))


def _is_worker_checkpoint_write(statement):
    if threading.current_thread().name != _FULL_SIMULATION_WORKER:
        return False
    return statement.startswith("UPDATE calendar_player_sporting_checkpoints")


class _WorkerDiskFull:
    """Fill the disk at the worker's sporting checkpoint write, ``times`` times."""

    def __init__(self, server, times):
        self.faults = StorageFaultInjector(engine_of(server))
        self.remaining = times
        event.listen(engine_of(server), "before_cursor_execute", self._arm)

    def _arm(self, _conn, _cursor, statement, *_args):
        if self.remaining and _is_worker_checkpoint_write(statement):
            self.remaining -= 1
            self.faults.disk_full = True

    def free(self):
        self.faults.disk_full = False


def _task(server, task_id):
    from tests.api.test_native_full_simulation_tasks import scope

    status, result, _ = call("GET", scope(server) + "/tasks/" + task_id)
    assert status == 200, result
    return result["tasks"][0]


_STOPPED = {"awaiting_operator", "paused", "failed", "recoverable", "target_reached", "complete", "stopped"}


def _wait(server, task_id):
    """Like the shared helper, but also stops at ``recoverable`` (no live lease)."""
    import time

    deadline = time.monotonic() + 90
    while time.monotonic() < deadline:
        task = _task(server, task_id)
        if task["state"] in _STOPPED and task["lease_expires_at_unix"] is None:
            return task
        time.sleep(1)
    raise AssertionError(task)


def _start(server):
    from tests.api.test_native_full_simulation_tasks import reviewed, scope

    command_body = reviewed(server, {"season_index": 0, "week": 4}, name="v2-recovery-native")
    status, ack, _ = call("POST", scope(server) + "/tasks", {"request_id": "start", "command": command_body})
    assert status == 202, ack
    return _wait(server, ack["task_id"])


def _recover(server, task, request_id):
    from tests.api.test_native_full_simulation_tasks import scope

    body = {**_RECOVER, "request_id": request_id, "expected_revision": task["revision"], "operator_label": "Admin"}
    status, result, _ = call("POST", scope(server) + "/tasks/" + task["task_id"] + "/continue", body)
    return status, result, (_wait(server, task["task_id"]) if status == 202 else None)


def _finish(server, task):
    from tests.api.test_native_full_simulation_tasks import save_tour

    assert task["state"] == "awaiting_operator", task
    save_tour(server)
    task = _continue_task(server, task, _RESUME)
    final = inspect(server)
    return task["current_week"], final["state"], final["tour_fingerprint"], final["checkpoint_fingerprint"]


def _preflight_codes(server):
    status, report, _ = call("GET", server.base_url + "/admin/storage/preflight")
    assert status == 200 and report["advisory_only"] is True, report
    return [(f["code"], f["details"].get("task_id")) for f in report["findings"]]


def _assert_failed_on_storage(server, task, before):
    if task["state"] == "recoverable":
        # The disk was still full when the worker tried to record its failure:
        # nothing is written, the lease is released, the task shows as
        # recoverable and the advisory preflight names it.
        assert task["error"] is None and task["heartbeat_health"] == "inactive", task
        assert ("task_interrupted_requires_recovery", task["task_id"]) in _preflight_codes(server)
    else:
        assert task["state"] == "failed", task
        assert task["error"].startswith("storage_full (SQLITE_FULL)"), task["error"]
    assert inspect(server)["state"] == before["state"]  # no half-advanced sporting state


@pytest.fixture(scope="module")
def control(base, tmp_path_factory):
    database = tmp_path_factory.mktemp("v2-recovery-control") / "control.db"
    compact_copy(base, database)
    with pytest.MonkeyPatch.context() as patch:
        with deterministic_ids(patch), ApiServer(database_url=f"sqlite:///{database}") as server:
            return _finish(server, _start(server))


def test_recovery_that_hits_the_full_disk_again_fails_closed_and_a_later_recovery_matches_control(
    base, control, tmp_path, monkeypatch,
):
    database = tmp_path / "repeated.db"
    compact_copy(base, database)
    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        before = inspect(server)
        disk = _WorkerDiskFull(server, times=2)
        task = _start(server)
        _assert_failed_on_storage(server, task, before)
        disk.free()
        # Space was freed too little: the recovered worker hits the full disk again.
        status, result, task = _recover(server, task, "recover-1")
        assert status == 202, result
        _assert_failed_on_storage(server, task, before)
        disk.free()
        status, result, task = _recover(server, task, "recover-2")
        assert status == 202, result
        assert integrity(database) == [("ok",)]
        assert _finish(server, task) == control


def test_recovery_command_itself_failing_on_a_full_disk_leaves_the_task_recoverable(
    base, control, tmp_path, monkeypatch,
):
    """Synthetic (labelled): SQLITE_FULL at the recovery command's own task UPDATE."""
    database = tmp_path / "recover-fails.db"
    compact_copy(base, database)
    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        before = inspect(server)
        disk = _WorkerDiskFull(server, times=1)
        task = _start(server)
        _assert_failed_on_storage(server, task, before)
        disk.free()
        # The advisory preflight names the task that needs recovery.
        codes = _preflight_codes(server)
        assert any(code[1] == task["task_id"] for code in codes), codes

        def full_on_task_update(_conn, _cursor, statement, *_args):
            if threading.current_thread().name != _FULL_SIMULATION_WORKER and \
                    statement.startswith("UPDATE full_simulation_tasks"):
                exc = __import__("sqlite3").OperationalError("database or disk is full")
                exc.sqlite_errorcode, exc.sqlite_errorname = 13, "SQLITE_FULL"
                raise exc

        event.listen(engine_of(server), "before_cursor_execute", full_on_task_update)
        status, result, after = _recover(server, task, "recover-on-full-disk")
        event.remove(engine_of(server), "before_cursor_execute", full_on_task_update)
        assert status == 507, result
        detail = result["detail"]
        assert detail["code"] == "storage_full" and detail["failed_operation"] == "not_committed_rolled_back"
        assert after is None
        assert _task(server, task["task_id"]) == task  # the failed task is exactly as before
        status, result, task = _recover(server, task, "recover-after-space")
        assert status == 202, result
        assert integrity(database) == [("ok",)]
        assert not [code for code in _preflight_codes(server) if code[0].startswith("task_")]
        assert _finish(server, task) == control


def test_worker_that_cannot_claim_a_recovered_task_releases_the_global_lease_at_once(
    base, control, tmp_path, monkeypatch,
):
    """Recover is accepted (its small write fits) but the disk is still full for the worker.

    Before: the worker's claim failed before it entered the lease context, so
    the lease reserved by Recover stayed for its full 180 s, blocking every
    Full Simulation in the database while the task showed queued/stale.
    """
    database = tmp_path / "claim-fails.db"
    compact_copy(base, database)
    with deterministic_ids(monkeypatch), ApiServer(database_url=f"sqlite:///{database}") as server:
        before = inspect(server)
        disk = _WorkerDiskFull(server, times=1)
        task = _start(server)
        _assert_failed_on_storage(server, task, before)

        def full_on_worker(_conn, _cursor, statement, *_args):
            if threading.current_thread().name == _FULL_SIMULATION_WORKER and \
                    statement.lstrip().upper().startswith(("INSERT", "UPDATE")):
                disk.faults.disk_full = True

        event.listen(engine_of(server), "before_cursor_execute", full_on_worker)
        status, result, task = _recover(server, task, "recover-while-worker-disk-full")
        event.remove(engine_of(server), "before_cursor_execute", full_on_worker)
        assert status == 202, result
        assert task["state"] == "recoverable" and task["lease_expires_at_unix"] is None, task
        assert inspect(server)["state"] == before["state"]
        disk.free()
        status, result, task = _recover(server, task, "recover-after-space")
        assert status == 202, result
        assert integrity(database) == [("ok",)]
        assert _finish(server, task) == control
