"""Portable archive job leases, cancellation, downloads and shutdown."""

from __future__ import annotations

import hashlib
import os
import threading
import time
from contextlib import closing
from pathlib import Path
from typing import Any

import pytest

from beta_engine.experiment_gen2 import runtime_l2
from beta_engine.experiment_gen2.portable import (
    CareerBusyError,
    JobContext,
    PortableArchiveError,
    PortableArchiveJobManager,
)
from beta_engine.experiment_gen2.portable.runtime_env import (
    configured_l5_verification_env,
)
from tests.support.gen2_portable_support import (
    make_managed_registry,
)


def _wait_job_done(mgr: PortableArchiveJobManager, job_id: str, timeout: float = 10.0) -> dict[str, Any]:
    deadline = time.monotonic() + timeout
    while mgr.get(job_id)["status"] in ("queued", "running") and time.monotonic() < deadline:
        time.sleep(0.01)
    return mgr.get(job_id)


def test_runtime_env_refcount_thread_safety():
    """Reference-counted configured_l5_verification_env keeps flags stable across concurrent threads."""
    saved_env = (os.environ.get("G2_INCR"), os.environ.get("G2_CHECK"))
    saved_flags = (runtime_l2.SHARE, runtime_l2.INCR, runtime_l2.CHECK)
    try:
        os.environ["G2_INCR"] = "0"
        os.environ["G2_CHECK"] = "1"
        runtime_l2.INCR = False
        runtime_l2.CHECK = True

        all_entered = threading.Barrier(4)
        first_exited = threading.Event()
        observed_after_first_exit: list[tuple[bool, bool]] = []

        def worker(idx: int) -> None:
            with configured_l5_verification_env():
                all_entered.wait(timeout=10)
                if idx == 0:
                    return
                first_exited.wait(timeout=10)
                observed_after_first_exit.append((runtime_l2.INCR, runtime_l2.CHECK))

        threads = [threading.Thread(target=worker, args=(i,)) for i in range(4)]
        for t in threads:
            t.start()
        threads[0].join(timeout=10)
        first_exited.set()
        for t in threads[1:]:
            t.join(timeout=10)

        assert observed_after_first_exit == [(True, False), (True, False), (True, False)]
        assert runtime_l2.INCR is False
        assert runtime_l2.CHECK is True
    finally:
        if saved_env[0] is None:
            os.environ.pop("G2_INCR", None)
        else:
            os.environ["G2_INCR"] = saved_env[0]
        if saved_env[1] is None:
            os.environ.pop("G2_CHECK", None)
        else:
            os.environ["G2_CHECK"] = saved_env[1]
        runtime_l2.SHARE, runtime_l2.INCR, runtime_l2.CHECK = saved_flags


def test_job_commit_boundary_cancel_contract(tmp_path: Path):
    """Cancel succeeds before enter_commit() and fails closed past the commit boundary."""
    mgr = PortableArchiveJobManager(tmp_path, max_concurrent=2, max_queued=1, max_retained=2)
    try:
        in_validation = threading.Event()
        proceed_validation = threading.Event()

        def pre_commit_runner(ctx: JobContext) -> dict[str, Any]:
            ctx.progress("validating", 1, 2)
            in_validation.set()
            proceed_validation.wait(timeout=10)
            if not ctx.enter_commit():
                raise PortableArchiveError("operation_cancelled", "Cancelled before commit")
            return {"published": True}

        j1 = mgr.start("import_confirm", pre_commit_runner)
        assert in_validation.wait(timeout=10)
        assert mgr.get(j1["job_id"])["cancellable"] is True
        assert mgr.cancel(j1["job_id"])["cancel_requested"] is True
        proceed_validation.set()
        assert _wait_job_done(mgr, j1["job_id"])["status"] == "cancelled"

        entered_commit = threading.Event()
        finish_commit = threading.Event()

        def post_commit_runner(ctx: JobContext) -> dict[str, Any]:
            assert ctx.enter_commit() is True
            entered_commit.set()
            finish_commit.wait(timeout=10)
            return {"published": True}

        j2 = mgr.start("import_confirm", post_commit_runner)
        assert entered_commit.wait(timeout=10)
        snap2 = mgr.get(j2["job_id"])
        assert snap2["commit_entered"] is True and snap2["cancellable"] is False
        with pytest.raises(PortableArchiveError) as past_exc:
            mgr.cancel(j2["job_id"])
        assert past_exc.value.code == "cancel_past_commit_point"
        finish_commit.set()
        done2 = _wait_job_done(mgr, j2["job_id"])
        assert done2["status"] == "completed" and done2["result"] == {"published": True}
        with pytest.raises(PortableArchiveError) as done_exc:
            mgr.cancel(j2["job_id"])
        assert done_exc.value.code == "cancel_already_completed"
    finally:
        mgr.close(timeout=5.0)


def test_bounded_archive_job_queue(tmp_path: Path):
    """Bounded worker pool + queue rejects overflow cleanly and frees cancelled queued slots."""
    mgr = PortableArchiveJobManager(tmp_path, max_concurrent=2, max_queued=1, max_retained=2)
    try:
        hold_slot = threading.Event()
        started_slots = threading.Barrier(2)

        def blocker(ctx: JobContext) -> dict[str, Any]:
            started_slots.wait(timeout=10)
            hold_slot.wait(timeout=10)
            return {"ok": True}

        b1 = mgr.start("import_preview", blocker)
        b2 = mgr.start("import_preview", blocker)
        finalized = []
        b3 = mgr.start(
            "import_preview", lambda _ctx: {"queued": True}, on_finalize=lambda: finalized.append("queued")
        )
        assert mgr.get(b3["job_id"])["status"] == "queued"
        with pytest.raises(PortableArchiveError) as full_exc:
            mgr.start("import_preview", lambda _ctx: {"overflow": True})
        assert full_exc.value.code == "too_many_archive_jobs"
        assert mgr.cancel(b3["job_id"])["status"] == "cancelled"
        assert mgr.cancel(b3["job_id"])["status"] == "cancelled"
        assert finalized == ["queued"]
        hold_slot.set()
        for jid in (b1["job_id"], b2["job_id"]):
            assert _wait_job_done(mgr, jid)["status"] == "completed"
    finally:
        mgr.close(timeout=5.0)


def test_download_refcount_and_graceful_shutdown(tmp_path: Path):
    """Active download stream survives pruning and shutdown; close() waits for in-commit jobs."""
    mgr = PortableArchiveJobManager(tmp_path, max_concurrent=2, max_queued=1, max_retained=2)
    payload_bytes = b"PK\x05\x06" + (b"0123456789abcdef" * 8192)
    expected_sha = hashlib.sha256(payload_bytes).hexdigest()

    def export_runner(ctx: JobContext) -> dict[str, Any]:
        out = ctx.workdir / "export.sqg2"
        out.write_bytes(payload_bytes)
        return {"ok": True, "_download_path": str(out)}

    dl_job = mgr.start("export", export_runner, download_filename="dl.sqg2")
    assert _wait_job_done(mgr, dl_job["job_id"])["status"] == "completed"
    stream, fname, size = mgr.open_download_stream(dl_job["job_id"])
    assert fname == "dl.sqg2" and size == len(payload_bytes)
    first_chunk = next(stream)
    assert first_chunk

    for _ in range(3):
        extra = mgr.start("import_preview", lambda _ctx: {"ok": True})
        _wait_job_done(mgr, extra["job_id"])

    in_commit_shutdown = threading.Event()
    release_shutdown_commit = threading.Event()
    commit_finished = threading.Event()

    def shutdown_commit_runner(ctx: JobContext) -> dict[str, Any]:
        assert ctx.enter_commit() is True
        in_commit_shutdown.set()
        release_shutdown_commit.wait(timeout=10)
        commit_finished.set()
        return {"committed_before_exit": True}

    mgr.start("import_confirm", shutdown_commit_runner)
    assert in_commit_shutdown.wait(timeout=10)

    close_done = threading.Event()
    closer = threading.Thread(target=lambda: (mgr.close(timeout=10.0), close_done.set()))
    closer.start()
    time.sleep(0.05)
    assert not close_done.is_set()
    release_shutdown_commit.set()
    closer.join(timeout=10)
    assert commit_finished.is_set() and close_done.is_set()

    rest = b"".join(stream)
    assert hashlib.sha256(first_chunk + rest).hexdigest() == expected_sha
    assert not (tmp_path / ".archive-jobs").exists()


def test_unstarted_download_releases_workdir_on_close(tmp_path):
    manager = PortableArchiveJobManager(tmp_path, max_retained=1)

    def export(ctx):
        destination = ctx.workdir / "export.sqg2"
        destination.write_bytes(b"download")
        return {"_download_path": str(destination)}

    job = manager.start("export", export)
    assert _wait_job_done(manager, job["job_id"])["status"] == "completed"
    stream, _, _ = manager.open_download_stream(job["job_id"])
    with pytest.raises(PortableArchiveError) as error:
        manager.start("export", export)
    assert error.value.code == "too_many_archive_jobs"
    manager.close()
    stream.close()
    stream.close()
    assert not (tmp_path / ".archive-jobs").exists()


def test_late_cancellation_exception_never_reports_a_rolled_back_commit(tmp_path):
    manager = PortableArchiveJobManager(tmp_path)

    def commit(ctx):
        assert ctx.enter_commit()
        raise PortableArchiveError("operation_cancelled", "late cancellation")

    try:
        job = manager.start("import_confirm", commit)
        done = _wait_job_done(manager, job["job_id"])
        assert done["commit_entered"] and not done["cancellable"]
        assert done["status"] == "failed"
        assert done["error"]["code"] == "archive_failed"
        assert manager.cancel(job["job_id"]) == done
    finally:
        manager.close()


def test_shutdown_keeps_another_managers_completed_download(tmp_path):
    exporter = PortableArchiveJobManager(tmp_path)
    other = PortableArchiveJobManager(tmp_path)

    def export(ctx):
        destination = ctx.workdir / "export.sqg2"
        destination.write_bytes(b"still available")
        return {"_download_path": str(destination)}

    try:
        job = exporter.start("export", export)
        assert _wait_job_done(exporter, job["job_id"])["download_ready"]
        other.close()
        stream, _, _ = exporter.open_download_stream(job["job_id"])
        with closing(stream):
            assert b"".join(stream) == b"still available"
    finally:
        other.close()
        exporter.close()
    assert not (tmp_path / ".archive-jobs").exists()


def test_worker_finishing_after_close_timeout_releases_its_own_workdir(tmp_path):
    manager = PortableArchiveJobManager(tmp_path)
    entered, finish = threading.Event(), threading.Event()

    def commit(ctx):
        assert ctx.enter_commit()
        entered.set()
        assert finish.wait(timeout=10)
        return {"published": True}

    job = manager.start("import_confirm", commit)
    try:
        assert entered.wait(timeout=10)
        worker = manager._threads[job["job_id"]]
        manager.close(timeout=0.1)
        assert manager.get(job["job_id"])["commit_entered"]
        assert worker.is_alive()
    finally:
        finish.set()
    worker.join(timeout=10)
    assert not worker.is_alive()
    assert not (tmp_path / ".archive-jobs").exists()
    with pytest.raises(KeyError):
        manager.get(job["job_id"])


def test_other_shutdown_between_parent_and_workdir_creation(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.portable import jobs

    manager = PortableArchiveJobManager(tmp_path)
    other = PortableArchiveJobManager(tmp_path)
    create = jobs.mkdtemp
    attempts = []

    def interleave(**kwargs):
        attempts.append(kwargs["dir"])
        if len(attempts) == 1:
            other.close()
        return create(**kwargs)

    monkeypatch.setattr(jobs, "mkdtemp", interleave)
    try:
        job = manager.start("import_preview", lambda ctx: {"ready": ctx.workdir.is_dir()})
        done = _wait_job_done(manager, job["job_id"])
        assert done["status"] == "completed" and done["result"] == {"ready": True}
        assert len(attempts) == 2
    finally:
        manager.close()
        other.close()


def test_shutdown_finalizes_remaining_uploads_before_reporting_close_error(tmp_path):
    manager = PortableArchiveJobManager(tmp_path, max_concurrent=1)
    finish = threading.Event()
    calls = []

    def hold_worker(ctx):
        assert finish.wait(timeout=10)
        return {}

    def first():
        calls.append("first")
        raise OSError("upload close failed")

    def second():
        calls.append("second")
        finish.set()

    try:
        manager.start("import_preview", hold_worker)
        manager.start("import_preview", lambda ctx: {}, on_finalize=first)
        manager.start("import_preview", lambda ctx: {}, on_finalize=second)
        with pytest.raises(OSError, match="upload close failed"):
            manager.close(timeout=2)
        assert not (tmp_path / ".archive-jobs").exists()
    finally:
        finish.set()
        manager.close()
    assert calls == ["first", "second"]


@pytest.fixture
def export_submission(tmp_path, monkeypatch):
    from tests.support.gen2_portable_support import serve_app_inprocess

    root = tmp_path / "export-submission"
    run = make_managed_registry(root).create(command_id="create-export", name="Export lease")
    with serve_app_inprocess(root) as (app, client, headers):
        released = []
        release = app.state.coordinator.release_shared

        def track_release(run_id, owner):
            release(run_id, owner)
            released.append(run_id)

        monkeypatch.setattr(app.state.coordinator, "release_shared", track_release)

        def submit():
            return client.request(
                "POST", "/admin/gen2/archives/jobs/export", headers=headers,
                json_data={"run_id": run.run_id, "expected_branch_heads": {}, "expected_archive_digest": "a" * 64},
            )

        yield app.state, run.run_id, submit, released


def test_export_job_locks_before_open_and_unwinds_a_failed_open(export_submission, monkeypatch):
    state, run_id, submit, released = export_submission
    opened = []

    def fail_open(rid, *_args, **_kwargs):
        opened.append(rid)
        raise OSError("injected open failure")

    monkeypatch.setattr(state.archive_service._registry, "open", fail_open)
    with state.coordinator.exclusive_lease(run_id, "replacement"):
        blocked = submit()
        assert blocked.status_code == 409 and blocked.json()["detail"]["code"] == "career_busy"
        assert opened == released == []

    failed = submit()
    assert failed.status_code == 409 and failed.json()["detail"]["code"] == "archive_failed"
    with state.coordinator.exclusive_lease(run_id, "retry"):
        assert opened == released == [run_id]


def test_export_job_start_failure_releases_the_lease_once(export_submission, monkeypatch):
    state, run_id, submit, released = export_submission

    def reject_start(*_args, **_kwargs):
        raise PortableArchiveError("too_many_archive_jobs", "injected queue rejection")

    monkeypatch.setattr(state.job_manager, "start", reject_start)
    rejected = submit()
    assert rejected.status_code == 429 and rejected.json()["detail"]["code"] == "too_many_archive_jobs"
    with state.coordinator.exclusive_lease(run_id, "retry"):
        assert released == [run_id]


def test_export_job_worker_owns_the_lease_through_failure(export_submission, monkeypatch):
    state, run_id, submit, released = export_submission
    entered, finish = threading.Event(), threading.Event()

    def hold_worker(*_args, **_kwargs):
        entered.set()
        assert finish.wait(timeout=10)
        raise OSError("injected export failure")

    monkeypatch.setattr(state.archive_service, "export_to_file", hold_worker)
    try:
        started = submit()
        assert started.status_code == 202
        assert entered.wait(timeout=5)
        assert not released
        with pytest.raises(CareerBusyError):
            state.coordinator.acquire_exclusive(run_id, "replacement")
    finally:
        finish.set()
    assert _wait_job_done(state.job_manager, started.json()["job_id"])["status"] == "failed"
    state.job_manager.close()
    with state.coordinator.exclusive_lease(run_id, "retry"):
        assert released == [run_id]
