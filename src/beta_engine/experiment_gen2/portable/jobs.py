"""Bounded background job manager with commit-point cancel boundary and download refcounting."""

from __future__ import annotations

import logging
import os
import shutil
import threading
from collections import deque
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import mkdtemp
from time import monotonic
from typing import Any, BinaryIO, Literal
from uuid import uuid4

from beta_engine.experiment_gen2.portable.models import (
    STREAM_CHUNK_BYTES,
    CancelCheck,
    PortableArchiveError,
    ProgressCallback,
    fail,
)

_LOGGER = logging.getLogger(__name__)

JobStatus = Literal["queued", "running", "completed", "cancelled", "failed"]
JobKind = Literal["export", "import_preview", "import_confirm"]
CommitGate = Callable[[], bool]


@dataclass(frozen=True)
class JobContext:
    """Execution callbacks supplied to one portable archive job worker."""

    workdir: Path
    progress: ProgressCallback
    is_cancelled: CancelCheck
    enter_commit: CommitGate


@dataclass
class _ArchiveJob:
    job_id: str
    kind: JobKind
    runner: Callable[[JobContext], dict[str, Any]]
    status: JobStatus = "queued"
    stage: str = "queued"
    current: int = 0
    total: int = 1
    result: dict[str, Any] | None = None
    error_code: str | None = None
    error_message: str | None = None
    download_path: Path | None = None
    download_filename: str | None = None
    workdir: Path | None = None
    on_finalize: Callable[[], None] | None = None
    commit_entered: bool = False
    cancel_requested: bool = False
    active_downloads: int = 0
    pending_cleanup: bool = False
    finalized: bool = False
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def to_public(self) -> dict[str, Any]:
        cancellable = self.status in ("queued", "running") and not self.commit_entered
        download_ready = (
            self.status == "completed"
            and not self.pending_cleanup
            and self.download_path is not None
            and self.download_path.is_file()
        )
        return {
            "job_id": self.job_id,
            "kind": self.kind,
            "status": self.status,
            "stage": self.stage,
            "cancellable": cancellable,
            "commit_entered": self.commit_entered,
            "cancel_requested": self.cancel_requested,
            "progress": {
                "current": self.current,
                "total": self.total,
                "percent": int((self.current / self.total) * 100) if self.total > 0 else 0,
            },
            "result": self.result,
            "error": (
                {"code": self.error_code, "message": self.error_message}
                if self.error_code is not None
                else None
            ),
            "download_ready": download_ready,
            "download_filename": self.download_filename,
        }


class ArchiveDownload(Iterator[bytes]):
    """Own the file and its job lease even before the first response byte."""

    def __init__(self, handle: BinaryIO, release: Callable[[], None]) -> None:
        self._handle = handle
        self._release: Callable[[], None] | None = release

    def __next__(self) -> bytes:
        if self._release is None:
            raise StopIteration
        try:
            chunk = self._handle.read(STREAM_CHUNK_BYTES)
        except OSError:
            self.close()
            raise
        if not chunk:
            self.close()
            raise StopIteration
        return chunk

    def close(self) -> None:
        release, self._release = self._release, None
        if release is not None:
            try:
                self._handle.close()
            finally:
                release()


class PortableArchiveJobManager:
    """Bounded single-operator job tracker with commit-point cancel guard & download refcounting."""

    def __init__(
        self,
        root: Path,
        *,
        max_concurrent: int = 2,
        max_queued: int = 4,
        max_retained: int = 16,
    ):
        self._root = Path(root).absolute() / ".archive-jobs"
        self._root.mkdir(mode=0o700, exist_ok=True)
        self._max_concurrent = max(1, max_concurrent)
        self._max_queued = max(0, max_queued)
        self._max_retained = max(1, max_retained)
        self._lock = threading.Lock()
        self._jobs: dict[str, _ArchiveJob] = {}
        self._order: list[str] = []
        self._queue: deque[_ArchiveJob] = deque()
        self._threads: dict[str, threading.Thread] = {}
        self._dispatch_cleanup: dict[str, tuple[threading.Thread, threading.Event]] = {}
        self._active_count = 0
        self._closing = False

    def _cleanup_job_dir_locked(self, job: _ArchiveJob) -> None:
        if job.active_downloads > 0:
            job.pending_cleanup = True
            return
        if job.workdir is not None and job.workdir.exists():
            shutil.rmtree(job.workdir, ignore_errors=True)
        job.workdir = None
        job.download_path = None
        job.pending_cleanup = False

    def _run_finalize_once(self, job: _ArchiveJob) -> None:
        callback: Callable[[], None] | None = None
        with self._lock:
            if not job.finalized:
                job.finalized = True
                callback = job.on_finalize
                job.on_finalize = None
        if callback is not None:
            callback()

    def _make_room_locked(self) -> None:
        retained = [
            self._jobs[job_id] for job_id in self._order
            if self._jobs[job_id].status not in ("queued", "running")
        ]
        remaining = len(retained)
        for job in retained:
            if remaining < self._max_retained:
                return
            if job.active_downloads:
                continue
            self._cleanup_job_dir_locked(job)
            self._jobs.pop(job.job_id)
            self._order.remove(job.job_id)
            remaining -= 1
        if remaining >= self._max_retained:
            fail("too_many_archive_jobs", "Archive job storage is full while downloads are active")

    def _start_worker_locked(self, job: _ArchiveJob) -> bool:
        if job.cancel_event.is_set():
            job.status = "cancelled"
            job.stage = "cancelled"
            self._cleanup_job_dir_locked(job)
            return False
        try:
            thread = threading.Thread(target=self._run_worker, args=(job,), name=f"gen2-{job.job_id}", daemon=True)
            thread.start()
        except Exception as exc:
            self._finish_error_locked(job, exc)
            return False
        self._threads[job.job_id] = thread
        self._active_count += 1
        job.status = "running"
        job.stage = "preparing"
        return True

    def _dispatch_locked(self) -> list[_ArchiveJob]:
        unstarted = []
        while not self._closing and self._active_count < self._max_concurrent and self._queue:
            job = self._queue.popleft()
            if job.status == "queued" and not self._start_worker_locked(job):
                self._track_workerless_finalization_locked(job)
                unstarted.append(job)
        return unstarted

    def _track_workerless_finalization_locked(self, job: _ArchiveJob) -> None:
        # There is no worker thread for close() to join.
        self._dispatch_cleanup[job.job_id] = (threading.current_thread(), threading.Event())

    def _finalize_workerless(self, job: _ArchiveJob) -> None:
        try:
            self._run_finalize_once(job)
        finally:
            with self._lock:
                _, done = self._dispatch_cleanup.pop(job.job_id)
                done.set()

    def _finalize_unstarted(self, jobs: list[_ArchiveJob]) -> None:
        for job in jobs:
            try:
                self._finalize_workerless(job)
            except Exception:
                # The manager already owns the lease. A raised start() would make the caller release it again.
                _LOGGER.exception("Archive job %s failed during startup cleanup", job.job_id)

    def _make_context(self, job: _ArchiveJob) -> JobContext:
        def on_progress(stage: str, current: int, total: int) -> None:
            with self._lock:
                if job.status in ("queued", "running"):
                    job.stage = stage
                    job.current = current
                    job.total = max(1, total)

        def is_cancelled() -> bool:
            with self._lock:
                return (not job.commit_entered) and job.cancel_event.is_set()

        def enter_commit() -> bool:
            with self._lock:
                if job.cancel_event.is_set():
                    return False
                job.commit_entered = True
                job.stage = "committing"
                return True

        assert job.workdir is not None
        return JobContext(
            workdir=job.workdir,
            progress=on_progress,
            is_cancelled=is_cancelled,
            enter_commit=enter_commit,
        )

    def _finish_success_locked(self, job: _ArchiveJob, outcome: dict[str, Any]) -> None:
        # Once commit_entered is True, an already-published commit is NEVER marked cancelled.
        if (not job.commit_entered) and job.cancel_event.is_set():
            job.status = "cancelled"
            job.stage = "cancelled"
            self._cleanup_job_dir_locked(job)
            return
        out_file = outcome.pop("_download_path", None)
        job.download_path = Path(out_file) if out_file is not None else None
        job.result = outcome
        job.status = "completed"
        job.stage = "completed"
        job.current = max(1, job.total)
        if job.download_path is None:
            self._cleanup_job_dir_locked(job)

    def _finish_error_locked(self, job: _ArchiveJob, exc: BaseException) -> None:
        if isinstance(exc, PortableArchiveError) and not job.commit_entered and (
            exc.code == "operation_cancelled" or job.cancel_event.is_set()
        ):
            job.status = "cancelled"
            job.stage = "cancelled"
        elif isinstance(exc, PortableArchiveError) and exc.code != "operation_cancelled":
            job.status = "failed"
            job.stage = "failed"
            job.error_code = exc.code
            job.error_message = str(exc)
        else:
            job.status = "failed"
            job.stage = "failed"
            job.error_code = "archive_failed"
            job.error_message = "Archive operation failed due to a storage or runtime error"
        self._cleanup_job_dir_locked(job)

    def _run_worker(self, job: _ArchiveJob) -> None:
        # A thread can reach its target before start() returns. Only run once registered.
        with self._lock:
            if self._threads.get(job.job_id) is not threading.current_thread():
                return
        ctx = self._make_context(job)
        try:
            outcome = job.runner(ctx)
            with self._lock:
                self._finish_success_locked(job, outcome)
        except Exception as exc:
            with self._lock:
                self._finish_error_locked(job, exc)
        finally:
            try:
                self._run_finalize_once(job)
            finally:
                self._release_worker(job)

    def _release_worker(self, job: _ArchiveJob) -> None:
        with self._lock:
            self._active_count -= 1
            self._threads.pop(job.job_id, None)
            if self._closing:
                # close() may already have returned after its bounded join.
                self._sweep_after_shutdown_locked()
                return
            unstarted = self._dispatch_locked()
        self._finalize_unstarted(unstarted)

    def _new_workdir(self, job_id: str) -> Path:
        # Another manager can remove an empty parent between mkdir and mkdtemp.
        # Retry that race once. Permission, capacity and persistent errors propagate.
        self._root.mkdir(mode=0o700, exist_ok=True)
        try:
            return Path(mkdtemp(prefix=f"{job_id}-", dir=self._root))
        except FileNotFoundError:
            self._root.mkdir(mode=0o700, exist_ok=True)
            return Path(mkdtemp(prefix=f"{job_id}-", dir=self._root))

    def start(
        self,
        kind: JobKind,
        runner: Callable[[JobContext], dict[str, Any]],
        *,
        download_filename: str | None = None,
        on_finalize: Callable[[], None] | None = None,
    ) -> dict[str, Any]:
        """Accept a job and own its finalizer, even if worker startup immediately fails."""
        with self._lock:
            if self._closing:
                fail("service_shutting_down", "Archive service is shutting down; cannot start a new job")
            live_count = self._active_count + len(self._queue)
            if live_count >= self._max_concurrent + self._max_queued:
                fail(
                    "too_many_archive_jobs",
                    f"Archive job queue is full ({self._max_concurrent} running, {self._max_queued} queued); "
                    "wait for an active job to finish or cancel one first",
                )
            self._make_room_locked()
            job_id = f"archjob-{uuid4().hex[:20]}"
            workdir = self._new_workdir(job_id)
            job = _ArchiveJob(
                job_id=job_id,
                kind=kind,
                runner=runner,
                workdir=workdir,
                download_filename=download_filename,
                on_finalize=on_finalize,
            )
            self._jobs[job_id] = job
            self._order.append(job_id)
            self._queue.append(job)
            unstarted = self._dispatch_locked()
            snapshot = job.to_public()
        self._finalize_unstarted(unstarted)
        return snapshot

    def get(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            return job.to_public()

    @staticmethod
    def _request_cancel_locked(job: _ArchiveJob) -> None:
        if job.status == "completed":
            fail("cancel_already_completed", "Operation has already completed and cannot be cancelled")
        if job.status in ("cancelled", "failed"):
            return
        if job.commit_entered:
            fail(
                "cancel_past_commit_point",
                "Operation has passed the commit boundary and can no longer be cancelled",
            )
        job.cancel_event.set()
        job.cancel_requested = True

    def cancel(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            self._request_cancel_locked(job)
            if job.status != "queued":
                return job.to_public()
            # Dispatch and dequeue share this lock. Only queued jobs need synchronous finalization.
            self._queue.remove(job)
            job.status = "cancelled"
            job.stage = "cancelled"
            self._cleanup_job_dir_locked(job)
            snapshot = job.to_public()
            self._track_workerless_finalization_locked(job)
        self._finalize_workerless(job)
        return snapshot

    def _download_job_locked(self, job_id: str) -> _ArchiveJob:
        job = self._jobs.get(job_id)
        if job is None or job.status != "completed" or job.pending_cleanup or job.download_path is None:
            raise KeyError(job_id)
        return job

    def _release_download(self, job: _ArchiveJob) -> None:
        with self._lock:
            job.active_downloads -= 1
            if self._closing:
                self._sweep_after_shutdown_locked()
            elif job.pending_cleanup and job.active_downloads == 0:
                self._cleanup_job_dir_locked(job)

    def open_download_stream(self, job_id: str) -> tuple[ArchiveDownload, str, int]:
        """Atomically acquire a refcounted download handle safe against pruning or shutdown."""
        with self._lock:
            job = self._download_job_locked(job_id)
            try:
                handle = job.download_path.open("rb")
            except FileNotFoundError as exc:
                raise KeyError(job_id) from exc
            try:
                size = os.fstat(handle.fileno()).st_size
            except OSError:
                handle.close()
                raise
            job.active_downloads += 1
            filename = job.download_filename or "gen2-archive.sqg2"
        return ArchiveDownload(handle, lambda: self._release_download(job)), filename, size

    def download_info(self, job_id: str) -> tuple[Path, str]:
        with self._lock:
            job = self._download_job_locked(job_id)
            if not job.download_path.is_file():
                raise KeyError(job_id)
            return job.download_path, job.download_filename or "gen2-archive.sqg2"

    def active_workdirs(self) -> frozenset[Path]:
        with self._lock:
            return frozenset(
                job.workdir
                for job in self._jobs.values()
                if job.workdir is not None
                and (job.status in ("queued", "running") or job.active_downloads > 0 or job.download_path is not None)
            )

    def _drain_for_shutdown_locked(self) -> tuple[list[_ArchiveJob], list[threading.Thread]]:
        queued_to_finalize: list[_ArchiveJob] = []
        self._closing = True
        while self._queue:
            qjob = self._queue.popleft()
            qjob.cancel_event.set()
            qjob.status = "cancelled"
            qjob.stage = "cancelled"
            self._track_workerless_finalization_locked(qjob)
            queued_to_finalize.append(qjob)
        for job in self._jobs.values():
            if job.status == "running" and not job.commit_entered:
                job.cancel_event.set()
        return queued_to_finalize, list(self._threads.values())

    def _sweep_after_shutdown_locked(self) -> None:
        remaining_active_downloads = False
        for job in list(self._jobs.values()):
            if job.status == "running":
                continue
            self._cleanup_job_dir_locked(job)
            if job.active_downloads > 0:
                remaining_active_downloads = True
            else:
                self._jobs.pop(job.job_id, None)
        self._order = [jid for jid in self._order if jid in self._jobs]
        if not self._jobs and not remaining_active_downloads:
            # A second manager may still own downloads under the shared parent.
            try:
                self._root.rmdir()
            except OSError:
                pass

    @staticmethod
    def _wait_for_shutdown(
        threads: list[threading.Thread], cleanups: list[threading.Event], timeout: float,
    ) -> None:
        caller = threading.current_thread()
        deadline = monotonic() + max(0.1, timeout)
        for thread in threads:
            if thread is not caller:
                thread.join(timeout=max(0.0, deadline - monotonic()))
        for done in cleanups:
            done.wait(timeout=max(0.0, deadline - monotonic()))

    def close(self, *, timeout: float = 10.0) -> None:
        """Gracefully drain/cancel jobs on shutdown without interrupting an in-commit write or active download."""
        with self._lock:
            queued_to_finalize, threads = self._drain_for_shutdown_locked()
            caller = threading.current_thread()
            cleanups = [done for owner, done in self._dispatch_cleanup.values() if owner is not caller]
        first_error = None
        for qjob in queued_to_finalize:
            try:
                self._finalize_workerless(qjob)
            except Exception as exc:
                # A failed upload close must not strand the other queued uploads.
                if first_error is None:
                    first_error = exc
        self._wait_for_shutdown(threads, cleanups, timeout)
        with self._lock:
            self._sweep_after_shutdown_locked()
        if first_error is not None:
            raise first_error
