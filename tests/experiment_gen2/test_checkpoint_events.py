"""Differential checks against L5Store's full reader on real SQLite blobs."""

import gc
import hashlib
import lzma
import sqlite3
import threading
import weakref
import zlib
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import pytest

from beta_engine.experiment_gen2 import checkpoint_events as events
from beta_engine.experiment_gen2 import l5_blocks, l5store
from beta_engine.experiment_gen2.ledger import G2IntegrityError

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def store(tmp_path, monkeypatch):
    # Force many batches, including both compressed and decoded boundaries.
    monkeypatch.setattr(events, "_INPUT_BYTES", 13)
    monkeypatch.setattr(l5_blocks, "BLOCK_BYTES", 11)
    monkeypatch.setattr(events, "_BATCH", 2)
    with closing(l5store.L5Store(tmp_path / "events.sqlite", create=True)) as db:
        yield db


def _insert(store, data, pack=zlib.compress, *, corrupt=None):
    key = hashlib.sha256(data).hexdigest()
    body = pack(data)
    if corrupt:
        body = corrupt(body)
    store.db.execute("INSERT INTO l5_blobs VALUES (?,?)", (key, body))
    return key


def _observe(store, operation):
    # Both proof sinks, including repeats, must be updated on the calling thread.
    owner = threading.get_ident()
    seen = []

    class Proofs:
        def learn_packed(self, digest, packed):
            assert owner == threading.get_ident()
            seen.append((digest, packed))

    store.counters = l5store.Counters()
    store.read_trace = {}
    store.archive_facts = Proofs()
    try:
        result = operation()
    except (G2IntegrityError, LookupError, UnicodeDecodeError) as error:
        result = (
            type(error),
            None if isinstance(error, UnicodeDecodeError) else str(error),
        )
    return result, store.counters.as_dict(), store.read_trace, seen


def _compare(store, make_source, count=0):
    def reference():
        state = hashlib.sha256(b"prefix")
        n = count
        for _, body in store.iter_utf8_bytes(make_source()):
            if n:
                state.update(b",")
            state.update(body)
            n += 1
        return state.hexdigest(), n

    def streamed():
        state, n = events.extend(store, make_source(), hashlib.sha256(b"prefix"), count)
        return state.hexdigest(), n

    expected = _observe(store, reference)
    actual = _observe(store, streamed)
    assert actual == expected
    return actual


@pytest.mark.parametrize("count", [0, 3])
@pytest.mark.parametrize("ahead", [1, 2, 3, 5])
def test_exact_order_repeated_events_empty_sequences_and_utf8(
    store, count, ahead, monkeypatch
):
    monkeypatch.setattr(l5store, "READ_AHEAD", ahead)
    text = b"a" * 10 + "č🐿".encode() + b"." * 101
    first = _insert(store, text)
    second = _insert(store, text[::-1].hex().encode(), lzma.compress)
    third = _insert(store, b"")
    keys = [first, first, third, second, first]
    result, counters, trace, seen = _compare(store, lambda: iter(keys), count)
    assert result[1] == count + len(keys)
    assert counters["blobs_read"] == len(keys)
    assert [key for key, _ in seen] == keys and set(trace) == set(keys)
    assert _compare(store, lambda: iter(()), count)[0][1] == count


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress])
@pytest.mark.parametrize(
    "damage",
    ["truncated", "trailing", "multiple", "digest", "utf8", "invalid_end", "both"],
)
def test_damage_commits_no_later_proof_and_preserves_error_precedence(
    store, pack, damage
):
    first = _insert(store, b"abc")
    last = _insert(store, b"later")
    raw = b"x" * 128
    corrupt = {
        "truncated": lambda body: body[:-1],
        "trailing": lambda body: body + b"\0",
        "multiple": lambda body: body + pack(b""),
        "digest": lambda _: pack(raw + b"changed"),
        "both": lambda _: pack(b"\xff" + raw),
    }.get(damage)
    if damage == "utf8":
        raw = b"\xff" + raw
    elif damage == "invalid_end":
        raw += b"\xc3"
    bad = _insert(store, raw, pack, corrupt=corrupt)
    result, _, trace, _ = _compare(store, lambda: iter([first, bad, last]))
    assert result[0] is (
        UnicodeDecodeError if damage in {"utf8", "invalid_end"} else G2IntegrityError
    )
    assert last not in trace


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress])
def test_exact_size_limit_and_one_byte_over(store, pack, monkeypatch):
    data = b"z" * 66
    key = _insert(store, data, pack)
    monkeypatch.setattr(l5store, "MAX_BODY_BYTES", len(data))
    assert _compare(store, lambda: [key])[0][1] == 1
    monkeypatch.setattr(l5store, "MAX_BODY_BYTES", len(data) - 1)
    result, counters, trace, _ = _compare(store, lambda: [key])
    assert result[0] is G2IntegrityError and not trace and not counters["blobs_read"]


@pytest.mark.parametrize("earlier", [True, False])
@pytest.mark.parametrize("error", ["source", "missing", "null"])
def test_queued_errors_and_counters_follow_saved_order(store, earlier, error):
    first = _insert(store, b"first")
    second = _insert(store, b"second", corrupt=(lambda _: b"bad") if earlier else None)

    def inputs():
        yield first
        yield second
        if error == "source":
            raise LookupError("bad segment")
        yield None if error == "null" else "not-present"

    result, counters, trace, _ = _compare(store, inputs)
    assert counters["blobs_read"] == len(trace) == (1 if earlier else 2)
    if earlier:
        assert "does not inflate" in result[1]


def test_extension_is_private_until_the_last_batch_passes(store):
    state = hashlib.sha256(b"initial")
    before = state.hexdigest()
    key = _insert(store, b"q" * 201, corrupt=lambda body: body[:-1])
    with pytest.raises(G2IntegrityError):
        events.extend(store, [key], state, 1)
    assert state.hexdigest() == before
    assert not any(t.name.startswith("g2-checkpoint") for t in threading.enumerate())


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress])
@pytest.mark.parametrize(
    "bad", [b"\xff", b"\xe2\x82", b"\xe2\x82x", b"\xff" + b"z" * 140]
)
def test_error_note_locates_bad_or_split_utf8_in_the_whole_event(store, pack, bad):
    prefix = b"x" * 120
    key = _insert(store, prefix + bad, pack)
    with pytest.raises(UnicodeDecodeError) as caught:
        events.extend(store, [key], hashlib.sha256(), 0)
    assert caught.value.__notes__ == [
        "Invalid UTF-8 at byte 120 of the uncompressed L5 event"
    ]
    assert store.counters.bytes_read == len(prefix) + len(bad)


@pytest.mark.parametrize("damage", ["truncated", "digest", "utf8"])
def test_failed_read_releases_reader_without_cyclic_gc(store, damage):
    # Fail after several batches, with other bodies still in flight.
    raw = b"q" * 201
    corrupt = {
        "truncated": lambda body: body[:-1],
        "digest": lambda _: zlib.compress(raw + b"changed"),
    }.get(damage)
    key = _insert(store, raw + (b"\xff" if damage == "utf8" else b""), corrupt=corrupt)
    expected = UnicodeDecodeError if damage == "utf8" else G2IntegrityError
    enabled = gc.isenabled()
    gc.disable()
    try:
        with closing(store.fresh_reader()) as reader:
            alive = weakref.ref(reader)
            with pytest.raises(expected):
                events.extend(reader, [key] * 3, hashlib.sha256(), 0)
        del reader
        assert alive() is None
    finally:
        if enabled:
            gc.enable()


@pytest.mark.parametrize("pinned", [False, True])
@pytest.mark.parametrize("changed", [False, True])
def test_wal_writer_between_reads_of_the_same_event(store, pinned, changed):
    raw = b"event" * 40
    key = _insert(store, raw)
    original = zlib.compress(raw)
    replacement = lzma.compress(raw + (b"!" if changed else b""), preset=0)
    update = "UPDATE l5_blobs SET body=? WHERE digest=?"

    def publish():
        with closing(sqlite3.connect(store.path, isolation_level=None)) as writer:
            writer.execute(update, (replacement, key))

    with closing(store.fresh_reader()) as reader, ThreadPoolExecutor(1) as pool:

        def source():
            store.db.execute(update, (original, key))
            if pinned:
                reader.db.execute("BEGIN")
            try:
                yield key
                pool.submit(publish).result(timeout=10)
                yield key
            finally:
                if pinned:
                    reader.db.rollback()

        result, _, _, proofs = _compare(reader, source)
        assert reader._read_blob_body(key) == replacement

    expected = [(key, l5store.packed_digest(original))]
    if changed and not pinned:
        assert result[0] is G2IntegrityError
    else:
        assert result[1] == 2
        second = original if pinned else replacement
        expected.append((key, l5store.packed_digest(second)))
    assert proofs == expected


def test_alternate_readers_own_authentication(store):
    key = _insert(store, b"one")

    class Overlay:
        def iter_utf8_bytes(self, digests):
            yield from store.iter_utf8_bytes(digests)

    state, n = events.extend(Overlay(), [key, key], hashlib.sha256(), 0)
    assert state.hexdigest() == hashlib.sha256(b"one,one").hexdigest()
    assert n == 2


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress])
@pytest.mark.parametrize("input_bytes", [13, 128 * 1024])
@pytest.mark.parametrize("excess", [0, 1])
def test_limit_precedes_bad_trailer_only_when_exceeded(store, pack, input_bytes, excess, monkeypatch):
    monkeypatch.setattr(events, "_INPUT_BYTES", input_bytes)
    monkeypatch.setattr(l5_blocks, "BLOCK_BYTES", 256 * 1024)
    monkeypatch.setattr(l5store, "MAX_BODY_BYTES", 66)
    key = _insert(store, b"x" * (66 + excess), pack, corrupt=lambda b: b[:-1] + bytes([b[-1] ^ 1]))
    result, counters, trace, _ = _compare(store, lambda: [key])
    assert result[0] is G2IntegrityError and not trace and not counters["blobs_read"]


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress])
@pytest.mark.parametrize("input_bytes", [1, 13, 128 * 1024])
@pytest.mark.parametrize("block", [11, 64, 256 * 1024])
@pytest.mark.parametrize("size", [63, 64, 65])
def test_limit_and_corrupt_checksum_before_end(store, pack, input_bytes, block, size, monkeypatch):
    def damage(body):
        if pack is zlib.compress:
            return body[:-1] + bytes([body[-1] ^ 1]) + b"extra"
        # Last byte of the Index CRC32 immediately before the XZ footer.
        return body[:-13] + bytes([body[-13] ^ 1]) + body[-12:]

    monkeypatch.setattr(events, "_INPUT_BYTES", input_bytes)
    monkeypatch.setattr(l5_blocks, "BLOCK_BYTES", block)
    monkeypatch.setattr(l5store, "MAX_BODY_BYTES", 64)
    key = _insert(store, b"x" * size, pack, corrupt=damage)
    result, counters, trace, _ = _compare(store, lambda: [key])
    assert result[0] is G2IntegrityError and not trace and not counters["blobs_read"]


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress])
@pytest.mark.parametrize("excess", [0, 1])
def test_corrupt_checksum_after_multiple_input_slices(store, pack, excess, monkeypatch):
    step = l5_blocks.CHECKPOINT_INPUT_BYTES
    data = hashlib.shake_256(b"checkpoint").hexdigest(step + 1)

    def damage(body):
        assert len(body) > step
        return body[:-1] + bytes([body[-1] ^ 1])

    monkeypatch.setattr(events, "_INPUT_BYTES", step)
    monkeypatch.setattr(l5_blocks, "BLOCK_BYTES", 256 * 1024)
    monkeypatch.setattr(l5store, "MAX_BODY_BYTES", len(data) - excess)
    key = _insert(store, data.encode(), pack, corrupt=damage)
    result, counters, trace, _ = _compare(store, lambda: [key])
    assert result[0] is G2IntegrityError and not trace and not counters["blobs_read"]
