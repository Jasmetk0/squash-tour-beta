"""Background job manager with real progress reporting and cooperative cancellation."""

from __future__ import annotations

import shutil
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from tempfile import mkdtemp
from typing import Any, Literal
from uuid import uuid4

from beta_engine.experiment_gen2.portable.models import PortableArchiveError

JobStatus = Literal["queued", "running", "completed", "cancelled", "failed"]
JobKind = Literal["export", "import_preview", "import_confirm"]


@dataclass
class _ArchiveJob:
    job_id: str
    kind: JobKind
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
    cancel_event: threading.Event = field(default_factory=threading.Event)

    def to_public(self) -> dict[str, Any]:
        return {
            "job_id": self.job_id,
            "kind": self.kind,
            "status": self.status,
            "stage": self.stage,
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
            "download_ready": self.status == "completed" and self.download_path is not None and self.download_path.is_file(),
            "download_filename": self.download_filename,
        }


class PortableArchiveJobManager:
    """Single-operator bounded job tracker for long export/import operations."""

    def __init__(self, root: Path, *, max_retained: int = 16):
        self._root = Path(root).absolute() / ".archive-jobs"
        self._root.mkdir(mode=0o700, exist_ok=True)
        self._max_retained = max_retained
        self._lock = threading.Lock()
        self._jobs: dict[str, _ArchiveJob] = {}
        self._order: list[str] = []

    def _cleanup_job_dir(self, job: _ArchiveJob) -> None:
        if job.workdir is not None and job.workdir.exists():
            shutil.rmtree(job.workdir, ignore_errors=True)
            job.workdir = None
            job.download_path = None

    def _prune_old(self) -> None:
        while len(self._order) > self._max_retained:
            oldest_id = self._order[0]
            oldest = self._jobs.get(oldest_id)
            if oldest is not None and oldest.status in ("queued", "running"):
                break
            self._order.pop(0)
            if oldest is not None:
                self._cleanup_job_dir(oldest)
                self._jobs.pop(oldest_id, None)

    def start(
        self,
        kind: JobKind,
        runner: Callable[[Path, Callable[[str, int, int], None], Callable[[], bool]], dict[str, Any]],
        *,
        download_filename: str | None = None,
    ) -> dict[str, Any]:
        job_id = f"archjob-{uuid4().hex[:20]}"
        workdir = Path(mkdtemp(prefix=f"{job_id}-", dir=self._root))
        job = _ArchiveJob(
            job_id=job_id,
            kind=kind,
            workdir=workdir,
            download_filename=download_filename,
        )
        with self._lock:
            self._prune_old()
            self._jobs[job_id] = job
            self._order.append(job_id)

        def on_progress(stage: str, current: int, total: int) -> None:
            with self._lock:
                if job.status in ("queued", "running"):
                    job.stage = stage
                    job.current = current
                    job.total = max(1, total)

        def is_cancelled() -> bool:
            return job.cancel_event.is_set()

        def worker() -> None:
            with self._lock:
                if job.cancel_event.is_set():
                    job.status = "cancelled"
                    job.stage = "cancelled"
                    self._cleanup_job_dir(job)
                    return
                job.status = "running"
                job.stage = "preparing"
            try:
                outcome = runner(workdir, on_progress, is_cancelled)
                with self._lock:
                    if job.cancel_event.is_set():
                        job.status = "cancelled"
                        job.stage = "cancelled"
                        self._cleanup_job_dir(job)
                        return
                    out_file = outcome.pop("_download_path", None)
                    job.download_path = Path(out_file) if out_file is not None else None
                    job.result = outcome
                    job.status = "completed"
                    job.stage = "completed"
                    job.current = max(1, job.total)
                    if job.download_path is None:
                        self._cleanup_job_dir(job)
            except PortableArchiveError as exc:
                with self._lock:
                    if exc.code == "operation_cancelled" or job.cancel_event.is_set():
                        job.status = "cancelled"
                        job.stage = "cancelled"
                    else:
                        job.status = "failed"
                        job.stage = "failed"
                        job.error_code = exc.code
                        job.error_message = str(exc)
                    self._cleanup_job_dir(job)
            except (OSError, ValueError, RuntimeError, LookupError) as exc:
                with self._lock:
                    job.status = "failed"
                    job.stage = "failed"
                    job.error_code = "archive_failed"
                    job.error_message = str(exc)
                    self._cleanup_job_dir(job)

        thread = threading.Thread(target=worker, name=f"gen2-{job_id}", daemon=True)
        thread.start()
        return self.get(job_id)

    def get(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            return job.to_public()

    def cancel(self, job_id: str) -> dict[str, Any]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None:
                raise KeyError(job_id)
            if job.status in ("queued", "running"):
                job.cancel_event.set()
            elif job.status == "completed":
                self._cleanup_job_dir(job)
            return job.to_public()

    def download_info(self, job_id: str) -> tuple[Path, str]:
        with self._lock:
            job = self._jobs.get(job_id)
            if job is None or job.status != "completed" or job.download_path is None or not job.download_path.is_file():
                raise KeyError(job_id)
            return job.download_path, job.download_filename or "gen2-archive.sqg2"

    def close(self) -> None:
        with self._lock:
            for job in self._jobs.values():
                job.cancel_event.set()
                self._cleanup_job_dir(job)
            self._jobs.clear()
            self._order.clear()
        shutil.rmtree(self._root, ignore_errors=True)
