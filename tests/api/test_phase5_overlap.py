"""Interleave foreign writes with real spawned readers on disposable data."""
import asyncio
from contextlib import closing
import sqlite3
import threading
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import active_read as reads
from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2 import inspection_workers as workers
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import GENESIS, G2ConflictError
from beta_engine.experiment_gen2.runtime_l5 import acc_fold
from tests.api.test_gen2_inspection_workers import _markers


def _runtime(store):
    runtime, digests = _markers(store)
    runtime.closed["tour.editions"] = ClosedSeq("tour.editions")
    runtime.windows = {
        "tour.editions": SimpleNamespace(base=0, acc=GENESIS),
        "cp.events": SimpleNamespace(base=len(digests), acc=acc_fold(GENESIS, digests)),
    }
    runtime.pointer_id = runtime.branch_id
    runtime.pending = []
    runtime.state = SimpleNamespace(editions=[])
    runtime.draft_version = 0
    runtime.draft_link = GENESIS
    runtime.head_id, runtime.head_root = "saved", "root"
    runtime.cp_fp, runtime.tour_fingerprint = "cp", "tour"
    runtime._check_head = store.assert_same_file
    store.db.commit()
    return runtime


async def _exercise(rt, monkeypatch, change):
    reading, proceed, stopped = threading.Event(), threading.Event(), threading.Event()
    dispatched = []
    ordinary = workers.run_segments

    def controlled(source, parts, count):
        dispatched.append(count)
        reading.set()
        try:
            assert proceed.wait(10)
            return ordinary(source, parts, count)
        finally:
            stopped.set()

    monkeypatch.setattr(workers, "_workers", lambda: 2)
    monkeypatch.setattr(workers, "run_segments", controlled)
    session, reader = reads.ActiveRead(rt), history.EditionInspection()
    snapshot = reads._snapshot(rt, session.version)

    def verify():
        return asyncio.create_task(session.full(rt, reader, snapshot, lambda runtime: {"saved": True, "edition_evidence": {}}))

    first = verify()
    assert await asyncio.to_thread(reading.wait, 10)
    if change == "foreign":
        with closing(sqlite3.connect(rt.store.path)) as writer, writer:
            writer.execute("CREATE TABLE elsewhere (n INTEGER)")
    elif change == "local":
        rt.draft_version += 1
    elif change == "cancel":
        first.cancel()
    else:
        second = verify()
        await asyncio.sleep(.02)
    proceed.set()
    if change == "none":
        assert await first == await second == {"saved": True, "edition_evidence": {}}
        assert reader.source is rt.closed
    else:
        with pytest.raises(asyncio.CancelledError if change == "cancel" else G2ConflictError):
            await first
        assert reader.source is None and not reader.rows
    assert dispatched == [2] and stopped.is_set() and not session.lock.locked()


@pytest.mark.parametrize("change", ["none", "foreign", "local", "cancel"])
def test_worker_results_require_unchanged_snapshot_and_a_live_reader(tmp_path, monkeypatch, change):
    with closing(L5Store(tmp_path / "source.sqlite", create=True)) as store:
        asyncio.run(_exercise(_runtime(store), monkeypatch, change))


def test_full_scope_requires_both_live_and_closed_evidence():
    from beta_engine.experiment_gen2.ledger import G2IntegrityError

    confirmed = SimpleNamespace(edition=SimpleNamespace(edition_id="active"), result_confirmed=True)
    future = SimpleNamespace(edition=SimpleNamespace(edition_id="unplayed"), result_confirmed=False)
    runtime = SimpleNamespace(
        state=SimpleNamespace(editions=[confirmed, future]),
        closed={"tour.editions": SimpleNamespace(base=1)},
    )
    view = {"edition_evidence": {"old": {}}}
    with pytest.raises(G2IntegrityError, match="Confirmed live"):
        reads._check_complete(runtime, view)
    view["edition_evidence"]["active"] = {}
    assert reads._check_complete(runtime, view) == view
    del view["edition_evidence"]["old"]
    with pytest.raises(G2IntegrityError, match="Incomplete closed"):
        reads._check_complete(runtime, view)
