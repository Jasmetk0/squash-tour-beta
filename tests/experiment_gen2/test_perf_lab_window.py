"""Observer controls on tiny graphs. No career simulation."""

import gc
import sqlite3

import pytest

from tools.gen2_perf_lab import window


class Node:
    def __init__(self, **values):
        self.__dict__.update(values)


def test_tuple_storage_count_and_return_identity():
    class Closed(tuple):
        def __len__(self):
            return 5000

    totals = {}
    value = Closed((1, 2))
    wrapped = window._meter(lambda: value, "played", totals)
    assert wrapped() is value
    assert wrapped() is value
    assert totals["played"]["items"] == 4
    assert totals["played"]["max_items"] == 2
    assert totals["played"]["calls"] == 2


def test_observer_restores_getters_and_group_validation():
    from beta_engine.domain.tournaments import calendar_global_slots as slots

    previous = slots.GlobalCompetitionCheckpoint.played_continuations
    original = slots.group_resolved_matches
    item = Node(match_id="repeat")
    conflict = Node(match_id="repeat")
    totals = {}
    with pytest.raises(ValueError, match="Conflicting"):
        with window._observe(totals):
            assert slots.group_resolved_matches([Node(accepted=[item])]) == {"repeat": item}
            slots.group_resolved_matches([Node(accepted=[item, conflict])])
    assert slots.group_resolved_matches is original
    assert slots.GlobalCompetitionCheckpoint.played_continuations is previous
    assert totals["calendar_global_slots.group_resolved_matches"]["calls"] == 1


def test_checkpoint_held_by_saved_then_dropped():
    def owner():
        result = Node(rally_log=Node(), timeline_log=Node(), stamina_log=Node())
        cp = Node(events=(Node(), Node(accepted=(Node(result=result),))))
        return Node(cp=cp, saved=cp, closed={"cp.events": Node(base=6)}, _persist=None, _digests={})

    rt = owner()
    watch = window._watch_first(rt)
    assert watch[0] == 7
    rt.cp = Node(events=())
    rt.closed["cp.events"].base = 7
    assert not window._sample(rt, watch)["retired"]
    rt.closed["cp.events"].base = 8
    before = window._sample(rt, watch)
    assert before["retired"] and not before["saved_is_working"] and len(before["live"]) == 6
    rt.saved = rt.cp
    gc.collect()
    assert window._sample(rt, watch)["live"] == []


@pytest.mark.parametrize("first_slot", [False, True])
def test_fixture_uses_runtime_connection(tmp_path, monkeypatch, first_slot):
    from beta_engine.application import calendar_global_slot_service as service
    from tools import make_gen2_recovery_depth as fixture

    monkeypatch.setattr(fixture.bench.native_entry_portfolio, "pending", lambda rt: None)
    monkeypatch.setattr(service, "slot_inspection", lambda *_: {"number": 2, "remaining": 1})
    monkeypatch.setattr(fixture, "_played_slot", lambda *_: True)
    ordinal = 8 if first_slot else 10
    calls = []

    def step(rt, action, command, **kwargs):
        calls.append((action, command, kwargs["save_id"]))
        return {}

    db = sqlite3.connect(":memory:")
    try:
        db.execute("CREATE TABLE witness(id INTEGER)")
        rt = Node(store=Node(db=db), state=Node(week=Node(week=ordinal + 1, ordinal=ordinal)),
                  clock=None, cp=None, head_id="head", head_root="root")
        fixture._advance(rt, tmp_path, first_slot, 10, step, start=ordinal, seq=7)
    finally:
        db.close()
    assert calls == ([("next-slot", "slot-o8-s2-8", "rev-000008")] if first_slot else [])
    path = tmp_path / ("first-slot.sqlite" if first_slot else "10.sqlite")
    assert path.is_file()
    copy = sqlite3.connect(path)
    try:
        assert copy.execute("SELECT COUNT(*) FROM witness").fetchone() == (0,)
    finally:
        copy.close()


def test_admin_handoff_never_keeps_its_target_alive():
    import weakref

    from tools.bench_gen2_recovery import _handoff_point

    owner = Node()
    refs = (weakref.ref(owner),) * 4 + (None, False, None, False, None)
    first = _handoff_point(refs)
    assert first["alive"]["runtime"] is True
    assert first["alive"]["last_event"] == "absent"
    assert first["alive"]["match_result"] == "unsupported"
    del owner
    assert _handoff_point(refs)["alive"]["runtime"] is False
