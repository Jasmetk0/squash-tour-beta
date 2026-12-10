"""Resilience V3: a lease renewal thread that dies while starting never hangs the worker.

Reproduced first with a real ``RLIMIT_AS`` on a separate engine process
(``tests/api/test_resilience_v2_memory_http.py``): after the 10 December 2026
``buuk`` integration the operating system created the renewal thread but its
Python bootstrap raised ``MemoryError`` ("Exception ignored in thread started
by"). ``threading.Thread.start`` then waits for the thread's start signal
without a bound, so the Full Simulation dispatcher hung for good, the task
stayed ``active`` and the global lease stayed reserved until it expired.

These component tests reproduce both start failures deterministically on a
real isolated SQLite file.
"""

from __future__ import annotations

import time

import pytest

from beta_engine.infrastructure.db import full_simulation_invocation_lease as lease
from beta_engine.infrastructure.db.engine import (
    DatabaseSettings,
    create_session_factory,
    create_sqlite_engine,
)
from beta_engine.infrastructure.db.models import Base, FullSimulationExecutionLeaseModel

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def factory(tmp_path):
    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{tmp_path / 'lease.db'}"))
    Base.metadata.create_all(engine)
    try:
        yield create_session_factory(engine)
    finally:
        engine.dispose()


def _lease_row(factory):
    with factory() as session:
        row = session.get(FullSimulationExecutionLeaseModel, lease.LEASE_SCOPE)
        return None if row is None else row.owner_token


def _created_but_never_runs(_function, _args):
    """The OS thread exists, but its bootstrap dies before running Python code."""
    return 1


def _cannot_create(_function, _args):
    raise MemoryError()


@pytest.mark.parametrize("start", [_created_but_never_runs, _cannot_create])
def test_renewal_start_failure_releases_the_lease_without_hanging(factory, monkeypatch, start):
    monkeypatch.setattr(lease, "RENEWAL_START_SECONDS", 0.3)
    monkeypatch.setattr(lease._thread, "start_new_thread", start)
    began = time.monotonic()
    ran = []
    with pytest.raises(RuntimeError, match="renewal thread could not start"):
        with lease.full_simulation_invocation_lease(
            factory, run_id="run", branch_id="branch", command_id="command",
        ):
            ran.append(True)
    assert time.monotonic() - began < 5, "the worker must not wait without a bound"
    assert ran == [], "no step may run without lease renewal"
    assert _lease_row(factory) is None, "the global lease is free for explicit recovery"
    # A new invocation can claim the lease at once (real renewal thread).
    monkeypatch.undo()
    with lease.full_simulation_invocation_lease(
        factory, run_id="run", branch_id="branch", command_id="retry",
    ) as token:
        assert _lease_row(factory) == token
    assert _lease_row(factory) is None


def test_a_renewal_thread_that_starts_late_exits_without_renewing(factory, monkeypatch):
    """The late thread finds ``stop`` set and never renews a released lease."""
    monkeypatch.setattr(lease, "RENEWAL_START_SECONDS", 0.1)
    real = lease._thread.start_new_thread
    late = []

    def delayed(function, args):
        def body():
            time.sleep(0.4)
            late.append(time.monotonic())
            function(*args)
        return real(body, ())

    renewed = []
    monkeypatch.setattr(lease._thread, "start_new_thread", delayed)
    monkeypatch.setattr(lease, "renew_invocation_lease", lambda *a, **k: renewed.append(1) or True)
    with pytest.raises(RuntimeError):
        with lease.full_simulation_invocation_lease(
            factory, run_id="run", branch_id="branch", command_id="command",
        ):
            pass
    deadline = time.monotonic() + 3
    while not late and time.monotonic() < deadline:
        time.sleep(0.05)
    time.sleep(0.2)
    assert late and renewed == []
    assert _lease_row(factory) is None
