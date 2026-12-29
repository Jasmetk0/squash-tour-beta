"""Checked bounded reads for L5 open/replay reconstruction."""

from contextlib import closing
import gc
import hashlib
import sqlite3
import threading
import weakref
import zlib

from pydantic import BaseModel
import pytest

from beta_engine.domain.tournaments.inspection_inputs import (
    inspection_inputs,
    saved_load_inputs,
    verified_plan,
)
from beta_engine.experiment_gen2 import runtime_l2
from beta_engine.experiment_gen2.l5store import READ_AHEAD, L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError

pytestmark = pytest.mark.pr_critical


def test_repeat_segment_proves_the_current_row_and_digest(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2 import l5store

    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        text = '{"kind":"g2.l5.segment.v1","seq":"cp.events"}'
        key = store.put_blob(text)
        other = store.put_blob(text.replace("cp.events", "tour.receipts"))
        with closing(store.fresh_reader()) as reader:
            first = reader.get_json(key)
            first["seq"] = "mutated"
            body = store._read_blob_body(key)
            assert reader._segment_bytes == {body: text.encode()}
            assert store._segment_bytes == {}
            with monkeypatch.context() as patch:
                def unexpected_inflate(*args):
                    pytest.fail("Identical segment was decompressed again")

                patch.setattr(zlib, "decompressobj", unexpected_inflate)
                reader.read_trace = {}
                assert reader.get_blobs([key]) == {key: text}
                assert reader.get_json(key)["seq"] == "cp.events"
                assert reader.read_trace == {key: l5store.packed_digest(body)}
                assert reader.counters.blobs_read == 3
                store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, other))
                with pytest.raises(G2IntegrityError, match="does not match"):
                    reader.get_blob(other)
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body + b"x", key))
            with pytest.raises(G2IntegrityError, match="trailing"):
                reader.get_blobs([key])
            store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (key,))
            with pytest.raises(G2IntegrityError, match="missing"):
                reader.get_blob(key)
        assert not reader._segment_bytes


def test_segment_inflation_storage_is_bounded_and_eviction_is_lossless(tmp_path):
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        fmt = '{"kind":"g2.l5.segment.v1","seq":"%s"}'
        for name in ("x" * 2049, "".join(hashlib.sha256(bytes([i])).hexdigest() for i in range(30))):
            text = fmt % name
            assert store.get_blob(store.put_blob(text)) == text
        assert not store._segment_bytes
        for i in range(1025):
            text = fmt % i
            assert store.get_blob(store.put_blob(text)) == text
        assert len(store._segment_bytes) == 1
        first = fmt % 0
        assert store.get_blob(hashlib.sha256(first.encode()).hexdigest()) == first


def test_iter_blobs_preserves_order_duplicates_and_bounded_batches(tmp_path, monkeypatch):
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        texts = [f"record-{i}" for i in range(19)]
        ids = [store.put_blob(text) for text in texts]
        requested = [ids[i] for i in (0, 5, 5, 3, 10, 4, 17, 18, 5, 1)]
        original = store.get_blobs
        batches = []

        def observed(values):
            batches.append(tuple(values))
            return original(values)

        monkeypatch.setattr(store, "get_blobs", observed)
        actual = list(store.iter_blobs(iter(requested), batch_size=3))
        assert [d for d, _ in actual] == requested
        assert [text for _, text in actual] == [texts[ids.index(d)] for d in requested]
        assert [len(batch) for batch in batches] == [3, 3, 3, 1]
        assert list(store.iter_blobs([])) == []
        for invalid in (0, -1, 501, True, 1.5):
            with pytest.raises(ValueError, match="batch size"):
                list(store.iter_blobs(requested, batch_size=invalid))


@pytest.mark.parametrize("damage", ["missing", "wrong_hash", "trailing_bytes"])
def test_iter_blobs_fails_closed_in_a_later_batch(tmp_path, damage):
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        first = store.put_blob("first")
        second = store.put_blob("second")
        bad = store.put_blob("third")
        if damage == "missing":
            store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (bad,))
        else:
            body = (zlib.compress(b"not-third") if damage == "wrong_hash"
                    else zlib.compress(b"third") + b"trailing")
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, bad))
        stream = store.iter_blobs((first, second, bad), batch_size=2)
        assert next(stream) == (first, "first")
        assert next(stream) == (second, "second")
        with pytest.raises(G2IntegrityError):
            next(stream)


def test_read_ahead_equals_single_reads_and_their_counters(tmp_path):
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        texts = [f"zápas-{i}-🏸" * (i + 1) for i in range(19)]
        ids = [store.put_blob(text) for text in texts]
        requested = [ids[i] for i in (0, 5, 5, 3, 10, 4, 17, 18, 5, 1)]
        before = store.counters.as_dict()
        expected = [(digest, store.get_utf8_bytes(digest)) for digest in requested]
        single = store.counters.as_dict()
        assert list(store.iter_utf8_bytes(iter(requested))) == expected
        ahead = store.counters.as_dict()
        assert {key: single[key] - before[key] for key in before} == {
            key: ahead[key] - single[key] for key in before}
        assert list(store.iter_utf8_bytes([])) == []


@pytest.mark.parametrize("damage", ["missing", "wrong_hash", "trailing_bytes", "not_utf8", "null_id"])
@pytest.mark.parametrize("position", range(6))
def test_read_ahead_fails_at_the_damaged_position(tmp_path, damage, position):
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        ids = [store.put_blob(f"record-{i}") for i in range(6)]
        bad = ids[position]
        if damage == "missing":
            store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (bad,))
        elif damage == "null_id":
            ids[position] = None
        elif damage == "not_utf8":
            raw = b"\xff\xfe"
            ids[position] = hashlib.sha256(raw).hexdigest()
            store.db.execute("UPDATE l5_blobs SET digest=?, body=? WHERE digest=?",
                             (ids[position], zlib.compress(raw), bad))
        else:
            body = (zlib.compress(b"other") if damage == "wrong_hash"
                    else zlib.compress(f"record-{position}".encode()) + b"trailing")
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, bad))
        stream = store.iter_utf8_bytes(ids)
        for i in range(position):
            assert next(stream) == (ids[i], f"record-{i}".encode())
        with pytest.raises(UnicodeDecodeError if damage == "not_utf8" else G2IntegrityError):
            next(stream)
        with pytest.raises(StopIteration):
            next(stream)


@pytest.mark.parametrize("source_fails", [False, True])
def test_read_ahead_keeps_other_errors_at_their_position(tmp_path, monkeypatch, source_fails):
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        ids = [store.put_blob(f"record-{i}") for i in range(6)]
        original = store._read_blob_body

        def read(digest):
            if digest == ids[3] and not source_fails:
                raise sqlite3.OperationalError("disk I/O error")
            return original(digest)

        def digests():
            yield from ids[:3]
            if source_fails:
                raise sqlite3.OperationalError("disk I/O error")
            yield from ids[3:]

        monkeypatch.setattr(store, "_read_blob_body", read)
        seen = []
        with pytest.raises(sqlite3.OperationalError):
            for digest, _ in store.iter_utf8_bytes(digests()):
                seen.append(digest)
        assert seen == ids[:3]


@pytest.mark.parametrize("damage", ["missing", "corrupt"])
def test_failed_read_ahead_releases_everything_decoded_before(tmp_path, damage):
    """A failed Restore probe must not keep its graph: its heap may already be frozen."""
    class Decoded:
        pass

    def load(store, ids, kept):
        events = []
        for _ in store.iter_utf8_bytes(ids):
            events.append(Decoded())
            kept.append(weakref.ref(events[-1]))

    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        ids = [store.put_blob(f"record-{i}") for i in range(6)]
        if damage == "missing":
            store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (ids[4],))
        else:
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"x\x9cbad", ids[4]))
        kept = []
        gc.disable()
        try:
            try:  # pytest.raises would itself keep the traceback
                load(store, ids, kept)
            except G2IntegrityError:
                failed = True
            assert failed and len(kept) == 4
            assert not any(reference() for reference in kept)
        finally:
            gc.enable()


def test_read_ahead_is_bounded_and_can_be_abandoned(tmp_path, monkeypatch):
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        ids = [store.put_blob(f"record-{i}") for i in range(20)]
        read = []
        original = store._read_blob_body
        monkeypatch.setattr(store, "_read_blob_body", lambda digest: read.append(digest) or original(digest))
        stream = store.iter_utf8_bytes(ids)
        for i in range(4):
            next(stream)
            assert len(read) <= i + READ_AHEAD
        stream.close()
        assert len(read) <= 3 + READ_AHEAD
        assert not [t for t in threading.enumerate() if t.name.startswith("g2-l5-read")]
        assert store.get_blob(ids[0]) == "record-0"


@pytest.fixture
def clean_heap():
    enabled = gc.isenabled()
    gc.unfreeze()
    yield
    gc.unfreeze()
    (gc.enable if enabled else gc.disable)()


def test_loading_heap_restores_the_collector_and_keeps_frozen_decodes(clean_heap, monkeypatch):
    monkeypatch.delenv("G2_GC_FREEZE", raising=False)
    gc.enable()
    with runtime_l2._loading_heap():
        assert not gc.isenabled()
        runtime_l2._freeze_heap()
    assert gc.isenabled()
    assert gc.get_freeze_count() > 0


@pytest.mark.parametrize("borrowed", [False, True])
def test_failed_load_unfreezes_only_its_own_heap(clean_heap, monkeypatch, borrowed):
    monkeypatch.delenv("G2_GC_FREEZE", raising=False)
    gc.enable()
    runtime_l2._freeze_heap()
    with pytest.raises(G2IntegrityError), runtime_l2._loading_heap(borrowed=borrowed):
        raise G2IntegrityError("damaged")
    assert gc.isenabled()
    assert (gc.get_freeze_count() > 0) is borrowed


def test_loading_heap_respects_the_disabled_freeze(clean_heap, monkeypatch):
    monkeypatch.setenv("G2_GC_FREEZE", "0")
    with runtime_l2._loading_heap():
        runtime_l2._freeze_heap()
    assert gc.get_freeze_count() == 0


@pytest.mark.parametrize("scope, kept", [(inspection_inputs, 15), (saved_load_inputs, 124)])
def test_draw_plans_are_reused_up_to_the_scope_limit(scope, kept):
    class Row(BaseModel):
        value: int

    built = []

    def build(draw):
        built.append(draw.value)
        return Row(value=-draw.value)

    binding = Row(value=0)
    with scope():
        for _ in range(2):
            for value in range(140):
                assert verified_plan(binding, Row(value=value), build).value == -value
    assert built == [*range(140), *range(kept, 140)]


def test_changed_draw_plan_is_rebuilt_within_a_load():
    class Row(BaseModel):
        value: int

    binding, draw = Row(value=0), Row(value=1)
    with saved_load_inputs():
        verified_plan(binding, draw, lambda _: Row(value=5)).value = 6
        assert verified_plan(binding, draw, lambda _: Row(value=7)).value == 7
