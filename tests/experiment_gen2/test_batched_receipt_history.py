"""Cold-open receipt batching: physical SQLite and fail-closed directory contracts."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
from beta_engine.experiment_gen2 import history_lookup, native_qmain
from beta_engine.experiment_gen2.archive_facts import FLAG
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _Sink


@pytest.fixture(autouse=True)
def complete_reads(monkeypatch):
    """The runtime doubles here model the complete pass; test_archive_facts.py covers the memo."""
    monkeypatch.delenv(FLAG, raising=False)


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


def test_loaded_ancestor_compares_the_position_it_was_loaded_at(archive):
    """An older Saved revision is not the Branch HEAD, but any later change still stops its reads."""
    rt, append = archive
    append([row("draw")])
    rt._check_head = Mock(side_effect=G2ConflictError("not the HEAD"))
    with pytest.raises(G2ConflictError, match="not the HEAD"):
        lookup(rt, ["draw"])
    head = ["newer", "root"]
    rt.run_id, rt.pointer_id = "run", "branch"
    rt.store.branch_head = lambda run, branch: tuple(head)
    version = rt.store.db.execute("PRAGMA data_version").fetchone()
    rt._historical_decode_anchor, rt._ancestor_anchor = None, (("newer", "root"), version)
    with pytest.raises(G2ConflictError, match="not the HEAD"):
        lookup(rt, ["draw"])  # Only the explicit scope may read it.
    with history_lookup.ancestor_receipts(rt):
        assert set(lookup(rt, ["draw"])) == {"draw"}
    assert rt._historical_decode_anchor is None
    head[0] = "newest"
    with pytest.raises(G2ConflictError, match="changed during ancestor"), history_lookup.ancestor_receipts(rt):
        lookup(rt, ["draw"])
    assert rt._historical_decode_anchor is None
    head[0] = "newer"
    rt._ancestor_anchor = (("newer", "root"), (version[0] + 1,))
    with pytest.raises(G2ConflictError, match="changed during ancestor"), history_lookup.ancestor_receipts(rt):
        lookup(rt, ["draw"])


def planned_batch(rt, n=35):
    pilot = SimpleNamespace(schedule_week=1, finals_for=lambda _: None)
    authorities = tuple(SimpleNamespace(
        created_command_id="native-portfolio:schedule:1:1",
        edition=SimpleNamespace(edition_id=f"planned-{i}"), canonical_binding=None,
    ) for i in range(n))
    rt.iter_history_receipts = Mock(side_effect=lambda ids: history_lookup.iter_receipts(
        rt, ids, CalendarTourReceipt,
    ))
    return native_qmain._portfolio_receipt_batches(rt, authorities, pilot)


def test_one_complete_schedule_read_across_draw_batches_and_no_cross_call_reuse(archive):
    rt, append = archive
    schedule = row("native-portfolio:schedule:1:1")
    digest, = append([schedule])
    rows = list(planned_batch(rt))
    assert len(rows) == 35
    assert all(receipt == schedule and receipt is rows[0][1] for _, receipt in rows)
    rt.iter_history_receipts.assert_called_once_with((schedule.command_id,))
    rt.store.db.execute("UPDATE l5_blobs SET body=zeroblob(4) WHERE digest=?", (digest,))
    with pytest.raises(G2IntegrityError, match="inflate"):
        list(planned_batch(rt))


@pytest.mark.parametrize("foreign", [True, False])
def test_schedule_reuse_rejects_same_head_write_during_verification(archive, foreign):
    import sqlite3
    from contextlib import closing, nullcontext

    rt, append = archive
    append([row("native-portfolio:schedule:1:1")])
    stream = planned_batch(rt)
    next(stream)
    with closing(sqlite3.connect(rt.store.path, isolation_level=None)) if foreign else nullcontext(rt.store.db) as db:
        db.execute("UPDATE l5_blobs SET body=zeroblob(3)")
    with pytest.raises(G2ConflictError, match="during Schedule verification"):
        list(stream)


def test_schedule_rejects_missing_or_duplicate_active_archive_row(archive):
    rt, append = archive
    with pytest.raises(G2IntegrityError, match="unique signed Schedule"):
        list(planned_batch(rt))
    schedule = row("native-portfolio:schedule:1:1")
    rt.signed.receipts = (schedule,)
    assert next(planned_batch(rt, 1))[1] is schedule
    append([schedule])
    with pytest.raises(G2IntegrityError, match="Duplicate historical"):
        list(planned_batch(rt))
