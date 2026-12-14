"""Closed lookup guards on actual SQLite blobs with controlled receipts."""

from contextlib import closing
from types import SimpleNamespace

import pytest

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


def test_current_window_requires_owned_match(saved):
    rt, _, _ = saved
    rt.run_id, rt.branch_id = "run", "branch"
    match = SimpleNamespace(match_id="target", run_id="run", branch_id="other")
    rt.cp = SimpleNamespace(events=(SimpleNamespace(accepted=(match,)),))
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        rt.match_detail("target")
