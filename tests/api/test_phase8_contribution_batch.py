"""Coalesce only expressly requested and authenticated matching segment ranges."""

import asyncio
from contextlib import closing

import pytest

from beta_engine.experiment_gen2 import active_read as reads
from beta_engine.experiment_gen2 import edition_inspection as history
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from tests.api.test_phase5_overlap import _runtime


def _prepare(rt, monkeypatch):
    labels = ("A", "B", "C", "D", "E")
    monkeypatch.setattr(history, "_directory", lambda *_: labels)
    monkeypatch.setattr(reads, "_catalog_row", lambda _, digest: {"edition_id": digest})
    monkeypatch.setattr(reads.workers, "_workers", lambda: 2)
    monkeypatch.setattr(reads, "_locate", lambda _, eid, digest:
                        (0, ("x", "y")) if eid in "AB" else (2, ("z",)))
    session = reads.ActiveRead(rt)
    return session, history.EditionInspection(), reads._snapshot(rt, session.version)


async def _exercise(rt, monkeypatch, change):
    session, reader, token = _prepare(rt, monkeypatch)
    calls = []

    async def dispatch(source, parts, count):
        assert session.lock.locked()
        assert source.identity == rt.store.file_identity and count == len(parts) == 1
        calls.append((tuple(source.ids), parts[0]))
        rows = {eid: (eid, ()) for eid in reversed(tuple(source.ids))}
        if len(calls) == 2:
            if change == "missing":
                del rows["C"]
            if change == "foreign":
                rows["E"] = ("E", ())
            if change == "stale":
                rt.draft_version += 1
            if change == "cancel":
                raise asyncio.CancelledError
            if change == "corrupt":
                raise G2IntegrityError("altered row")
        return rows

    monkeypatch.setattr(reads, "_dispatch", dispatch)

    async def fetch():
        return await session.page(rt, reader, token, (0, 1, 2, 3))

    if change == "none":
        expected = [(eid, (eid, ())) for eid in "ABCD"]
        assert await fetch() == expected
        assert await session.detail(rt, reader, token, 1) == expected[1]
        assert await fetch() == expected
        assert not reader.rows and reader.source is None
        rt.draft_version += 1
        with pytest.raises(G2ConflictError):
            await fetch()
    else:
        errors = {"cancel": asyncio.CancelledError, "corrupt": G2IntegrityError}
        with pytest.raises(errors.get(change, G2ConflictError)):
            await fetch()
        assert not session.cache
    assert not session.lock.locked()
    assert calls == [(("A", "B"), (0, ("x", "y"))), (("C", "D"), (2, ("z",)))]


@pytest.mark.pr_critical
@pytest.mark.parametrize("change", ["none", "stale", "foreign", "missing", "corrupt", "cancel"])
def test_grouped_page_is_atomic_for_shared_segments(tmp_path, monkeypatch, change):
    with closing(L5Store(tmp_path / "page.sqlite", create=True)) as store:
        asyncio.run(_exercise(_runtime(store), monkeypatch, change))


@pytest.mark.pr_critical
def test_duplicate_edition_is_rejected_before_dispatch(tmp_path, monkeypatch):
    with closing(L5Store(tmp_path / "page.sqlite", create=True)) as store:
        rt = _runtime(store)
        session, reader, token = _prepare(rt, monkeypatch)
        monkeypatch.setattr(reads, "_catalog_row", lambda *_: {"edition_id": "A"})
        with pytest.raises(G2IntegrityError, match="Duplicate requested edition"):
            asyncio.run(session.page(rt, reader, token, (0, 1)))
        assert not session.cache and not session.lock.locked()
