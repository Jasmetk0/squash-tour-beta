"""V2: a real, bounded memory budget on an isolated server process.

Not a synthetic ``MemoryError``: the soft ``RLIMIT_AS`` of a separate engine
server process is lowered just below its current address-space size with
``prlimit`` (Linux). The host is never exhausted: the limit only binds that
child, the hard limit stays unlimited and the soft limit is restored.

Measured behaviour that these tests pin down:

* Under such a limit the first thing that fails is starting a new thread
  (its stack needs a fresh mapping). The Full Simulation worker needs one for
  its lease renewal. Before V2 that raised outside the lease's ``try``, so
  the global execution lease stayed reserved for its full 180 s, the task
  showed ``active`` with a stale heartbeat and every Full Simulation in the
  database was blocked.
* Now the lease is released at once, the task records ``failed`` with the
  cause, the sporting state is untouched, a repeated recovery under the same
  limit fails the same way, and recovery after the limit is lifted (also
  after the process is killed and restarted) ends byte-for-byte equal to an
  uninterrupted control.
"""

from __future__ import annotations

import sys
import time
from pathlib import Path
from unittest.mock import Mock

import pytest

resource = pytest.importorskip("resource")

from tests.api.test_calendar_tour_flow import inspect  # noqa: E402
from tests.api.test_crash_phase_recovery_http import EngineProcess  # noqa: E402
from tests.api.test_resilience_v2_recovery_http import (  # noqa: E402
    _finish,
    _preflight_codes,
    _recover,
    _start,
    _task,
)
from tests.api.test_storage_fault_resilience_http import _full_simulation_base  # noqa: E402
from tests.support.storage_faults import compact_copy, integrity  # noqa: E402

pytestmark = [
    pytest.mark.pr_critical,
    pytest.mark.skipif(
        not sys.platform.startswith("linux") or not hasattr(resource, "prlimit"),
        reason="per-process address-space limits via prlimit are Linux-only",
    ),
]

_UNLIMITED = resource.RLIM_INFINITY
_MEMORY_STOP_SECONDS = 60
_BELOW_CURRENT = 32 * 2**20  # bytes under the current address-space size


def _address_space(pid):
    for line in Path(f"/proc/{pid}/status").read_text().splitlines():
        if line.startswith("VmSize:"):
            return int(line.split()[1]) * 1024
    raise AssertionError("VmSize not reported")


class _MemoryBudget:
    """Bind the server process (never this test process or the host) to a soft limit."""

    def __init__(self, server):
        self.pid = server.process.pid
        self.original = resource.prlimit(self.pid, resource.RLIMIT_AS)

    def tighten(self):
        limit = _address_space(self.pid) - _BELOW_CURRENT
        resource.prlimit(self.pid, resource.RLIMIT_AS, (limit, self.original[1]))

    def lift(self):
        resource.prlimit(self.pid, resource.RLIMIT_AS, self.original)


@pytest.fixture(scope="module")
def base(tmp_path_factory):
    return _full_simulation_base(tmp_path_factory.mktemp("v2-memory"))


@pytest.fixture(scope="module")
def control(base, tmp_path_factory):
    directory = tmp_path_factory.mktemp("v2-memory-control")
    database = directory / "control.db"
    compact_copy(base, database)
    with EngineProcess(database, directory=directory) as server:
        return _finish(server, _start(server))


def _failed_start(server, task, *, started):
    # The worker releases its lease before recording the failed start. A GET
    # between those transactions projects the still-active task as recoverable.
    # Require the committed error within the original release deadline.
    while task["state"] == "recoverable" and time.monotonic() - started < _MEMORY_STOP_SECONDS:
        time.sleep(0.05)
        task = _task(server, task["task_id"])
    assert task["state"] == "failed", task
    return task


def test_memory_failure_wait_requires_the_committed_record(monkeypatch):
    server = object()
    pending = {"task_id": "memory", "state": "recoverable", "revision": 2}
    recorded = {**pending, "state": "failed", "revision": 3}
    read = Mock(return_value=recorded)
    monkeypatch.setattr(sys.modules[__name__], "_task", read)

    assert _failed_start(server, pending, started=time.monotonic()) is recorded
    read.assert_called_once_with(server, "memory")

    read.reset_mock()
    with pytest.raises(AssertionError):
        _failed_start(server, pending, started=time.monotonic() - _MEMORY_STOP_SECONDS)
    with pytest.raises(AssertionError):
        _failed_start(server, {**pending, "state": "active"}, started=time.monotonic())
    read.assert_not_called()


def _assert_stopped_by_memory(server, task, before, *, started):
    task = _failed_start(server, task, started=started)
    # Which of the two thread-start failures happens depends on the memory
    # layout: the OS refuses the thread, or creates it and its bootstrap dies
    # (that second form hung the dispatcher before V3 P2-3).
    assert ("can't start new thread" in task["error"]
            or "renewal thread could not start" in task["error"]), task["error"]
    assert "committed state is unchanged" in task["error"], task["error"]
    assert task["lease_expires_at_unix"] is None and task["heartbeat_health"] == "inactive", task
    # Freed at once, not after the 180 s lease term.
    assert time.monotonic() - started < _MEMORY_STOP_SECONDS
    assert server.process.poll() is None  # the server survived the pressure
    assert inspect(server)["state"] == before["state"]  # no sporting step ran
    return task


def test_worker_under_a_real_memory_limit_frees_the_lease_and_recovers_to_control(
    base, control, tmp_path,
):
    database = tmp_path / "limited.db"
    compact_copy(base, database)
    with EngineProcess(database, directory=tmp_path) as server:
        before = inspect(server)
        budget = _MemoryBudget(server)
        budget.tighten()
        started = time.monotonic()
        task = _start(server)
        task = _assert_stopped_by_memory(server, task, before, started=started)
        # Repeated fault: recovery while the pressure persists fails the same way.
        started = time.monotonic()
        status, result, task = _recover(server, task, "recover-still-limited")
        assert status == 202, result
        task = _assert_stopped_by_memory(server, task, before, started=started)
        budget.lift()
        assert ("task_failed_awaiting_recovery", task["task_id"]) in _preflight_codes(server)
        status, result, task = _recover(server, task, "recover-after-memory")
        assert status == 202, result
        assert integrity(database) == [("ok",)]
        assert _finish(server, task) == control


def test_server_killed_while_memory_limited_recovers_after_restart(base, control, tmp_path):
    """The OOM killer's SIGKILL, while the worker is stopped by the limit."""
    database = tmp_path / "killed.db"
    compact_copy(base, database)
    with EngineProcess(database, directory=tmp_path) as server:
        before = inspect(server)
        _MemoryBudget(server).tighten()
        started = time.monotonic()
        task = _start(server)
        task = _assert_stopped_by_memory(server, task, before, started=started)
        server.process.kill()
        server.process.wait(timeout=30)
    assert integrity(database) == [("ok",)]
    with EngineProcess(database, directory=tmp_path) as server:
        after_restart = _task(server, task["task_id"])
        assert after_restart["state"] == "failed" and after_restart["error"] == task["error"]
        assert inspect(server)["state"] == before["state"]
        assert ("task_failed_awaiting_recovery", task["task_id"]) in _preflight_codes(server)
        status, result, recovered = _recover(server, after_restart, "recover-after-restart")
        assert status == 202, result
        assert _finish(server, recovered) == control
