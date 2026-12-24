"""Interleave real SQLite reads with changes before the next event is decoded."""

import asyncio
from contextlib import closing
import threading

import pytest

from beta_engine.domain.replay_scope import active_memo
from beta_engine.experiment_gen2 import active_read as reads
from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2 import inspection_workers as workers
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from tests.api.test_phase5_overlap import _runtime


def _inspect(rt):
    return {"saved": True, "edition_evidence": {}}


async def _interrupt(rt, monkeypatch, mode):
    session, reader = reads.ActiveRead(rt), history.EditionInspection()
    token = reads._snapshot(rt, session.version)
    events = history._directory(rt, "cp.events")
    if mode == "tail":
        reader.install(rt, session.version, (), events[:8], {})
    if mode == "pending":
        rt.sink.pending[events[0]] = rt.sink.get_blob(events[0])

    attempts = []

    def pool(*args):
        attempts.append(True)
        return None

    monkeypatch.setattr(workers, "_workers", lambda: 1 if mode in {"serial", "cancel"} else 2)
    monkeypatch.setattr(workers, "run_segments", pool)
    monkeypatch.setattr(reads, "_locate", lambda *_: (0, events))
    started = asyncio.Event()
    decoded = []
    original = history._event

    def observe(runtime, digest):
        decoded.append(digest)
        started.set()
        return original(runtime, digest)

    monkeypatch.setattr(history, "_event", observe)
    if mode == "detail":
        task = asyncio.create_task(reads._lookup(rt, "eid", "digest", session.version, token))
    else:
        task = asyncio.create_task(session.full(rt, reader, token, _inspect))
    await asyncio.wait_for(started.wait(), timeout=5)
    assert active_memo() is None
    if mode == "cancel":
        task.cancel()
    else:
        rt.draft_version += 1
    with pytest.raises(asyncio.CancelledError if mode == "cancel" else G2ConflictError):
        await task
    assert attempts == ([True] if mode in {"pool", "detail"} else [])
    assert decoded == [events[8 if mode == "tail" else 0]]
    assert reader.events == (events[:8] if mode == "tail" else ())
    assert not session.lock.locked()


@pytest.mark.parametrize("mode", ["serial", "pool", "tail", "pending", "detail", "cancel"])
def test_interrupt_before_next_event(tmp_path, monkeypatch, mode):
    with closing(L5Store(tmp_path / "source.db", create=True)) as store:
        asyncio.run(_interrupt(_runtime(store), monkeypatch, mode))


async def _local_change(rt, rollback):
    session, reader = reads.ActiveRead(rt), history.EditionInspection()
    token = reads._snapshot(rt, session.version)
    await session.full(rt, reader, token, _inspect)
    assert reads._verified_rows(rt, reader, session.version) == {}
    session.token, session.cache[0] = token, ("stale", ())
    db = rt.store.db
    with pytest.raises(RuntimeError, match="interrupted"), reader.append_scope(rt):
        db.execute("BEGIN")
        db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"damaged", reader.events[2]))
        with pytest.raises(G2ConflictError):
            reads._snapshot(rt, session.version)
        db.execute("ROLLBACK" if rollback else "COMMIT")
        raise RuntimeError("interrupted")
    assert reads._version(rt) == session.version
    assert reads._verified_rows(rt, reader, session.version) is None
    with pytest.raises(G2ConflictError, match="Stale"):
        await session.detail(rt, reader, token, 0)
    current = reads._snapshot(rt, session.version)
    if rollback:
        assert await session.full(rt, reader, current, _inspect) == _inspect(rt)
    else:
        with pytest.raises(G2IntegrityError, match="inflate"):
            await session.full(rt, reader, current, _inspect)


@pytest.mark.pr_critical
@pytest.mark.parametrize("rollback", [True, False])
def test_local_sqlite_mutation_invalidates_detail_and_complete_history(tmp_path, monkeypatch, rollback):
    monkeypatch.setattr(workers, "_workers", lambda: 1)
    with closing(L5Store(tmp_path / "source.db", create=True)) as store:
        asyncio.run(_local_change(_runtime(store), rollback))


@pytest.mark.pr_critical
@pytest.mark.parametrize("worker_failure", [False, True])
def test_repeated_cancellation_keeps_reader_admission_until_drain(
    tmp_path, monkeypatch, worker_failure
):
    running, release, stopped = threading.Event(), threading.Event(), threading.Event()

    def hold(*args):
        running.set()
        try:
            assert release.wait(5)
            if worker_failure:
                raise RuntimeError("worker failed during cancellation")
            return {}
        finally:
            stopped.set()

    async def cancel(rt):
        session, reader = reads.ActiveRead(rt), history.EditionInspection()
        token = reads._snapshot(rt, session.version)
        work = asyncio.create_task(session.full(rt, reader, token, _inspect))
        try:
            assert await asyncio.to_thread(running.wait, 5)
            for _ in range(2):
                work.cancel()
                await asyncio.sleep(0)
            assert session.lock.locked() and not work.done()
        finally:
            release.set()
        with pytest.raises(asyncio.CancelledError):
            await work
        assert stopped.is_set() and not session.lock.locked()
        assert reader.source is None

    monkeypatch.setattr(workers, "_workers", lambda: 2)
    monkeypatch.setattr(workers, "run_segments", hold)
    with closing(L5Store(tmp_path / "source.db", create=True)) as store:
        asyncio.run(cancel(_runtime(store)))


@pytest.mark.pr_critical
def test_worker_error_without_cancellation_is_propagated(monkeypatch):
    def fail(*args):
        raise RuntimeError("worker failed without cancellation")

    monkeypatch.setattr(workers, "run_segments", fail)
    with pytest.raises(RuntimeError, match="worker failed without cancellation"):
        asyncio.run(reads._dispatch(None, (), 1))
