"""Membership evidence is never a substitute for reading saved bytes."""

import json
from contextlib import closing
from types import SimpleNamespace as Record

import pytest

from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def saved(tmp_path, monkeypatch):
    with closing(L5Store(tmp_path / "m.db", create=True)) as store:
        rt = object.__new__(L5Runtime)
        rt.store, rt.counters, rt.sink = store, store.counters, _Sink(store)
        rt.run_id, rt.pointer_id, rt.branch_id = "run", "ptr", "branch"
        rt.head_id, rt.head_root, rt.draft_version = "s", "root", 0
        rt.cp, rt.pending = Record(events=()), []
        rt._check_head = lambda: None
        seq = ClosedSeq("cp.events")
        rt.closed = {seq.name: seq}
        bodies = [store.put_blob(k) for k in ("a", "b", "c")]
        segment = seq.append(store, bodies, ["match:" + key for key in "abc"], start=0)
        calls = []

        def decode(text, select):
            calls.append(text)
            owner = {"run_id": "run", "branch_id": "branch"}
            match = Record(**owner, match_id=text, result={"winner": text})
            return Record(**owner, accepted=(match,))

        monkeypatch.setattr(history_lookup, "decode_event", decode)
        yield rt, calls, (*bodies, segment)


def test_absences_belong_to_one_query_and_never_supply_the_result(saved):
    rt, calls, _ = saved
    rt.match_detail("c").result["winner"] = "modified"
    assert rt.match_detail("c").result["winner"] == "c"
    assert calls == list("abcc")
    assert rt.match_detail("a").match_id == "a"
    assert rt.match_detail("b").match_id == "b"
    assert len(rt._absent_matches[1]) == 2
    calls.clear()
    rt.match_detail("c")
    assert calls == list("abc")


@pytest.mark.parametrize("index", range(4))
@pytest.mark.parametrize("writer", ["external", "local", "staged"])
def test_damage_to_earlier_event_or_target_after_success(saved, index, writer):
    rt, _, keys = saved
    rt.match_detail("c")
    rt.match_detail("c")
    digest = keys[index]
    if writer == "staged":
        rt.sink.pending[digest] = "changed"
    else:
        with closing(L5Store(rt.store.path)) as second:
            db = rt.store.db if writer == "local" else second.db
            assert db.execute("DELETE FROM l5_blobs WHERE digest=?", (digest,)).rowcount == 1
    with pytest.raises(G2IntegrityError):
        rt.match_detail("c")
    assert not rt._absent_matches


@pytest.mark.parametrize("change", ["rollback", "committed", "draft", "replay", "pointer", "revision"])
def test_position_and_transaction_invalidation(saved, change):
    rt, calls, _ = saved
    rt.match_detail("c")
    calls.clear()
    if change == "rollback":
        rt.store.db.execute("BEGIN")
        rt.store.db.execute("DELETE FROM l5_blobs")
        rt.store.db.rollback()
    elif change == "committed":
        with closing(L5Store(rt.store.path)) as other:
            other.put_blob("unrelated")
    elif change == "draft":
        rt.pending.append("draft")
    elif change == "replay":
        rt._replay = True
    elif change == "pointer":
        rt.pointer_id = "fork"
    else:
        rt.head_id = "another"
    rt.match_detail("c")
    assert calls == list("abc")


@pytest.mark.parametrize("attr", ("run_id", "branch_id"))
def test_owner_is_checked_again_after_switch(saved, attr):
    rt, calls, _ = saved
    rt.match_detail("c")
    setattr(rt, attr, "other")
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        rt.match_detail("c")
    assert calls[-1] == "a" and not rt._absent_matches


@pytest.mark.parametrize("dirty", (False, True))
def test_change_during_warm_read_drops_proof(saved, monkeypatch, dirty):
    rt, _, _ = saved
    if dirty:
        rt.pending.append("draft")
    rt.match_detail("c")
    original = history_lookup.decode_event
    with closing(L5Store(rt.store.path)) as other:
        def update(text, select):
            other.put_blob("concurrent")
            return original(text, select)

        monkeypatch.setattr(history_lookup, "decode_event", update)
        with pytest.raises(G2ConflictError):
            rt.match_detail("c")
        assert not rt._absent_matches


def test_prior_good_read_cannot_authorize_foreign_locator(saved):
    rt, _, keys = saved
    rt.match_detail("c")
    rt.store.index_put([("match", "c", keys[0], 0)])
    assert rt.match_detail("c").match_id == "c"
    rt.closed["cp.events"].tail[0] = rt.store.put_blob('{"kind":"foreign"}')
    with pytest.raises(G2IntegrityError):
        rt.match_detail("c")


def test_long_segment_checks_rows_beyond_the_bounded_proof(saved):
    rt, calls, _ = saved
    seq = rt.closed["cp.events"]
    keys = [rt.store.put_blob(f"earlier-{i}") for i in range(65)]
    seq.append(rt.store, [*keys, rt.store.put_blob("last")], ["match:last"], start=seq.base)
    for _ in range(3):
        assert rt.match_detail("last").match_id == "last"
        assert len(rt._absent_matches[1][0][1]) == 64
    assert calls.count("earlier-0") == 1
    assert calls.count("earlier-64") == calls.count("last") == 3
    rt.store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (keys[-1],))
    with pytest.raises(G2IntegrityError):
        rt.match_detail("last")


def test_transaction_does_not_consume_or_publish_membership(saved):
    rt, calls, _ = saved
    rt.match_detail("c")
    rt.store.db.execute("BEGIN")
    try:
        assert rt.match_detail("c").match_id == "c"
        assert not rt._absent_matches
    finally:
        rt.store.db.rollback()
    rt.match_detail("c")
    assert calls == list("abc" * 3)


def test_exact_batch_keeps_order_authenticates_again_and_does_not_retain_mutable_models(saved):
    rt, calls, _ = saved
    before = rt.counters.blobs_read
    normal = [rt.match_detail(mid).result for mid in ("c", "b", "a")]
    normal_reads = rt.counters.blobs_read - before
    calls.clear()
    before = rt.counters.blobs_read
    actual = rt.match_details(("c", "b", "a"))
    assert [row.result for row in actual] == normal
    assert calls == list("abc")
    assert rt.counters.blobs_read - before + rt.counters.blob_exact_reuses == normal_reads
    assert rt.counters.blob_exact_reuses == 3
    actual[0].result["winner"] = "external"
    assert rt.match_details(("c", "b", "a"))[0].result["winner"] == "c"
    assert calls == list("abcabc")


@pytest.mark.parametrize("ids", [[], ["a", "a"], [""], [False], "abc", None, [str(n) for n in range(65)]])
def test_batch_request_rejects_bad_cardinality_and_identifiers(saved, ids):
    rt, calls, _ = saved
    with pytest.raises(ValueError, match="1–64 distinct"):
        rt.match_details(ids)
    assert not calls


def test_batch_missing_match_and_foreign_event_are_not_ignored(saved):
    rt, _, _ = saved
    with pytest.raises(KeyError, match="missing"):
        rt.match_details(("a", "missing"))
    rt.branch_id = "other"
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        rt.match_details(("a", "b"))


def test_named_only_batch_decodes_the_named_event_and_authenticates_the_others(saved, monkeypatch):
    rt, _, _ = saved
    decoded = []

    def decode(text, select):
        decoded.append(text)
        owner = {"run_id": "run", "branch_id": "branch"}
        match = Record(**owner, match_id=json.loads(text)["match_id"], result={})
        return Record(**owner, accepted=(match,))

    monkeypatch.setattr(history_lookup, "decode_event", decode)
    # The first event only mentions the other match: a bare ID is not a named match.
    texts = ['{"match_id":"x","draw":["y"]}', '{"match_id":"y"}']
    seq = rt.closed["cp.events"]
    keys = [rt.store.put_blob(text) for text in texts]
    seq.append(rt.store, keys, ["match:x", "match:y"], start=seq.base)
    assert [row.match_id for row in rt.match_details(("y",), named_only=True)] == ["y"]
    assert decoded == texts[1:]
    rt.store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (keys[0],))
    with pytest.raises(G2IntegrityError):
        rt.match_details(("y",), named_only=True)


def test_named_only_batch_falls_back_to_the_complete_decoding(saved):
    rt, calls, _ = saved
    # No event text of this fixture has the canonical "match_id" field, the directory does list the matches.
    assert [row.match_id for row in rt.match_details(("c", "a"), named_only=True)] == ["c", "a"]
    assert sorted(set(calls)) == list("abc")
    with pytest.raises(KeyError, match="missing"):
        rt.match_details(("a", "missing"), named_only=True)


def test_batch_proof_cannot_authorize_cached_event_after_external_change(saved, monkeypatch):
    rt, calls, keys = saved
    original = history_lookup.decode_event
    with closing(L5Store(rt.store.path)) as writer:
        def delete_earlier_event(text, select):
            if text == "c":
                assert writer.db.execute("DELETE FROM l5_blobs WHERE digest=?", (keys[0],)).rowcount == 1
            return original(text, select)

        monkeypatch.setattr(history_lookup, "decode_event", delete_earlier_event)
        with pytest.raises(G2IntegrityError, match="missing"):
            rt.match_details(("c", "b"))
        assert calls == list("abc")


def test_batch_rejects_snapshot_switch_after_last_authenticated_blob(saved, monkeypatch):
    rt, _, _ = saved
    original = history_lookup.decode_event
    with closing(L5Store(rt.store.path)) as writer:
        def commit_unrelated_blob(text, select):
            if text == "c":
                writer.put_blob("concurrent-append")
            return original(text, select)

        monkeypatch.setattr(history_lookup, "decode_event", commit_unrelated_blob)
        with pytest.raises(G2ConflictError, match="Saved history changed"):
            rt.match_details(("b", "c"))


def test_draft_batch_uses_existing_uncached_lookup(saved):
    rt, calls, _ = saved
    rt.pending.append("draft")
    assert [row.match_id for row in rt.match_details(("c", "b"))] == ["c", "b"]
    assert calls == list("abcab")


def test_match_batch_reads_at_most_the_first_overflow_id(saved):
    rt, calls, _ = saved
    consumed = []

    def ids():
        for n in range(1000):
            consumed.append(n)
            yield str(n)

    with pytest.raises(ValueError, match="1–64 distinct"):
        rt.match_details(ids())
    assert consumed == list(range(65)) and not calls


def test_historical_batch_detects_other_connection_write_after_decode(saved, monkeypatch):
    rt, _, _ = saved
    monkeypatch.setattr(rt.store, "read_header", lambda *_: {"branch_id": "ptr", "sporting_branch_id": "branch"})
    original = history_lookup.decode_event
    with closing(L5Store(rt.store.path)) as writer:
        def update(text, select):
            if text == "c":
                writer.put_blob("other-reader-generation")
            return original(text, select)

        monkeypatch.setattr(history_lookup, "decode_event", update)
        with pytest.raises(G2ConflictError, match="Saved history changed"):
            rt.match_details(("b", "c"), saved_revision=("s", "root"))


def test_historical_batch_refuses_dirty_and_foreign_ownership(saved, monkeypatch):
    rt, calls, _ = saved
    monkeypatch.setattr(rt.store, "read_header", lambda *_: {"branch_id": "ptr", "sporting_branch_id": "other"})
    with pytest.raises(G2IntegrityError, match="outside its stored owner"):
        rt.match_details(("a",), saved_revision=("s", "root"))
    rt.pending.append("dirty")
    with pytest.raises(ValueError, match="clean Saved probe"):
        rt.match_details(("a",), saved_revision=("s", "root"))
    assert not calls


def test_batch_requires_new_validation_after_byte_distinct_encoding(saved, monkeypatch):
    import lzma

    rt, calls, keys = saved
    read_blob = rt.store._read_blob_body
    inflate = rt.store._inflate
    requests = []
    inflations = []

    def representation(digest):
        body = read_blob(digest)
        if digest == keys[0]:
            requests.append(digest)
            if len(requests) == 2:
                return lzma.compress(b"a")
        return body

    def counted(digest, body):
        if digest == keys[0]:
            inflations.append(digest)
        return inflate(digest, body)

    monkeypatch.setattr(rt.store, "_read_blob_body", representation)
    monkeypatch.setattr(rt.store, "_inflate", counted)
    records = rt.match_details(("c", "b", "a"))
    assert [row.match_id for row in records] == list("cba")
    assert len(requests) == 3
    assert len(inflations) == 2
    assert calls == list("abc")
    assert rt.counters.blob_exact_reuses == 2
