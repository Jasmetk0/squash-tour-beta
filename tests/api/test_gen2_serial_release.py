"""Only a confirmed writer in the same Admin can release the suspended history."""

import asyncio
from contextlib import closing
import weakref

import pytest

from beta_engine.domain.replay_scope import active_memo
from beta_engine.experiment_gen2 import active_read as reads
from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2 import inspection_workers as workers
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError
from tests.api.test_phase5_overlap import _runtime

pytestmark = pytest.mark.pr_critical


class _Event:
    pass


async def _exercise(rt, monkeypatch, changed, interrupt_at):
    session, other = reads.ActiveRead(rt), reads.ActiveRead(rt)
    reader = history.EditionInspection()
    token = reads._snapshot(rt, session.version)
    ready = asyncio.Event()
    refs = []

    def observe(*_):
        assert active_memo() is not None
        event = _Event()
        refs.append(weakref.ref(event))
        if len(refs) == interrupt_at:
            ready.set()
        return event

    def inspect(_):
        return {"saved": True, "edition_evidence": {}}

    with monkeypatch.context() as scan:
        scan.setattr(history, "_event", observe)
        task = asyncio.create_task(session.full(rt, reader, token, inspect))
        await asyncio.wait_for(ready.wait(), timeout=5)
        assert session.lock.locked() and active_memo() is None
        other.serial.interrupt()
        assert all(ref() is not None for ref in refs)
        session.serial.interrupt()
        session.serial.interrupt()
        # This assertion is synchronous, before the writer starts any work.
        assert all(ref() is None for ref in refs)
        assert session.lock.locked() and not task.done()
        assert len(refs) == interrupt_at and active_memo() is None
        if changed:
            rt.draft_version += 1

    current = reads._snapshot(rt, session.version)
    assert (current != token) == changed
    if changed:
        with pytest.raises(G2ConflictError, match="Stale Admin snapshot"):
            await task
        assert reader.source is None and not reader.rows and not session.lock.locked()
        assert await session.full(rt, reader, current, inspect) == inspect(rt)
    else:
        # A failed command without any database mutation does not lose the
        # user's read. No old events may be skipped on the new attempt.
        validated = []
        original = history._event

        def verify(runtime, digest):
            validated.append(digest)
            return original(runtime, digest)

        monkeypatch.setattr(history, "_event", verify)
        assert await task == inspect(rt)
        assert tuple(validated) == history._directory(rt, "cp.events")
    assert reader.source is rt.closed and len(reader.events) == 24
    assert not session.lock.locked() and active_memo() is None


@pytest.mark.parametrize("changed", [True, False])
@pytest.mark.parametrize("interrupt_at", [1, 4])
def test_suspended_week_released_before_write_and_failed_command(tmp_path, monkeypatch, changed, interrupt_at):
    monkeypatch.setattr(workers, "_workers", lambda: 1)
    with closing(L5Store(tmp_path / "source.db", create=True)) as store:
        asyncio.run(_exercise(_runtime(store), monkeypatch, changed, interrupt_at))
