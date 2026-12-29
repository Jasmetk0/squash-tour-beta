"""Portable archive job handoff and worker-launch failure cleanup."""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest



def _fail_archive_launch(monkeypatch, *faults):
    import threading

    from beta_engine.experiment_gen2.portable import jobs

    failures = iter(faults)
    launched = []

    def create(**kwargs):
        fault = next(failures, None)
        if fault == "constructor":
            raise RuntimeError("private constructor detail")
        thread = threading.Thread(**kwargs)
        if fault is None:
            return thread
        launch = thread.start

        def fail_start():
            if fault == "after_start":
                launch()
                launched.append(thread)
            raise RuntimeError("private launch detail")

        thread.start = fail_start
        return thread

    # Limit injection to the manager. Test coordination still uses real threads.
    monkeypatch.setattr(jobs, "threading", SimpleNamespace(
        Thread=create, Event=threading.Event, current_thread=threading.current_thread,
    ))
    return launched


@pytest.mark.parametrize("fault", ["constructor", "start", "after_start"])
def test_failed_archive_worker_is_terminal_before_return_and_releases_capacity(tmp_path, monkeypatch, fault):
    from threading import Event

    from beta_engine.experiment_gen2.portable.jobs import PortableArchiveJobManager

    manager = PortableArchiveJobManager(tmp_path, max_concurrent=1, max_queued=0)
    launched = _fail_archive_launch(monkeypatch, fault)
    calls = []
    completed = Event()

    def finalize():
        if manager._lock.acquire(timeout=2):
            manager._lock.release()
            calls.append("release")
        else:
            calls.append("lock held")
        raise OSError("private close detail")

    try:
        job = manager.start("export", lambda ctx: calls.append("ran"), on_finalize=finalize)
        for thread in launched:
            thread.join(timeout=5)
            assert not thread.is_alive()
        assert job["status"] == job["stage"] == "failed"
        assert job["error"]["code"] == "archive_failed"
        assert "private" not in job["error"]["message"]
        assert not job["cancellable"] and not job["commit_entered"]
        assert manager.get(job["job_id"]) == manager.cancel(job["job_id"]) == job
        assert not manager._threads and manager._active_count == 0
        assert not manager.active_workdirs()
        assert not list((tmp_path / ".archive-jobs").iterdir())
        fresh = manager.start("import_preview", lambda ctx: {"fresh": True}, on_finalize=completed.set)
        assert completed.wait(5)
        assert manager.get(fresh["job_id"])["result"] == {"fresh": True}
    finally:
        manager.close()
    assert calls == ["release"]
    assert not (tmp_path / ".archive-jobs").exists()


def test_queued_archive_launch_failures_do_not_strand_later_jobs_or_leases(tmp_path, monkeypatch):
    from threading import Event

    from beta_engine.experiment_gen2.portable.jobs import PortableArchiveJobManager

    manager = PortableArchiveJobManager(tmp_path, max_concurrent=1, max_queued=3)
    release, finished = Event(), Event()
    calls = []

    def hold(ctx):
        return {"released": release.wait(10)}

    def broken_finalizer():
        calls.append("first")
        raise OSError("failed upload close")

    try:
        first = manager.start("export", hold)
        worker = manager._threads[first["job_id"]]
        _fail_archive_launch(monkeypatch, "start", "constructor")
        a = manager.start("export", lambda ctx: calls.append("ran-a"), on_finalize=broken_finalizer)
        b = manager.start(
            "import_confirm", lambda ctx: calls.append("ran-b"), on_finalize=lambda: calls.append("second"),
        )
        c = manager.start("import_preview", lambda ctx: {"done": True}, on_finalize=finished.set)
        assert a["status"] == b["status"] == c["status"] == "queued"
        release.set()
        worker.join(timeout=5)
        assert not worker.is_alive() and finished.wait(5)
        for job in (a, b):
            failed = manager.get(job["job_id"])
            assert failed["status"] == "failed" and failed["error"]["code"] == "archive_failed"
            assert not failed["commit_entered"]
            assert not list((tmp_path / ".archive-jobs").glob(job["job_id"] + "-*"))
        assert manager.get(c["job_id"])["result"] == {"done": True}
    finally:
        release.set()
        manager.close()
    assert calls == ["first", "second"]
    assert not manager._threads and manager._active_count == 0
    assert not (tmp_path / ".archive-jobs").exists()


def test_shutdown_waits_for_failed_launch_finalization_outside_manager_lock(tmp_path, monkeypatch):
    from threading import Event

    from beta_engine.experiment_gen2.portable.jobs import PortableArchiveJobManager

    manager = PortableArchiveJobManager(tmp_path)
    _fail_archive_launch(monkeypatch, "start")
    entered, finish, waiting = Event(), Event(), Event()
    releases = []

    def finalize():
        entered.set()
        releases.append(finish.wait(10))

    with ThreadPoolExecutor(max_workers=2) as workers:
        try:
            submit = workers.submit(manager.start, "export", lambda ctx: {}, on_finalize=finalize)
            assert entered.wait(5)
            assert not manager.active_workdirs()
            (_, done), = manager._dispatch_cleanup.values()
            wait = done.wait

            def observe_wait(timeout):
                waiting.set()
                return wait(timeout)

            monkeypatch.setattr(done, "wait", observe_wait)
            shutdown = workers.submit(manager.close, timeout=5)
            assert waiting.wait(3)
            assert not shutdown.done()
            finish.set()
            assert submit.result(timeout=5)["status"] == "failed"
            shutdown.result(timeout=5)
        finally:
            finish.set()
            manager.close()
    assert releases == [True] and not manager._dispatch_cleanup
    assert not (tmp_path / ".archive-jobs").exists()


@pytest.mark.parametrize("operation", ["cancel", "shutdown"])
def test_shutdown_waits_for_another_call_to_release_queued_upload(tmp_path, monkeypatch, operation):
    from threading import Event

    from beta_engine.experiment_gen2.portable.jobs import PortableArchiveJobManager

    manager = PortableArchiveJobManager(tmp_path, max_concurrent=1)
    finish_worker, entered, release_upload, waiting = Event(), Event(), Event(), Event()
    calls = []

    def hold_worker(_ctx):
        assert finish_worker.wait(10)
        return {}

    def finalize():
        entered.set()
        assert release_upload.wait(10)
        calls.append("released")

    real_wait = manager._wait_for_shutdown

    def observe_wait(threads, cleanups, timeout):
        if cleanups:
            waiting.set()
        real_wait(threads, cleanups, timeout)

    monkeypatch.setattr(manager, "_wait_for_shutdown", observe_wait)
    with ThreadPoolExecutor(max_workers=2) as workers:
        try:
            manager.start("export", hold_worker)
            queued = manager.start("import_preview", lambda _ctx: {}, on_finalize=finalize)
            assert queued["status"] == "queued"
            if operation == "cancel":
                first = workers.submit(manager.cancel, queued["job_id"])
            else:
                first = workers.submit(manager.close, timeout=5)
            assert entered.wait(5)
            finish_worker.set()
            second = workers.submit(manager.close, timeout=5)
            assert waiting.wait(3)
            assert not second.done()
            release_upload.set()
            first.result(timeout=5)
            second.result(timeout=5)
        finally:
            release_upload.set()
            finish_worker.set()
            manager.close()
    assert calls == ["released"]
    assert not (tmp_path / ".archive-jobs").exists()
