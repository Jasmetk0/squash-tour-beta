"""Non-blocking scoped per-career lease coordinator eliminating TOCTOU races."""

from __future__ import annotations

import threading
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager

from beta_engine.experiment_gen2.portable.models import PortableArchiveError

CAREER_BUSY_PUBLIC_MESSAGE = (
    "Career is temporarily locked by another archive or Admin operation; retry shortly"
)


class CareerBusyError(PortableArchiveError):
    """Raised when a conflicting archive or mutation operation holds a lease on the career."""

    def __init__(self, message: str = CAREER_BUSY_PUBLIC_MESSAGE):
        super().__init__("career_busy", message)


_Holders = dict[str, Counter[str]]


def _retain(leases: _Holders, run_id: str, owner: str) -> None:
    leases.setdefault(run_id, Counter())[owner] += 1


def _release(leases: _Holders, run_id: str, owner: str) -> None:
    holders = leases.get(run_id)
    if holders is None or owner not in holders:
        return
    holders[owner] -= 1
    if not holders[owner]:
        del holders[owner]
    if not holders:
        del leases[run_id]


def _held_by_other(leases: _Holders, run_id: str, owner: str) -> bool:
    """Only for exclusive and writer leases, which have at most one distinct owner."""
    return run_id in leases and owner not in leases[run_id]


class CareerOperationCoordinator:
    """Deadlock-free 4-tier scoped lease tracker shared by HTTP handlers and background jobs.

    Each successful acquisition needs one release, even in nested scopes with
    the same owner. A job may release a lease acquired on another thread.
    All checks and counter updates run under the coordinator lock.

    - `read_lease` (Viewer, branch listing, Admin GET, import preview same-run inspection):
      compatible with concurrent reads and exports; blocks `exclusive` (`replace_existing`).
    - `shared_lease` / `export_lease` (Export preview/sync/job):
      compatible with `read_lease` and other exports; blocks `admin_write` and `exclusive`.
    - `admin_write_lease` (Admin POST execute/save/restore/fork):
      blocks `shared_lease`, other `admin_write_lease`, and `exclusive`.
    - `exclusive_lease` (`replace_existing`):
      blocks ALL operations (`read`, `shared`, `admin_write`, `exclusive`) for its entire lifetime.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._exclusive: _Holders = {}
        self._reads: _Holders = {}
        self._shared: _Holders = {}
        self._writers: _Holders = {}

    def acquire_read(self, run_id: str, owner: str) -> None:
        with self._lock:
            if run_id in self._exclusive:
                raise CareerBusyError("Career is locked by an in-progress archive replacement")
            _retain(self._reads, run_id, owner)

    def release_read(self, run_id: str, owner: str) -> None:
        with self._lock:
            _release(self._reads, run_id, owner)

    def acquire_exclusive(self, run_id: str, owner: str) -> None:
        with self._lock:
            if _held_by_other(self._exclusive, run_id, owner):
                raise CareerBusyError("Career is already locked by an in-progress replacement")
            # Keep conflict reporting in acquisition order while inspecting one locked snapshot.
            blockers = (
                (self._reads.get(run_id), "Career is currently being read; wait before replacing it"),
                (self._shared.get(run_id), "Career is currently being exported; wait before replacing it"),
                (run_id in self._writers, "Career has an active Admin write in progress; retry shortly"),
            )
            for blocked, message in blockers:
                if blocked:
                    raise CareerBusyError(message)
            _retain(self._exclusive, run_id, owner)

    def release_exclusive(self, run_id: str, owner: str) -> None:
        with self._lock:
            _release(self._exclusive, run_id, owner)

    def acquire_shared(self, run_id: str, owner: str) -> None:
        with self._lock:
            if run_id in self._exclusive:
                raise CareerBusyError("Career is locked by an in-progress archive replacement")
            if run_id in self._writers:
                raise CareerBusyError("Career has an active Admin write in progress; retry export shortly")
            _retain(self._shared, run_id, owner)

    def release_shared(self, run_id: str, owner: str) -> None:
        with self._lock:
            _release(self._shared, run_id, owner)

    def acquire_admin_write(self, run_id: str, owner: str) -> None:
        with self._lock:
            if run_id in self._exclusive:
                raise CareerBusyError("Career is temporarily locked by an in-progress archive replacement")
            if self._shared.get(run_id):
                raise CareerBusyError("Career is currently being exported; wait until export completes before saving")
            if _held_by_other(self._writers, run_id, owner):
                raise CareerBusyError("Another Admin write is already active for this career")
            _retain(self._writers, run_id, owner)

    def release_admin_write(self, run_id: str, owner: str) -> None:
        with self._lock:
            _release(self._writers, run_id, owner)

    @contextmanager
    def read_lease(self, run_id: str, owner: str) -> Iterator[None]:
        self.acquire_read(run_id, owner)
        try:
            yield
        finally:
            self.release_read(run_id, owner)

    @contextmanager
    def exclusive_lease(self, run_id: str, owner: str) -> Iterator[None]:
        self.acquire_exclusive(run_id, owner)
        try:
            yield
        finally:
            self.release_exclusive(run_id, owner)

    @contextmanager
    def shared_lease(self, run_id: str, owner: str) -> Iterator[None]:
        self.acquire_shared(run_id, owner)
        try:
            yield
        finally:
            self.release_shared(run_id, owner)

    @contextmanager
    def admin_write_lease(self, run_id: str, owner: str) -> Iterator[None]:
        self.acquire_admin_write(run_id, owner)
        try:
            yield
        finally:
            self.release_admin_write(run_id, owner)

    @contextmanager
    def career_request_lease(self, run_id: str, owner: str, *, mutating: bool) -> Iterator[None]:
        if mutating:
            with self.admin_write_lease(run_id, owner):
                yield
        else:
            with self.read_lease(run_id, owner):
                yield
