"""Private grouped match lookup authenticates real SQLite rows, with model stand-ins."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.l5store import ClosedSeq, L5Store
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import _Sink


def record(mid, branch="branch"):
    return SimpleNamespace(match_id=mid, run_id="run", branch_id=branch)


def select_model(_):
    def decode(text):
        doc = json.loads(text)
        return SimpleNamespace(model_fields_set={"schema_version"}, run_id="run", branch_id="branch",
                               accepted=tuple(record(mid, branch) for mid, branch in doc["records"]))
    return SimpleNamespace(model_validate_json=decode)


@pytest.fixture
def archive(tmp_path):
    store = L5Store(tmp_path / "matches.sqlite", create=True)
    sink = _Sink(store)
    seq = ClosedSeq("cp.events")
    rt = SimpleNamespace(
        store=store, sink=sink, cp=SimpleNamespace(events=()),
        closed={"cp.events": seq}, counters=store.counters, _check_head=Mock(),
        run_id="run", branch_id="branch", pointer_id="branch", head_id="revision", head_root="root",
        draft_version=0, pending=[], _replay=False, _absent_matches=(),
    )
    rt._segment_element = lambda name, key: history_lookup.locate(rt, name, key)
    rt.match_detail = lambda mid: (
        history_lookup.window_match(rt, mid) or history_lookup.closed_match(rt, mid, select_model)
    )
    def append(records, keys=None):
        digests = [store.put_blob(json.dumps({"schema_version": "fixture", "records": [pair]}))
                   for pair in records]
        seq.append(store, digests, keys or ["match:" + mid for mid, _ in records], start=seq.base)
        return digests
    try:
        yield rt, append
    finally:
        store.close()


def test_shared_segment_reads_once_matches_legacy_and_preserves_input_order(archive):
    rt, append = archive
    append([(f"m{n:02}", "branch") for n in range(20)])
    append([("elsewhere", "branch")])
    ids = ("m19", "m16", "m18", "m17", "elsewhere")
    before = rt.counters.blobs_read
    former = tuple(rt.match_detail(mid) for mid in ids)
    old_reads = rt.counters.blobs_read - before
    before = rt.counters.blobs_read
    result = history_lookup.grouped_matches(rt, ids, select_model)
    new_reads = rt.counters.blobs_read - before
    assert result == former
    print(f"Authenticated SQLite blob reads: {old_reads} -> {new_reads}")
    assert new_reads < old_reads / 2


def test_window_archive_and_dirty_draft(archive):
    rt, append = archive
    append([("closed", "branch")])
    rt.cp.events = (SimpleNamespace(accepted=(record("live"),)),)
    ids = ("closed", "live")
    assert [r.match_id for r in history_lookup.grouped_matches(rt, ids, select_model)] == list(ids)
    rt.pending.append({"unsaved": True})
    rt.match_detail = Mock(side_effect=rt.match_detail)
    assert [r.match_id for r in history_lookup.grouped_matches(rt, ids, select_model)] == list(ids)
    assert rt.match_detail.call_count == 2


def test_corrupt_requested_body_and_missing_or_foreign_match(archive):
    rt, append = archive
    digest, = append([("good", "branch")])
    append([("foreign", "other")])
    append([("wrong", "branch")], ["match:advertised"])
    with pytest.raises(G2IntegrityError, match="another Run or Branch"):
        history_lookup.grouped_matches(rt, ("foreign",), select_model)
    with pytest.raises(KeyError):
        history_lookup.grouped_matches(rt, ("advertised",), select_model)
    rt.store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (b"bad", digest))
    with pytest.raises(G2IntegrityError, match="inflate"):
        history_lookup.grouped_matches(rt, ("good",), select_model)


def test_same_head_change_is_not_accepted(archive):
    rt, append = archive
    append([("closed", "branch")])
    former = rt._segment_element
    def changed(name, key):
        segment = former(name, key)
        rt.store.db.execute("UPDATE l5_blobs SET body=body")
        return segment
    rt._segment_element = changed
    with pytest.raises(G2ConflictError, match="changed during grouped match lookup"):
        history_lookup.grouped_matches(rt, ("closed",), select_model)


def test_duplicate_ids_rejected_and_anchor_guard(archive):
    rt, append = archive
    append([("closed", "branch")])
    with pytest.raises(ValueError, match="distinct"):
        history_lookup.grouped_matches(rt, ("closed", "closed"), select_model)
    # Actual ancestor probes use the pointer head and data_version as a second
    # guard. Simulate a changed anchored pointer without trusting returned data.
    rt._historical_decode_anchor = (("wrong", "root"), rt.store.db.execute("PRAGMA data_version").fetchone())
    rt.store.branch_head = Mock(return_value=("changed", "root"))
    with pytest.raises(G2ConflictError, match="ancestor verification"):
        history_lookup.grouped_matches(rt, ("closed",), select_model)


def test_command_memo_does_not_keep_the_decoded_archive(archive):
    """Every value validated for one archived event dies with that event."""
    import weakref

    from beta_engine.domain.replay_scope import active_memo, identity_value
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    class Decoded(SimpleNamespace):
        __hash__ = object.__hash__

    rt, append = archive
    append([(f"m{n}", "branch") for n in range(4)])
    alive, most = weakref.WeakSet(), []

    def select(_):
        def decode(text):
            most.append(len(alive))
            event = Decoded(**vars(select_model(None).model_validate_json(text)))
            alive.add(event)
            assert identity_value(event, "fingerprint", lambda: "value") == "value"
            assert identity_value(event, "fingerprint", lambda: "again") == "value"
            slots._replay_projections.get()["fingerprints"][id(event)] = event
            return event
        return SimpleNamespace(model_validate_json=decode)

    with slots.global_replay_projection_scope():
        outer, projections = active_memo(), slots._replay_projections.get()
        assert identity_value(rt, "outer", lambda: 1) == 1
        assert history_lookup.grouped_matches(rt, ("m3",), select) == (record("m3"),)
        assert active_memo() is outer and len(outer["identity"]) == 1
        assert slots._replay_projections.get() is projections and not projections["fingerprints"]
    assert len(most) == 4 and max(most) <= 1 and not alive
