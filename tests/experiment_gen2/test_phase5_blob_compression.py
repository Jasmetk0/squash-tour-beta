"""Phase 5 isolated L5 write-cost probe. Exercise both encodings and integrity failures."""

from contextlib import closing
import hashlib
import zlib

import pytest

from beta_engine.experiment_gen2.l5store import G2IntegrityError, L5Store


def raw_body(store, key):
    return store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (key,)).fetchone()[0]


@pytest.mark.parametrize("size", (65535, 65536, 65537, 2**20))
@pytest.mark.parametrize("mode", (None, "0", "1", "invalid"))
def test_byte_threshold_and_reader_independence(tmp_path, monkeypatch, mode, size):
    path = tmp_path / "store.sqlite"
    monkeypatch.delenv("G2_L5_FAST_BLOBS", raising=False)
    if mode is not None:
        monkeypatch.setenv("G2_L5_FAST_BLOBS", mode)
    text = "ř" * (size // 2) + "x" * (size % 2)
    raw = text.encode("utf-8")
    assert len(raw) == size
    with closing(L5Store(path, create=True)) as store:
        key = store.put_blob(text)
        assert key == hashlib.sha256(raw).hexdigest()
        level = 3 if mode == "1" and size >= 65536 else 6
        expected = zlib.compress(raw, level)
        assert raw_body(store, key) == expected
        assert store.counters.bytes_written == len(expected)
    monkeypatch.setenv("G2_L5_FAST_BLOBS", "0" if mode == "1" else "1")
    with closing(L5Store(path)) as reopened:
        assert reopened.get_blob(key) == text
        assert reopened.get_blobs([key]) == {key: text}
        assert reopened.put_blob(text) == key and reopened.counters.blobs_written == 0
        assert raw_body(reopened, key) == expected
        assert reopened.db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]


@pytest.mark.parametrize("mode", ("0", "1"))
@pytest.mark.parametrize("damage", ("truncated", "trailing", "substituted"))
def test_reject_damaged_data(tmp_path, monkeypatch, mode, damage):
    monkeypatch.setenv("G2_L5_FAST_BLOBS", mode)
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        key = store.put_blob("match" * 20000)
        data = raw_body(store, key)
        altered = {
            "truncated": data[:-1], "trailing": data + b"x",
            "substituted": zlib.compress(b"another match"),
        }[damage]
        store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (altered, key))
        with pytest.raises(G2IntegrityError):
            store.get_blob(key)
        with pytest.raises(G2IntegrityError):
            store.get_blobs([key])


def test_mixed_codec_rollback_and_cold_repack(tmp_path, monkeypatch):
    path = tmp_path / "store.sqlite"
    with closing(L5Store(path, create=True)) as store:
        rows = {}
        for mode in ("0", "1"):
            monkeypatch.setenv("G2_L5_FAST_BLOBS", mode)
            text = ("rally" + mode) * 20000
            rows[store.put_blob(text)] = text
        store.db.execute("BEGIN IMMEDIATE")
        discarded = store.put_blob("discarded" * 20000)
        store.db.execute("ROLLBACK")
        assert not store.has_blob(discarded)
        assert store.get_blobs(rows) == rows
        assert store.compact_cold(rows, preset=1)["recompressed"] > 0
    with closing(L5Store(path)) as reopened:
        assert reopened.get_blobs(rows) == rows and not reopened.has_blob(discarded)
