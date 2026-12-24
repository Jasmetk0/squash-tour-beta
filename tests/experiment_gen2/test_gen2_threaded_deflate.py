"""One text deflated in parts is one ordinary zlib stream that the strict store reads."""

import os
import random
import zlib
from contextlib import closing

import pytest

from beta_engine.experiment_gen2 import threaded_deflate
from beta_engine.experiment_gen2.l5store import L5Store

PART = threaded_deflate.PART_BYTES
RANDOM = random.Random(7)
TEXT = "".join(f'{{"rally":{index},"pace":{RANDOM.random():.4f}}},' for index in range(120_000)).encode()


@pytest.fixture
def threaded(monkeypatch):
    monkeypatch.setenv(threaded_deflate.FLAG, "1")
    monkeypatch.setattr(threaded_deflate, "_cpu_budget", lambda: 4)


@pytest.mark.parametrize("raw", [
    TEXT, TEXT[:2 * PART], TEXT[:2 * PART + 1], TEXT[:4 * PART - 1], os.urandom(3 * PART + 5), bytes(5 * PART)])
@pytest.mark.parametrize("level", (1, 6, 9))
def test_parts_form_one_complete_stream(threaded, raw, level):
    body = threaded_deflate.compress(raw, level)
    reader = zlib.decompressobj()
    assert reader.decompress(body) + reader.flush() == raw
    assert reader.eof and not reader.unused_data and not reader.unconsumed_tail
    serial = zlib.compress(raw, level)
    assert body != serial and body[:2] == serial[:2]
    assert len(body) <= len(serial) * 1.01 + 64


def test_small_texts_single_cores_and_the_default_stay_serial(monkeypatch, threaded):
    small = TEXT[:threaded_deflate.MIN_BYTES - 1]
    assert threaded_deflate.compress(small, 6) == zlib.compress(small, 6)
    monkeypatch.setattr(threaded_deflate, "_cpu_budget", lambda: 1)
    assert threaded_deflate.compress(TEXT, 6) == zlib.compress(TEXT, 6)
    monkeypatch.setattr(threaded_deflate, "_cpu_budget", lambda: 4)
    monkeypatch.delenv(threaded_deflate.FLAG)
    assert threaded_deflate.compress(TEXT, 6) == zlib.compress(TEXT, 6)


def test_the_store_reads_and_deduplicates_both_forms(monkeypatch, threaded, tmp_path):
    text = TEXT.decode()
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        digest = store.put_blob(text)
        assert store.get_blob(digest) == text
        monkeypatch.delenv(threaded_deflate.FLAG)
        assert store.put_blob(text) == digest  # the same text is stored once
        assert store.db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == (1,)
        assert store.get_blob(digest) == text


def test_a_failed_part_stores_nothing(monkeypatch, threaded, tmp_path):
    def failing(*_):
        raise MemoryError("injected")

    monkeypatch.setattr(threaded_deflate, "_part", failing)
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        with pytest.raises(MemoryError):
            store.put_blob(TEXT.decode())
        assert store.db.execute("SELECT COUNT(*) FROM l5_blobs").fetchone() == (0,)
