"""Closed lookup guards on actual SQLite blobs with controlled receipts."""

import json
import zlib
from contextlib import closing
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

from beta_engine.experiment_gen2 import history_lookup, l5store
from beta_engine.experiment_gen2 import native_entry_portfolio as portfolio
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def saved(tmp_path):
    with closing(L5Store(tmp_path / "case.db", create=True)) as store:
        rt = object.__new__(L5Runtime)
        rt.store, rt.counters, rt.sink = store, store.counters, _Sink(store)
        rt.history_lru = {}
        seq = ClosedSeq("tour.receipts")
        rt.closed = {seq.name: seq}
        for i, key in enumerate(("before", "after")):
            raw = u_text({"command_id": key, "request": {}, "result": {"number": i}})
            digest = rt.sink.put_blob(raw)
            seq.append(rt.sink, [digest], ["cmd:" + key], start=i)
        rt.sink.flush()
        yield rt, seq, digest


def test_read_again_after_foreign_write_at_unchanged_head(saved):
    rt, seq, digest = saved
    assert rt.history_receipt("after").result["number"] == 1
    with closing(L5Store(rt.store.path)) as writer:
        writer.db.execute("DELETE FROM l5_blobs WHERE digest=?", (digest,))
    with pytest.raises(G2IntegrityError, match="missing"):
        rt.history_receipt("after")


def test_no_retained_mutable_response_or_foreign_segment(saved):
    rt, seq, _ = saved
    rt.history_receipt("after").result["number"] = 2
    assert rt.history_receipt("after").result["number"] == 1
    body = rt.sink.get_json(seq.tail[-1])
    seq.tail[-1] = rt.sink.put_blob(u_text(dict(body, seq="cp.events")))
    with pytest.raises(G2IntegrityError, match="foreign"):
        rt.history_receipt("after")


@pytest.mark.parametrize("damage", ["missing", "corrupt", "pending"])
def test_warm_lookup_authenticates_the_segment(saved, damage):
    rt, seq, _ = saved
    assert rt.history_receipt("after")
    digest = seq.tail[-1]
    if damage == "pending":
        rt.sink.pending[digest] = rt.sink.get_blob(seq.tail[0])
    elif damage == "missing":
        rt.store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (digest,))
    else:
        rt.store.db.execute("UPDATE l5_blobs SET body=zeroblob(1) WHERE digest=?", (digest,))
    with pytest.raises(G2IntegrityError):
        rt.history_receipt("after")


def _receipt_pair(rt, seq, first):
    commands = (first, "last")
    digests = [rt.sink.put_blob(u_text({"command_id": key, "request": {}, "result": {"number": i}}))
               for i, key in enumerate(commands)]
    seq.append(rt.sink, digests, sorted("cmd:" + key for key in commands), start=seq.base)
    rt.sink.flush()
    return digests


@pytest.mark.parametrize("first", ["first", 'a",b', "é", "x" * 300])
def test_warm_prefix_only_excludes_literal_misses(saved, monkeypatch, first):
    rt, seq, _ = saved
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_FACTS", "1")
    before, last = _receipt_pair(rt, seq, first)
    assert rt.history_receipt_row("last")[0] == last
    assert rt.history_receipt_row(first)[0] == before
    assert rt.history_receipt(first).result == {"number": 0}
    assert rt.history_receipt("last").result == {"number": 1}


@pytest.mark.parametrize("mode", ["1", "verify", "0", "replay", "pending"])
def test_warm_proof_always_rereads_prior_rows(saved, monkeypatch, mode):
    rt, seq, _ = saved
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_FACTS", "1")
    before, last = _receipt_pair(rt, seq, "first")
    assert rt.history_receipt_row("last")[0] == last
    if mode == "replay":
        rt._replay = True
    elif mode == "pending":
        rt.sink.put_blob("other")
    else:
        monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_FACTS", mode)
    count = rt.counters.blob_exact_reuses
    assert rt.history_receipt_row("last")[0] == last
    assert history_lookup.reread_receipt(rt, "last", last)
    assert rt.counters.blob_exact_reuses - count == (3 if mode == "1" else 0)
    rt.store.db.execute("UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (before,))
    with pytest.raises(G2IntegrityError):
        rt.history_receipt_row("last")
    with pytest.raises(G2IntegrityError):
        history_lookup.reread_receipt(rt, "last", last)


def test_changed_packed_receipt_is_inflated_and_authenticated(saved, monkeypatch):
    rt, seq, _ = saved
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_FACTS", "1")
    before, last = _receipt_pair(rt, seq, "first")
    assert rt.history_receipt_row("last")[0] == last
    sql = "UPDATE l5_blobs SET body=? WHERE digest=?"
    db = rt.store.db
    original = db.execute("SELECT body FROM l5_blobs WHERE digest=?", (before,)).fetchone()[0]
    repacked = zlib.compress(zlib.decompress(original), level=0)
    assert repacked != original
    db.execute(sql, (repacked, before))
    count = rt.counters.blob_exact_reuses
    assert rt.history_receipt_row("last")[0] == last
    assert rt.counters.blob_exact_reuses == count
    assert rt.history_receipt_row("last")[0] == last
    assert rt.counters.blob_exact_reuses == count + 1
    for damaged in (repacked + b"trailing", zlib.compress(b"{}")):
        db.execute(sql, (damaged, before))
        with pytest.raises(G2IntegrityError):
            rt.history_receipt_row("last")
        with pytest.raises(G2IntegrityError):
            history_lookup.reread_receipt(rt, "last", last)


def test_matching_prefix_never_substitutes_for_validation(saved, monkeypatch):
    rt, seq, _ = saved
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_FACTS", "1")
    bad = rt.sink.put_blob('{"command_id":"bad","request":{},"result":42}')
    good = rt.sink.put_blob(u_text({"command_id": "good", "request": {}, "result": {}}))
    seq.append(rt.sink, [bad, good], ["cmd:bad", "cmd:good"], start=seq.base)
    rt.sink.flush()
    for _ in range(2):
        assert rt.history_receipt_row("good")[0] == good
        with pytest.raises(ValidationError):
            rt.history_receipt_row("bad")


def test_a_receipt_of_another_command_is_authenticated_but_not_decoded(saved):
    rt, seq, _ = saved
    raw = [
        '{"command_id":"first","request":{},"result":"not a valid receipt"}',
        '{"request":{},"result":{"number":7},"command_id":"spaced"}',  # not canonical, so it is decoded
        u_text({"command_id": "last", "request": {}, "result": {"number": 8}}),
    ]
    digests = [rt.sink.put_blob(text) for text in raw]
    seq.append(rt.sink, digests, ["cmd:first", "cmd:last", "cmd:spaced"], start=seq.base)
    rt.sink.flush()
    assert rt.history_receipt_row("last")[0] == digests[2]
    assert rt.history_receipt("last").result["number"] == 8
    assert rt.history_receipt("spaced").result["number"] == 7
    with pytest.raises(ValidationError):
        rt.history_receipt("first")
    assert rt.has_history_receipt("last") and not rt.has_history_receipt("absent")
    rt.store.db.execute("UPDATE l5_blobs SET body=zeroblob(1) WHERE digest=?", (digests[0],))
    with pytest.raises(G2IntegrityError):
        rt.history_receipt("last")


@pytest.fixture
def admission(saved, monkeypatch):
    """One archived Finals admission behind the public view, with a count of decoded rows."""
    rt, seq, _ = saved
    week = SimpleNamespace(ordinal=5, model_dump=lambda mode: {"week": 6})
    spec = SimpleNamespace(edition_id="finals", cutoff_week=week)
    rt.signed, rt.public_admissions = SimpleNamespace(receipts=()), {}
    command = portfolio.key(5, "finals-admission")
    raw = u_text({"command_id": command, "request": {}, "result": {"entry": {"portfolio": "own", "admission": {
        "race": {"rows": [{"rank": 1, "player_id": "p1", "race_points": 10, "tie_token": "private"}]},
        "selection": {"participants": ["p1"]},
    }}}})
    digest = rt.sink.put_blob(raw)
    seq.append(rt.sink, [digest], ["cmd:" + command], start=seq.base)
    rt.sink.flush()
    decoded, original = [], portfolio._entry_from_receipt
    monkeypatch.setattr(portfolio, "_entry_from_receipt",
                        lambda *args, **kwargs: decoded.append(1) or original(*args, **kwargs))
    return rt, digest, decoded, lambda fingerprint="own": portfolio._public_admission(rt, None, spec, fingerprint)


def test_an_archived_admission_is_decoded_once_and_authenticated_for_each_view(admission):
    rt, digest, decoded, view = admission
    first = view()
    assert first["race"] == [{"rank": 1, "player_id": "p1", "race_points": 10}]
    assert view() == first and len(decoded) == 1
    rt.store.db.execute("UPDATE l5_blobs SET body=zeroblob(1) WHERE digest=?", (digest,))
    with pytest.raises(G2IntegrityError):
        view()


def test_a_known_admission_does_not_answer_for_another_portfolio(admission):
    _, _, decoded, view = admission
    view()
    with pytest.raises(G2IntegrityError, match="lacks exact Saved history"):
        view("other")
    assert len(decoded) == 2


def test_current_window_requires_owned_match(saved):
    rt, _, _ = saved
    rt.run_id, rt.branch_id = "run", "branch"
    match = SimpleNamespace(match_id="target", run_id="run", branch_id="other")
    rt.cp = SimpleNamespace(events=(SimpleNamespace(accepted=(match,)),))
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        rt.match_detail("target")


def _slot_text(*matches, **rest):
    return json.dumps({"accepted": list(matches), "authorities": [], **rest},
                      sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _match(mid, reason="played", **rest):
    return {"audit_reason": reason, "match_id": mid, "result": {"winner": "p"}, **rest}


def test_a_shown_slot_can_leave_out_the_matches_of_other_editions():
    leave_out, fields = history_lookup.without_other_matches, history_lookup.match_fields
    # A string cannot imitate a separator, its quotes are escaped.
    trick = '"},{"audit_reason":"x","match_id":"b:1"],"authorities":['
    rows = [_match("a:1", trick), _match("a:10"), _match('ž"b:1'), _match("c:1", mentions=["a:1"])]
    text = _slot_text(*rows, scheduled=["a:1", "c:1"], number=3)
    for wanted in (["a:1"], ["a:10", "c:1"], ['ž"b:1'], ["nobody"], ["a:1", "a:10", 'ž"b:1', "c:1"]):
        kept = [row for row in rows if row["match_id"] in wanted]
        assert leave_out(text, fields(wanted)) == _slot_text(*kept, scheduled=["a:1", "c:1"], number=3)
    assert leave_out(text, ('"match_id":"a:',)) == _slot_text(*rows[:2], scheduled=["a:1", "c:1"], number=3)
    # Every shape it does not know stays complete, for the strict reader to decide.
    for other in (_slot_text(), "{}", '{"accepted":[', text.replace("audit_reason", "zz"),
                  _slot_text(_match("a:1", nested={"a": [], "authorities": []})), " " + text):
        assert leave_out(other, fields(["nobody"])) == other


def test_the_separators_of_a_slot_text_follow_from_its_models():
    from beta_engine.domain.players.calendar_continuation_match import CalendarContinuationMatch
    from beta_engine.domain.tournaments.calendar_global_slots import GlobalSlot

    assert sorted(GlobalSlot.model_fields)[:2] == ["accepted", "authorities"]
    assert min(CalendarContinuationMatch.model_fields) == "audit_reason"
    assert history_lookup._MATCH_START == '{"audit_reason":'


@pytest.fixture
def page(saved, monkeypatch):
    """A frozen page of five receipts, indexed as Save does it."""
    rt, seq, _ = saved
    monkeypatch.setattr(l5store, "PAGE", len(seq.tail) + 5)
    segments = {}
    for name in ("one", "two", "three", "four", "five"):
        digest = rt.sink.put_blob(u_text({"command_id": name, "request": {}, "result": {}}))
        segments[name] = seq.append(rt.sink, [digest], ["cmd:" + name], start=seq.base)
        rt.sink.flush()
        rt.store.index_put([("cmd", name, segments[name], 0)])
    assert not seq.tail and seq.blooms
    return rt, seq, segments


def _reads(rt, command):
    before = rt.counters.segments_loaded
    return rt.has_history_receipt(command), rt.counters.segments_loaded - before


def test_an_indexed_command_needs_one_segment_of_its_page(page):
    rt, _, segments = page
    for name in segments:
        assert _reads(rt, name) == (True, 1)
    rt.store.db.execute("DELETE FROM l5_index")
    found, reads = _reads(rt, "five")
    assert found and reads > 1


def test_the_index_only_orders_the_reads(page):
    rt, seq, segments = page
    foreign = rt.sink.put_blob(u_text({"kind": "g2.l5.segment.v1", "seq": seq.name, "start": 0,
                                       "elements": ["0" * 64], "keys": ["cmd:absent"]}))
    rt.sink.flush()
    rt.store.db.execute("UPDATE l5_index SET segment=? WHERE key='five'", (segments["two"],))
    rt.store.index_put([("cmd", "absent", foreign, 0)])
    assert rt.has_history_receipt("five")
    assert not rt.has_history_receipt("absent")
    for _, bloom in seq.blooms:
        bloom.bits[:] = b"\xff" * len(bloom.bits)  # every key looks present
    assert not rt.has_history_receipt("absent")


def test_a_damaged_segment_of_the_command_is_refused(page):
    rt, _, segments = page
    rt.store.db.execute("UPDATE l5_blobs SET body=zeroblob(1) WHERE digest=?", (segments["four"],))
    with pytest.raises(G2IntegrityError):
        rt.has_history_receipt("four")
