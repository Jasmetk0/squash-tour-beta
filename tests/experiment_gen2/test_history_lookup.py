"""Closed lookup guards on actual SQLite blobs with controlled receipts."""

from contextlib import closing
from types import SimpleNamespace

import pytest
from pydantic import ValidationError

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
