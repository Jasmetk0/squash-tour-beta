"""Local scheduling reuse must preserve exact native inspection evidence."""

from types import SimpleNamespace as NS

import pytest

from beta_engine.application import calendar_global_slot_service as service
from beta_engine.domain.tournaments import calendar_global_slots as slots
from beta_engine.domain.tournaments import native_canonical_knockout, native_cross_week as cross


class Binding:
    def __init__(self, names):
        self.names = names
        self.calls = 0
        self.main_repair = None
        self.post_draw_revision_fingerprints = ()

    def plan(self, draw):
        self.calls += 1
        return NS(topology=NS(plans=tuple(NS(match_id=name) for name in self.names)))


def canonical(names, edition_id="event"):
    return NS(edition=NS(edition_id=edition_id, schema_version="calendar_tournament_edition.v4"),
              canonical_binding=Binding(names), draw=object())


def test_due_ids_keep_order_and_exact_authority_even_if_edition_ids_match():
    a = canonical(["a0", "a1", "a2"])
    b = canonical(["b0", "b1"])
    ordinary = NS(edition=NS(edition_id="legacy", schema_version="calendar_tournament_edition.v2",
                             main_entrant_count=8))
    group = NS(edition=NS(edition_id="group", schema_version="calendar_tournament_edition.v3"),
               draw=None)
    due = ((a, 2, ()), (b, 1, ()), (a, 0, ()), (ordinary, 0, ()),
           (group, 0, ()), (a, 2, ()))
    expected = tuple(slots.slot_match_id(authority, index) for authority, index, _ in due)
    assert a.canonical_binding.calls == 3
    a.canonical_binding.calls = b.canonical_binding.calls = 0
    assert slots.due_slot_match_ids(due) == expected
    assert a.canonical_binding.calls == b.canonical_binding.calls == 1
    # A new inspection cannot reuse an old plan, even when the object identity
    # is the same. A changed nested value must be read freshly.
    a.canonical_binding.names[2] = "changed"
    assert slots.due_slot_match_ids(due)[0] == "changed"
    assert a.canonical_binding.calls == b.canonical_binding.calls == 2


def test_bad_plan_or_invalid_index_is_not_masked():
    a = canonical(["a0"])
    with pytest.raises(IndexError):
        slots.due_slot_match_ids(((a, 0, ()), (a, 10, ())))
    assert slots.due_slot_match_ids(()) == ()
    assert a.canonical_binding.calls == 1


def test_slot_inspection_retains_sorted_rows_and_conflicts(monkeypatch):
    a = canonical(["a0", "a1", "a2"])
    due = ((a, 2, ("p1", "p2")), (a, 0, ("p1", "p3")))
    monkeypatch.setattr(service, "next_schedule", lambda *_: (3, due, None))
    result = service.slot_inspection(object(), NS(events=()))
    assert result == {
        "blockers": [],
        "conflicts": [{"player_id": "p1", "match_ids": ["a0", "a2"]}],
        "schema_version": "calendar_global_slot_inspection.v1",
        "number": 3, "snapshot_fingerprint": None,
        "completed": 0, "remaining": 2,
        "matches": [
            {"edition_id": "event", "match_id": "a0", "player_a_id": "p1",
             "player_b_id": "p3", "completed": False},
            {"edition_id": "event", "match_id": "a2", "player_a_id": "p1",
             "player_b_id": "p2", "completed": False},
        ],
    }
    assert a.canonical_binding.calls == 1


def test_cross_week_reuses_exact_positions_without_reducing_validation(monkeypatch):
    week = NS(ordinal=4)
    previous = NS(ordinal=3)
    future = NS(ordinal=5)
    authority = canonical(["a0", "a1"])
    authority.execution_fingerprint = "owned"
    expected = {"a0": NS(week=week, slot=2), "a1": NS(week=future, slot=2)}
    calls = []

    def positions(binding, draw):
        assert binding is authority.canonical_binding and draw is authority.draw
        calls.append(None)
        return expected

    def progress(plan, records):
        assert not records
        return NS(ready_matches=(NS(match_id="a0", player_ids=("p1", "p2")),))

    monkeypatch.setattr(cross, "expected_positions", positions)
    monkeypatch.setattr(native_canonical_knockout, "native_progress", progress)
    assert cross.due_rounds_cross_week(authority, (), current=week) == ((0, 2, ("p1", "p2")),)
    assert len(calls) == 1
    assert not cross.due_qualification_complete(authority, (), current=week)
    assert len(calls) == 2
    assert cross.accepted_positions(authority, (), current=week) == ({}, ())
    assert len(calls) == 3
    expected["a0"] = NS(week=previous, slot=2)
    with pytest.raises(ValueError, match="completed earlier Qualification"):
        cross.due_rounds_cross_week(authority, (), current=week)
    assert len(calls) == 4


def test_cross_week_still_rejects_foreign_frozen_authority(monkeypatch):
    week = NS(ordinal=4)
    authority = canonical(["a0"])
    authority.execution_fingerprint = "owned"
    foreign = canonical(["a0"])
    foreign.execution_fingerprint = "foreign"
    monkeypatch.setattr(cross, "expected_positions",
                        lambda *_: {"a0": NS(week=week, slot=2)})
    slot = slots.GlobalSlot.model_construct(
        week=week, number=2, scheduled=(NS(match_id="a0", edition_id="event"),),
        authorities=(foreign,), accepted=(), walkovers=(), inherited_match_ids=(),
    )
    with pytest.raises(ValueError, match="foreign frozen Edition authority"):
        cross.due_rounds_cross_week(authority, (slot,), current=week)
    with pytest.raises(ValueError, match="foreign frozen Edition authority"):
        cross.due_qualification_complete(authority, (slot,), current=week)
