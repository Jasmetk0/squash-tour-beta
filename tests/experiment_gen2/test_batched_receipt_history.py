"""Cold-open receipt batching: physical SQLite and fail-closed directory contracts."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
from beta_engine.experiment_gen2 import history_lookup, native_qmain
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink


def row(command_id):
    return CalendarTourReceipt(command_id=command_id, request={"command": {"command_id": command_id}},
                               result={"entry": {"outcome": "drawn"}})


@pytest.fixture
def archive(tmp_path):
    store = L5Store(tmp_path / "receipt.sqlite", create=True)
    sink = _Sink(store)
    seq = ClosedSeq("tour.receipts")
    rt = SimpleNamespace(
        signed=SimpleNamespace(receipts=(row("active"),)), store=store, sink=sink,
        closed={"tour.receipts": seq}, counters=store.counters, _check_head=Mock(),
    )
    rt._segment_element = lambda name, key: history_lookup.locate(rt, name, key)

    def append(records, keys=None):
        digests = [store.put_blob(u_text(r.model_dump(mode="json"))) for r in records]
        seq.append(store, digests, keys or ["cmd:" + r.command_id for r in records], start=seq.base)
        return digests
    try:
        yield rt, append
    finally:
        store.close()


def lookup(rt, ids):
    return {r.command_id: r for r in history_lookup.iter_receipts(rt, ids, CalendarTourReceipt)}


def test_real_sqlite_batch_matches_legacy_and_reduces_authenticated_reads(archive):
    rt, append = archive
    records = [row(f"draw-{n:03}") for n in range(24)]
    append(records)
    untouched, = append([row("unrelated")])
    ids = [r.command_id for r in records[12:]]
    before = rt.counters.blobs_read
    former = {i: L5Runtime.history_receipt(rt, i) for i in ids}
    old_reads = rt.counters.blobs_read - before
    reads = Mock(wraps=rt.store.get_blob)
    rt.store.get_blob = reads
    before = rt.counters.blobs_read
    current = lookup(rt, [*ids, "active"])
    new_reads = rt.counters.blobs_read - before
    assert {i: current[i] for i in ids} == former
    assert current["active"] == rt.signed.receipts[0]
    assert all(call.args != (untouched,) for call in reads.call_args_list)
    print(f"Authenticated SQLite blob reads: {old_reads} -> {new_reads}")
    assert new_reads < old_reads / 2


def test_missing_duplicate_and_forged_receipt_keys(archive):
    rt, append = archive
    append([row("expected")], ["cmd:forged"])
    assert lookup(rt, ["absent"]) == {}
    with pytest.raises(G2IntegrityError, match="key differs"):
        lookup(rt, ["forged"])
    with pytest.raises(ValueError, match="distinct"):
        lookup(rt, ["active", "active"])


def test_duplicate_active_closed_identity_rejected(archive):
    rt, append = archive
    append([row("active")])
    with pytest.raises(G2IntegrityError, match="Duplicate historical"):
        lookup(rt, ["active", "absent"])


def test_corrupt_requested_sqlite_body_and_moved_head_rejected(archive):
    rt, append = archive
    digest, = append([row("draw")])
    rt._check_head.side_effect = [None, G2ConflictError("changed")]
    with pytest.raises(G2ConflictError, match="changed"):
        lookup(rt, ["draw"])
    rt._check_head.side_effect = None
    rt.store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"corrupt", digest))
    with pytest.raises(G2IntegrityError, match="inflate"):
        lookup(rt, ["draw"])


def test_portfolio_batches_keep_order_and_limit_retained_requested_receipts():
    ids = [f"draw-{n:03}" for n in range(35)]
    authorities = tuple(SimpleNamespace(
        created_command_id=i, canonical_binding=SimpleNamespace(schema_version=native_qmain.BINDING),
    ) for i in ids)
    calls = []
    def fetch(requested):
        calls.append(tuple(requested))
        return (row(i) for i in reversed(requested))
    rt = SimpleNamespace(iter_history_receipts=fetch)
    observed = list(native_qmain._portfolio_receipt_batches(rt, authorities))
    assert [a for a, _ in observed] == list(authorities)
    assert [r.command_id for _, r in observed] == ids
    assert [len(c) for c in calls] == [16, 16, 3]


def test_same_head_sqlite_write_during_batch_rejected(archive):
    rt, append = archive
    append([row("draw")])
    stream = history_lookup.iter_receipts(rt, ["draw"], CalendarTourReceipt)
    assert next(stream).command_id == "draw"
    rt.store.db.execute("UPDATE l5_blobs SET body=body")
    with pytest.raises(G2ConflictError, match="changed during receipt batch"):
        next(stream)
