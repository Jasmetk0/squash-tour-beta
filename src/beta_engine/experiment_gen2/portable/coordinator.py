"""Non-blocking cross-thread lease coordinator preventing concurrent career hazards."""

from __future__ import annotations

import threading
from collections.abc import Iterator
from contextlib import contextmanager

from beta_engine.experiment_gen2.portable.models import PortableArchiveError


class CareerBusyError(PortableArchiveError):
    """Raised when a conflicting archive or mutation operation holds a lease on the career."""

    def __init__(self, message: str):
        super().__init__("career_busy", message)


class CareerOperationCoordinator:
    """Deadlock-free per-career lease tracker shared by HTTP handlers and background jobs.

    - Exclusive lease (`replace_existing`): blocks all reads, opens, writes, exports,
      and other replacements on the same `run_id`.
    - Shared read lease (`export`): blocks mutating Admin writes and `replace_existing`
      on the same `run_id`, while allowing read-only inspection and concurrent exports.
    - Admin write lease (`execute`, `save`, `restore`, `fork`): blocks starting an export
      or replacement on the same `run_id` at the same instant.
    """

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._exclusive: dict[str, str] = {}
        self._shared: dict[str, set[str]] = {}
        self._writers: dict[str, str] = {}

    def acquire_exclusive(self, run_id: str, owner: str) -> None:
        with self._lock:
            if run_id in self._exclusive and self._exclusive[run_id] != owner:
                raise CareerBusyError("Career is already locked by an in-progress replacement")
            if self._shared.get(run_id):
                raise CareerBusyError("Career is currently being exported; wait before replacing it")
            if run_id in self._writers:
                raise CareerBusyError("Career has an active Admin write in progress; retry shortly")
            self._exclusive[run_id] = owner

    def release_exclusive(self, run_id: str, owner: str) -> None:
        with self._lock:
            if self._exclusive.get(run_id) == owner:
                self._exclusive.pop(run_id, None)

    def acquire_shared(self, run_id: str, owner: str) -> None:
        with self._lock:
            if run_id in self._exclusive:
                raise CareerBusyError("Career is locked by an in-progress archive replacement")
            if run_id in self._writers:
                raise CareerBusyError("Career has an active Admin write in progress; retry export shortly")
            self._shared.setdefault(run_id, set()).add(owner)

    def release_shared(self, run_id: str, owner: str) -> None:
        with self._lock:
            holders = self._shared.get(run_id)
            if holders is not None:
                holders.discard(owner)
                if not holders:
                    self._shared.pop(run_id, None)

    def assert_accessible(self, run_id: str) -> None:
        """Reject opening or reading a career while an exclusive replacement is active."""
        with self._lock:
            if run_id in self._exclusive:
                raise CareerBusyError("Career is temporarily locked by an in-progress archive replacement")

    def acquire_admin_write(self, run_id: str, owner: str) -> None:
        with self._lock:
            if run_id in self._exclusive:
                raise CareerBusyError("Career is temporarily locked by an in-progress archive replacement")
            if self._shared.get(run_id):
                raise CareerBusyError("Career is currently being exported; wait until export completes before saving")
            if run_id in self._writers and self._writers[run_id] != owner:
                raise CareerBusyError("Another Admin write is already active for this career")
            self._writers[run_id] = owner

    def release_admin_write(self, run_id: str, owner: str) -> None:
        with self._lock:
            if self._writers.get(run_id) == owner:
                self._writers.pop(run_id, None)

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
