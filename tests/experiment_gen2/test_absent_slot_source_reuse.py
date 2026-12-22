"""The absent prospect source must not cause duplicate private slot preparation."""
from types import SimpleNamespace as NS

import pytest

from beta_engine.application import calendar_global_slot_service as service
from beta_engine.domain.tournaments import calendar_global_slots as slots

pytestmark = pytest.mark.pr_critical


def fixture(monkeypatch):
    authority = NS(edition=NS(edition_id="edition", group_configuration=None))
    match = NS(edition_id="edition", match_id="match",
               health=NS(player_profiles=()),
               projections=(NS(player_id="p1"), NS(player_id="p2")))
    cp = NS(schema_version="native_fork_competition.v1", week=NS(ordinal=64), events=())
    state = NS(run_id="run", branch_id="branch")
    world, life, health = object(), object(), object()
    command = NS(action="next-slot", edition_id=None, data={}, expected_saved_head="head")
    calls = []

    def build(state, checkpoint, *, world, lifecycle, health, source, head):
        calls.append((state, checkpoint, world, lifecycle, health, source, head))
        return NS(number=1, authorities=(authority,), remaining=(match,),
                  scheduled=(match,), accepted=(), walkovers=(), inherited_match_ids=(),
                  snapshot_fingerprint="a" * 64)

    monkeypatch.setattr(slots, "_freeze_slot", build)

    def prepare(*, source=None, changed_state=state, changed_cp=cp,
                changed_world=world, changed_health=health, changed_life=life,
                changed_command=command, signed=None):
        return service.prepare_global_slot(
            None, (None, None, changed_world, changed_health, changed_cp, None, None),
            changed_state, changed_command, signed=signed, native_inputs=(changed_life, source))

    return prepare, calls, state, cp


def test_absent_source_reuses_only_in_private_scope_with_same_inputs(monkeypatch):
    prepare, calls, _, cp = fixture(monkeypatch)
    first, first_review = prepare()
    second, second_review = prepare()
    assert first is not second and first_review == second_review
    assert len(calls) == 2

    with slots.global_replay_projection_scope():
        third, third_review = prepare()
        fourth, fourth_review = prepare()
        assert third is fourth and third_review == fourth_review == first_review
        assert len(calls) == 3
        absent = calls[-1][-2]
        assert absent.records == ()
        with pytest.raises(AttributeError):
            absent.records = ("mutated",)
        # Reusing a frozen slot never bypasses independent Saved Draw checks.
        with pytest.raises(ValueError, match="Manual Save"):
            prepare(signed=NS(editions=()))
        assert len(calls) == 3
        changed, _ = prepare(changed_cp=NS(**vars(cp)))
        assert changed is not third and len(calls) == 4

    with slots.global_replay_projection_scope():
        fresh, _ = prepare()
        assert fresh is not third and len(calls) == 5


@pytest.mark.parametrize("changed", ["changed_state", "changed_world", "changed_health", "changed_life",
                                    "changed_command"])
def test_any_changed_frozen_input_forces_preparation(monkeypatch, changed):
    prepare, calls, _, _ = fixture(monkeypatch)
    value = (NS(action="next-slot", edition_id=None, data={}, expected_saved_head="new")
             if changed == "changed_command" else object())
    with slots.global_replay_projection_scope():
        one, _ = prepare()
        two, _ = prepare(**{changed: value})
        assert one is not two and len(calls) == 2


def test_present_source_still_resolves_effective_week_and_exact_snapshot(monkeypatch):
    prepare, calls, _, _ = fixture(monkeypatch)
    first, second = NS(records=()), NS(records=())
    requested = []

    def for_week(ordinal):
        requested.append(ordinal)
        return first

    source = NS(for_week=for_week)
    with slots.global_replay_projection_scope():
        one, _ = prepare(source=source)
        two, _ = prepare(source=source)
        assert one is two and requested == [64, 64]
        assert calls[-1][-2] is first
        three, _ = prepare(source=NS(for_week=lambda _: second))
        assert three is not one and calls[-1][-2] is second
        absent, _ = prepare()
        assert absent is not three and calls[-1][-2] is not first
        assert len(calls) == 3
