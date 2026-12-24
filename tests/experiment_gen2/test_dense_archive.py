"""Denser stored bodies: same texts, digests and roots, and a valid body after every failure."""

from contextlib import closing
import hashlib
import json
import lzma
import os
from pathlib import Path
import random
import sqlite3
import subprocess
import sys
import threading
import zlib

import pytest

from beta_engine.experiment_gen2 import dense_archive
from beta_engine.experiment_gen2.l5store import XZ_MAGIC, G2IntegrityError, L5Store
from tests.experiment_gen2.test_gen2_hybrid_handoff import _copy, _execute, _migrate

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
        # The thread never writes. A replacement that does not fit on the disk is given up quietly.
        pages = store.db.execute("PRAGMA page_count").fetchone()[0]
        store.db.execute(f"PRAGMA max_page_count={pages}")
        filler = store.db.execute("PRAGMA freelist_count").fetchone()[0]
        assert filler == 0
        store.dense.replace(store)
        assert not store.db.in_transaction and store.dense.failed == 1 and store.dense.replaced == 0
        assert _body(store, slot) == zipped
        store.db.execute("PRAGMA max_page_count=1000000")
        store.dense.offer(slot, SLOT.encode(), len(zipped))
        _settle(store.dense)
        store.dense.replace(store)
        assert not store.db.in_transaction and store.dense.replaced == 1 and store.dense.skipped == 0
        assert _body(store, slot)[:6] == XZ_MAGIC and len(_body(store, slot)) < len(zipped)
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

    def broken(raw, filters, stopped=None):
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
        store.dense.replace(store)
        assert store.dense.replaced == 0 and store.dense.failed == (fault != "larger")
        if fault != "larger":
            assert store.get_blob(slot) == SLOT and _body(store, slot)[:6] != XZ_MAGIC


def test_a_full_line_is_skipped_and_close_does_not_wait_for_it(tmp_path, monkeypatch):
    running, go = threading.Event(), threading.Event()
    calls = []

    def slow(raw, digest, stopped):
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


def test_long_texts_are_limited_and_close_gives_up_the_text_in_work(tmp_path, monkeypatch):
    raw = random.Random(3).randbytes(1 << 16) * 64
    monkeypatch.setattr(dense_archive, "HELD", len(raw) + 1)
    monkeypatch.setattr(dense_archive, "_CHUNK", 1 << 12)
    entered, pack = threading.Event(), dense_archive._pack

    def endless(raw, filters, stopped):
        entered.set()
        assert stopped.wait(20)
        return pack(raw, filters, stopped)

    monkeypatch.setattr(dense_archive, "_pack", endless)
    store = _store(tmp_path / "career.sqlite", monkeypatch)
    dense = store.dense
    dense.offer("longer than the limit alone", raw * 2, len(raw))
    assert entered.wait(20)
    dense.offer("must not wait as well", raw, len(raw))
    assert dense.skipped == 1
    store.close()
    assert dense._thread is None and dense._held == 0 and dense.failed == 1 and dense._done.empty()


def test_without_another_thread_the_store_goes_on_with_zlib(tmp_path, monkeypatch):
    def refused(self):
        raise RuntimeError("can't start new thread")

    store = _store(tmp_path / "career.sqlite", monkeypatch)
    with monkeypatch.context() as patch:
        patch.setattr(threading.Thread, "start", refused)
        slot = store.put_blob(SLOT)
    assert store.dense._thread is None and store.dense._held == 0 and store.dense.skipped == 1
    store.dense.replace(store)
    assert store.get_blob(slot) == SLOT
    store.close()


def test_a_real_save_stores_denser_and_restore_continues_from_it(tmp_path, monkeypatch):
    """The place in the runtime that the tests above do not reach."""
    monkeypatch.delenv(dense_archive.FLAG, raising=False)  # the shared source starts without dense records
    source, proofs = _migrate(tmp_path), []
    for mode in ("0", "1"):
        target = tmp_path / f"{mode}.sqlite"
        _copy(source, target)
        env = {**os.environ, dense_archive.FLAG: mode, "SQUASH_GEN2_CPP_CANONICAL": "off",
               "PYTHONPATH": os.pathsep.join(filter(None, sys.path))}
        env.pop("SQUASH_GEN2_TERMINAL_DIGEST_REUSE", None)  # its proof mode needs the compiled writer
        result = subprocess.run([sys.executable, str(Path(__file__).resolve()), str(target)],
                                capture_output=True, text=True, timeout=180, env=env)
        assert result.returncode == 0, (result.stderr, result.stdout)
        proof = json.loads(result.stdout.splitlines()[-1])
        assert (proof.pop("replaced") > 0) == (proof.pop("dense") > 0) == (mode == "1")
        proofs.append(proof)
    assert proofs[0] == proofs[1]


def _main(path):
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    dense_archive.SMALLEST = 1  # this small career has no long texts
    with closing(L5Store(path, run_id="run")) as store:
        with closing(L5Runtime.open(store, "run", "branch")) as rt:
            opening = rt.head_id
            _execute(rt, "step-0")
            rt.save("first")
            if store.dense is not None:
                _settle(store.dense)
            _execute(rt, "step-1")
            rt.save("second")
            roots = [rt.head_root]
            rt.restore(opening, "back")
            roots.append(rt.head_root)
        replaced = 0 if store.dense is None else store.dense.replaced
        dense = sum(row[0][:6] == XZ_MAGIC for row in store.db.execute("SELECT body FROM l5_blobs"))
    print(json.dumps({"roots": roots, "replaced": replaced, "dense": dense}))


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
    with closing(sqlite3.connect(packed)) as reader:  # somebody still has the career open
        assert reader.execute("SELECT COUNT(*) FROM l5_blobs").fetchone()[0] > 0
        with pytest.raises(SystemExit, match="open elsewhere"):
            compact(packed)
    assert content(packed) == before
    first = compact(packed, threads=2, vacuum=True)
    assert first["replaced"] > 0 and first["bytes_after"] < first["bytes_before"]
    assert content(packed) == before == content(career)
    assert compact(packed, threads=1)["replaced"] == 0
    assert os.path.getsize(packed) < os.path.getsize(career)


if __name__ == "__main__":
    _main(sys.argv[1])
