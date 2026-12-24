"""Denser stored bodies: same texts, digests and roots, and a valid body after every failure."""

from contextlib import closing
import hashlib
import json
import lzma
import os
import random
import sqlite3
import zlib

import pytest

from beta_engine.experiment_gen2 import dense_archive
from beta_engine.experiment_gen2.l5store import XZ_MAGIC, G2IntegrityError, L5Store
from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy, _migrate

pytestmark = pytest.mark.pr_critical


def _players(seed):
    source = random.Random(seed)
    return [{"id": i, "name": "Příliš žluťoučký", "value": source.random()} for i in range(2000)]


def _dump(value):
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"), sort_keys=True)


WEEK = _dump({"advance": {name: _players(1) for name in ("a", "b", "c", "d")}, "schema_version": "x"})
SLOT = _dump({"accepted": _players(2) * 2, "players": _players(1)})


def _body(store, digest):
    return store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0]


def _store(path, monkeypatch, mode="1", create=True):
    monkeypatch.setenv(dense_archive.FLAG, mode)
    return L5Store(path, create=create)


def _settle(dense):
    """Wait until the thread has finished everything offered so far."""
    dense._todo.put(None)
    dense._thread.join()
    dense._thread = None


def test_off_by_default_and_for_readers(tmp_path, monkeypatch):
    monkeypatch.delenv(dense_archive.FLAG, raising=False)
    with closing(L5Store(tmp_path / "off.sqlite", create=True)) as store:
        assert store.dense is None
        digest = store.put_blob(WEEK)
        assert _body(store, digest) == zlib.compress(WEEK.encode(), 6)
    with closing(_store(tmp_path / "off.sqlite", monkeypatch, create=False)) as store:
        assert store.dense is not None and store.dense._thread is None
        with closing(store.fresh_reader()) as reader:
            assert reader.dense is None


def test_week_at_once_and_other_texts_with_a_later_transaction(tmp_path, monkeypatch):
    path = tmp_path / "career.sqlite"
    with closing(_store(path, monkeypatch)) as store:
        week, slot, small = store.put_blob(WEEK), store.put_blob(SLOT), store.put_blob("small")
        assert (week, slot) == tuple(hashlib.sha256(text.encode()).hexdigest() for text in (WEEK, SLOT))
        zipped = _body(store, slot)
        assert _body(store, week)[:6] == XZ_MAGIC and zipped == zlib.compress(SLOT.encode(), 6)
        assert len(_body(store, week)) < len(zlib.compress(WEEK.encode(), 6)) / 2
        _settle(store.dense)
        # The thread never writes; a rolled back transaction keeps the valid first body.
        store.db.execute("BEGIN IMMEDIATE")
        store.dense.replace(store.db)
        assert _body(store, slot)[:6] == XZ_MAGIC and len(_body(store, slot)) < len(zipped)
        store.db.execute("ROLLBACK")
        assert _body(store, slot) == zipped
        store.dense.offer(slot, SLOT.encode(), len(zipped))
        _settle(store.dense)
        store.dense.replace(store.db)
        assert store.dense.replaced == 2 and store.dense.failed == store.dense.skipped == 0
        # A reader without the switch checks and accepts every body.
        monkeypatch.setenv(dense_archive.FLAG, "0")
        with closing(L5Store(path)) as plain:
            assert plain.get_blobs([week, slot, small]) == {week: WEEK, slot: SLOT, small: "small"}
            damaged = bytearray(_body(plain, slot))
            damaged[len(damaged) // 2] ^= 1
            plain.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (bytes(damaged), slot))
            with pytest.raises(G2IntegrityError):
                plain.get_blob(slot)


@pytest.mark.parametrize("fault", ("error", "other-text", "larger"))
def test_a_failed_packing_keeps_the_first_body(tmp_path, monkeypatch, fault):
    pack = dense_archive._pack

    def broken(raw, filters):
        if fault == "error":
            raise MemoryError
        return pack(raw[:-1], filters) if fault == "other-text" else pack(raw, filters)

    with closing(_store(tmp_path / "career.sqlite", monkeypatch)) as store:
        monkeypatch.setattr(dense_archive, "_pack", broken)
        if fault == "larger":
            store.dense.offer(hashlib.sha256(SLOT.encode()).hexdigest(), SLOT.encode(), 1)
        else:
            slot = store.put_blob(SLOT)
        _settle(store.dense)
        store.dense.replace(store.db)
        assert store.dense.replaced == 0 and store.dense.failed == (fault != "larger")
        if fault != "larger":
            assert store.get_blob(slot) == SLOT and _body(store, slot)[:6] != XZ_MAGIC


def test_a_full_line_is_skipped_and_close_does_not_wait_for_it(tmp_path, monkeypatch):
    import threading

    running, go = threading.Event(), threading.Event()
    calls = []

    def slow(raw, digest):
        calls.append(digest)
        running.set()
        go.wait(20)

    monkeypatch.setattr(dense_archive, "dense_body", slow)
    store = _store(tmp_path / "career.sqlite", monkeypatch)
    raw = SLOT.encode()
    store.dense.offer("first", raw, len(raw))
    assert running.wait(20)
    for number in range(dense_archive.WAITING + 3):
        store.dense.offer(str(number), raw, len(raw))
    assert store.dense.skipped == 3
    go.set()
    store.close()
    assert len(calls) <= 2


def test_compaction_tool_keeps_every_value_and_can_run_again(tmp_path, monkeypatch):
    from tools.compact_gen2_history import compact

    monkeypatch.delenv(dense_archive.FLAG, raising=False)
    career = _migrate(tmp_path)
    packed = tmp_path / "packed.sqlite"
    _copy(career, packed)

    def content(path):
        with closing(sqlite3.connect(path)) as con:
            blobs = {}
            for digest, body in con.execute("SELECT digest, body FROM l5_blobs"):
                raw = lzma.decompress(body) if body[:6] == XZ_MAGIC else zlib.decompress(body)
                assert hashlib.sha256(raw).hexdigest() == digest
                blobs[digest] = raw
            return blobs, [con.execute(f"SELECT * FROM {name} ORDER BY 1, 2").fetchall()
                           for name in ("l5_meta", "l5_revisions", "l5_branches", "l5_index")]

    before = content(packed)
    first = compact(packed, threads=2, vacuum=True)
    assert first["replaced"] > 0 and first["bytes_after"] < first["bytes_before"]
    assert content(packed) == before == content(career)
    assert compact(packed, threads=1)["replaced"] == 0
    assert os.path.getsize(packed) < os.path.getsize(career)
