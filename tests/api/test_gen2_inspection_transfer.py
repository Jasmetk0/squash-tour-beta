"""One private scan may outlive its request. Public state never does."""

import asyncio
from contextlib import closing
import sqlite3
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2 import active_read as reads
from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2.l5store import HEADER_L5, L5Store
from beta_engine.experiment_gen2.ledger import GENESIS, G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import acc_fold
from tests.api.test_phase5_overlap import _runtime

pytestmark = pytest.mark.pr_critical


def _fixture(store):
    rt = _runtime(store)
    key = store.put_blob('{"edition":{"edition_id":"cup"}}')
    rt.closed["tour.editions"].append(store, [key], [], start=0)
    rt.windows["tour.editions"] = SimpleNamespace(base=1, acc=acc_fold(GENESIS, [key]))
    rt.state.rankings = [SimpleNamespace(rows=[])]
    rt.state.week = 1
    return rt


def _inspect(rt):
    return {"edition_evidence": {}, "contributions": {}, "head": rt.head_id}


def _save(rt, mode):
    child = dict(format=HEADER_L5, sequence=2, revision_id="child", run_id=rt.run_id,
                 branch_id=rt.pointer_id, sporting_branch_id=rt.branch_id,
                 parent_revision_id=rt.head_id, parent_root=rt.head_root,
                 kind="calendar_tour_authority")
    if mode == "wrong_parent":
        child["parent_root"] = "different"
    if mode == "restore":
        child["kind"] = "restore"
    if mode == "sport":
        child["sporting_branch_id"] = "foreign"
    rt.head_root = rt.store.put_revision(child)
    rt.head_id = child["revision_id"]
    rt.draft_version += 1


def _intervene(rt, reader, mode, events):
    if mode == "failure":
        with pytest.raises(RuntimeError), reader.append_scope(rt):
            rt.store.put_blob("unapproved")
            raise RuntimeError("interrupted")
    if mode == "outside":
        rt.store.put_blob("unobserved write")
    if mode == "external":
        with closing(sqlite3.connect(rt.store.path)) as writer, writer:
            writer.execute("CREATE TABLE elsewhere (n INTEGER)")
    with reader.append_scope(rt):
        rt.draft_version += 1
        rt.store.put_blob("draft")
    with reader.append_scope(rt):
        _save(rt, mode)
        if mode == "corrupt":
            rt.store.db.execute("UPDATE l5_blobs SET body=X'00' WHERE digest=?", (events[-1],))
    if mode == "pending":
        rt.sink.pending["pending"] = "staged"
    if mode == "changed":
        rt.closed["cp.events"].tail.reverse()
    if mode == "new_source":
        rt.closed = dict(rt.closed)
    if mode == "branch":
        rt.branch_id = "foreign"


async def _exercise(rt, monkeypatch, mode):
    session, reader = reads.ActiveRead(rt), history.EditionInspection()
    original = reads._snapshot(rt, session.version)
    calls = []
    events = history._directory(rt, "cp.events")

    async def work(runtime, ids, digests):
        calls.append(tuple(digests))
        assert runtime is rt and set(ids) == {"cup"}
        if len(calls) == 1:
            _intervene(rt, reader, mode, events)
            if mode == "partial":
                return {}
            if mode == "cancel":
                raise asyncio.CancelledError
        return {"cup": ('{"matches":[]}', ())}

    monkeypatch.setattr(reads, "_parallel_prefix", work)
    with pytest.raises(asyncio.CancelledError if mode == "cancel" else G2ConflictError):
        await session.full(rt, reader, original, _inspect)
    assert reader.source is None and not reader.rows and reader.scanning is None
    assert not session.lock.locked()
    if mode not in {"valid", "corrupt", "moved", "interrupt", "reordered"}:
        assert session.saved_rows is None
        return

    assert session.saved_rows is not None
    with pytest.raises(G2ConflictError, match="Stale"):
        await session.full(rt, reader, original, _inspect)
    if mode == "moved":
        rt.store.put_blob("after")
    if mode == "reordered":
        session.saved_rows.events = events[::-1]
    current = reads._snapshot(rt, session.version)
    if mode in {"corrupt", "interrupt"}:
        if mode == "interrupt":
            asyncio.get_running_loop().call_soon(setattr, rt, "draft_version", 42)
        with pytest.raises(G2IntegrityError if mode == "corrupt" else G2ConflictError):
            await session.full(rt, reader, current, _inspect)
        assert session.saved_rows is None and reader.source is None and not reader.rows
        return

    seen = []
    fetch = rt.store.get_blob

    def trace(key):
        if key in events:
            seen.append(key)
        return fetch(key)

    monkeypatch.setattr(rt.store, "get_blob", trace)
    fresh = await session.full(rt, reader, current, _inspect)
    assert fresh == {"head": "child", "contributions": {}, "edition_evidence": {"cup": {"matches": []}}}
    assert session.saved_rows is None and reader.source is rt.closed
    if mode == "valid":
        assert calls == [events] and tuple(seen) == events
    else:
        assert calls == [events, events]


@pytest.mark.parametrize("mode", [
    "valid", "partial", "corrupt", "wrong_parent", "restore", "new_source", "branch", "sport",
    "changed", "pending", "external", "outside", "failure", "moved", "interrupt", "reordered", "cancel",
])
def test_closed_scan_transfer_requires_current_authenticated_inputs(tmp_path, monkeypatch, mode):
    with closing(L5Store(tmp_path / "source.db", create=True)) as store:
        asyncio.run(_exercise(_fixture(store), monkeypatch, mode))
