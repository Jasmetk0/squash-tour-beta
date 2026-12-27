"""Two independent slot encodings and transactional read-through of staged bytes."""

from contextlib import closing
import hashlib
from types import SimpleNamespace
import zlib

import pytest

from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink
from beta_engine.experiment_gen2.slot_encoding import SlotEncoding


def test_staged_bytes_keep_reader_and_saved_blob_contract(tmp_path):
    raw = b'{"events":[1,2,3]}'
    digest = hashlib.sha256(raw).hexdigest()
    with closing(L5Store(tmp_path / "slots.sqlite", create=True)) as store:
        sink = _Sink(store)
        previous = store.put_blob("[]")
        assert sink.put_blob(raw) == digest
        assert not store.has_blob(digest)
        assert sink.get_blob(digest) == raw.decode()
        assert sink.get_json(digest) == {"events": [1, 2, 3]}
        assert sink.get_blobs([digest, previous]) == {digest: raw.decode(), previous: "[]"}
        store.db.execute("BEGIN")
        sink.flush()
        assert store.get_blob(digest) == raw.decode()
        assert store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone() == (zlib.compress(raw),)
        store.db.rollback()
        assert not store.has_blob(digest)


def test_second_serialization_still_rejects_an_intervening_change():
    rt = object.__new__(L5Runtime)
    rt._digests = {}
    rt._week_text = None
    event = GlobalSlot.model_construct()
    rt._slot_encoding = SlotEncoding(rt, {})
    rt._slot_encoding.checkpoint_event = event
    encoded = iter((b'{"number":1}', b'{"number":2}'))
    rt._native_writer = SimpleNamespace(model=lambda _: next(encoded))
    first = rt._canonical_text(event)
    assert type(first) is bytes
    rt._slot_encoding.checkpoint_text = first
    with pytest.raises(G2IntegrityError, match="content changed"):
        rt._verify_slot_encoding(event)


def test_slot_fallback_keeps_strict_utf8_and_cross_checks_bytes():
    writer = SimpleNamespace(model=lambda _: "Ž".encode())
    rt = SimpleNamespace(_slot_encoding=SlotEncoding(None, {}), _native_writer=writer)
    slot = GlobalSlot.model_construct()
    assert L5Runtime._canonical_text(rt, slot) == "Ž"
    writer.model = lambda _: b"\xff"
    with pytest.raises(UnicodeDecodeError):
        L5Runtime._canonical_text(rt, slot)
    encoding = rt._slot_encoding
    encoding.checkpoint_text = b"abc"
    digest = hashlib.sha256(b"abc").hexdigest()
    assert encoding.agrees(digest, None)
    assert not encoding.agrees("0" * 64, None)
    assert not encoding.agrees(digest, "abd")
    assert encoding.agrees(digest, "abc")
