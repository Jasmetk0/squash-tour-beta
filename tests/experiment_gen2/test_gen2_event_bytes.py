"""Authenticated bytes reach only the strict, unproven Finals event reader."""

import hashlib
import lzma
import zlib
from contextlib import closing
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from beta_engine.experiment_gen2 import history_lookup as h
from beta_engine.experiment_gen2 import l5store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import _event_model

SLOT = '{"accepted":[],"run_id":"žluťoučký","schema_version":"calendar_global_slot.v3"}'
WEEK = '{"advance":{"run_id":"run"}}'


@pytest.fixture
def store(tmp_path):
    with closing(l5store.L5Store(tmp_path / "test.sqlite", create=True)) as db:
        yield db


def _sink(store):
    return SimpleNamespace(store=store, pending={}, get_blob=store.get_blob)


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress])
def test_two_rows_at_a_time_no_reencoding_and_identical_proofs(store, monkeypatch, pack):
    texts = [SLOT, WEEK, " " + SLOT, '{"future":42}', "č"]
    keys = [store.put_blob(text) for text in texts]
    for key, text in zip(keys, texts, strict=True):
        store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (pack(text.encode()), key))
    sink = _sink(store)
    order = [*keys, keys[1]]
    store.read_trace = {}
    before = store.counters.as_dict()
    expected = list(h.read_all(sink, order))
    first = store.counters.as_dict()
    proofs, store.read_trace = store.read_trace, {}
    original, raw = l5store._authenticated_bytes, {}
    read, submitted = store._read_blob_body, []

    def track(key, body):
        result = original(key, body)
        raw.setdefault(key, []).append(result)
        return result

    def request(key):
        submitted.append(key)
        return read(key)

    monkeypatch.setattr(l5store, "_authenticated_bytes", track)
    monkeypatch.setattr(store, "_read_blob_body", request)
    with closing(h.read_all(sink, iter(order), event_bytes=True)) as stream:
        first_value = next(stream)
        assert submitted == keys[:2]
        assert first_value is raw[keys[0]][0]
        values = [first_value, *stream]
    assert values[1] is raw[keys[1]][0] and values[-1] is raw[keys[1]][1]
    assert [type(x) for x in values] == [bytes, bytes, str, str, str, bytes]
    assert [x.decode() if isinstance(x, bytes) else x for x in values] == expected
    assert submitted == order
    assert proofs == store.read_trace
    after = store.counters.as_dict()
    assert {k: after[k] - first[k] for k in first} == {k: first[k] - before[k] for k in first}


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress])
@pytest.mark.parametrize("damage", ["tail", "truncated", "missing", "digest", "utf8"])
def test_damage_keeps_order_and_counts(store, pack, damage):
    ids = [store.put_blob(text) for text in (SLOT, WEEK, "other")]
    bad = ids[1]
    data = WEEK.encode()
    if damage == "utf8":
        data += b"\xe2\x82"
        ids[1] = hashlib.sha256(data).hexdigest()
    body = pack(data if damage != "digest" else b"altered")
    if damage == "tail":
        body += b"!"
    elif damage == "truncated":
        body = body[:-1]
    if damage == "missing":
        store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (bad,))
    else:
        store.db.execute("UPDATE l5_blobs SET digest=?, body=? WHERE digest=?", (ids[1], body, bad))

    def observe(binary):
        store.read_trace = {}
        before = store.counters.as_dict()
        done = []
        error = UnicodeDecodeError if damage == "utf8" else G2IntegrityError
        with pytest.raises(error) as failure:
            for value in h.read_all(_sink(store), ids, event_bytes=binary):
                done.append(value.decode() if isinstance(value, bytes) else value)
        assert done == [SLOT]
        after = store.counters.as_dict()
        return str(failure.value), store.read_trace, {k: after[k] - before[k] for k in after}

    assert observe(True) == observe(False)


def test_close_publishes_only_consumed_proofs(store):
    ids = [store.put_blob(text) for text in (SLOT, WEEK, "other")]
    store.read_trace = {}
    n = store.counters.blobs_read
    with closing(h.read_all(_sink(store), ids, event_bytes=True)) as stream:
        assert next(stream) == SLOT.encode()
    assert set(store.read_trace) == {ids[0]}
    assert store.counters.blobs_read == n + 1


@pytest.mark.parametrize("check_names", [False, True])
@pytest.mark.parametrize("custom", [False, True])
def test_only_the_ordinary_selector_can_opt_in(store, monkeypatch, check_names, custom):
    monkeypatch.setenv(h.DIRECT_FLAG, "verify" if check_names else "0")
    ids = [store.put_blob(text) for text in (SLOT, WEEK)]
    facts = SimpleNamespace(wanted_in_event=lambda *a: None)
    rt = SimpleNamespace(sink=_sink(store), store=store)
    select = (lambda data: _event_model(data)) if custom else _event_model
    values = list(h._fact_texts(rt, ids, {"a"}, select, facts, named_only=True, verify_names=check_names))
    assert [k for k, _, _ in values] == ids
    for _, text, whole in values:
        assert whole and type(text) is (str if check_names or custom else bytes)
        # A recognized prefix remains a hint. Incomplete models still fail.
        with pytest.raises(ValidationError):
            h.decode_event(text, select)


def test_single_and_pending_texts_still_use_the_sink(store):
    ids = [store.put_blob(text) for text in (SLOT, WEEK)]
    sink = _sink(store)
    assert list(h.read_all(sink, ids[:1], event_bytes=True)) == [SLOT]
    sink.pending[ids[0]] = SLOT
    assert list(h.read_all(sink, ids, event_bytes=True)) == [SLOT, WEEK]
    sink.get_blob = lambda _: "changed"
    with pytest.raises(G2IntegrityError, match="Pending history"):
        list(h.read_all(sink, ids, event_bytes=True))


def test_verify_choice_is_captured_before_readers_start(store, monkeypatch):
    from beta_engine.experiment_gen2 import archive_workers, finals_ahead

    texts = [SLOT, '{"accepted":[{"match_id":"míč"}]}']
    ids = [store.put_blob(text) for text in texts]
    facts = SimpleNamespace(
        wanted_in_event=lambda *a: None, unproven_events=lambda *a: set(ids),
        learn_event=lambda *a: None,
    )
    rt = SimpleNamespace(
        sink=_sink(store), store=store, _replay=False, pending=[], _check_head=lambda: None,
        run_id="run", branch_id="branch", pointer_id="branch", head_id="head", head_root="root",
        draft_version=0, cp=SimpleNamespace(events=()), closed={"cp.events": SimpleNamespace(root="cp")},
        _segment_element=lambda *a: {"start": 0, "elements": ids},
    )
    match = SimpleNamespace(match_id="míč", run_id="run", branch_id="branch")
    observed = []

    def switch(*args):
        monkeypatch.setenv(h.DIRECT_FLAG, "0")

    def accept(reader, text, model):
        observed.append(text)
        return () if len(observed) == 1 else (match,)

    monkeypatch.setattr(archive_workers, "absent_events", switch)
    monkeypatch.setattr(h, "archive_facts", lambda *a: facts)
    monkeypatch.setattr(finals_ahead, "learn_answers", lambda *a: None)
    monkeypatch.setattr(h, "_accepted", accept)
    monkeypatch.setenv(h.DIRECT_FLAG, "verify")
    assert h.grouped_matches(rt, ["míč"], _event_model, named_only=True) == (match,)
    assert observed == texts


@pytest.mark.parametrize("text", [
    '{"accepted":[',
    '{"accepted":["\\ud800"]}',
    '{"advance":{"run_id":"hráč"}',
    '{"accepted":[]}X',
])
def test_bad_event_json_preserves_the_original_text_error(text):
    import json

    def failure(raw):
        with pytest.raises(ValidationError) as caught:
            h.decode_event(raw, _event_model)
        error = caught.value
        assert error.error_count() == 1
        assert error.errors()[0]["type"] == "json_invalid"
        return error.title, str(error), json.dumps(error.errors()), error.json()

    assert failure(text.encode()) == failure(text)
