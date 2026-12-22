"""Contracts for narrowly retaining pure computed values between native steps."""
from types import SimpleNamespace

from beta_engine.domain.replay_scope import active_memo, identity_values, replay_value_scope
from beta_engine.experiment_gen2.runtime_l2 import (
    MAX_RETAINED_TERMINAL_PROJECTIONS, _retain_terminal_projection_values,
)


def add(name, objects, value, *, key=()):
    return identity_values(name, objects, lambda: value, key=key)


def prune(slots, state):
    memo = active_memo()
    memo["composite"] = _retain_terminal_projection_values(memo["composite"], slots, state)
    return memo["composite"]


def fixture():
    authority = object()
    slot_one = SimpleNamespace(authorities=(authority,))
    slot_two = SimpleNamespace(authorities=(authority,))
    confirmed = SimpleNamespace(result_confirmed=True)
    state = SimpleNamespace(editions=(confirmed,))
    return authority, slot_one, slot_two, confirmed, state


def test_exact_terminal_and_publication_retained_with_original_order_and_clock():
    a, s1, s2, confirmed, state = fixture()
    event, rows, clock = object(), object(), object()
    with replay_value_scope(fresh=True):
        add("canonical_slot_result", (a, s1, s2), event, key=(None,))
        add("published_edition_results", (confirmed, event), rows, key=(clock,))
        assert len(prune((s1, s2), state)) == 2
        assert add("canonical_slot_result", (a, s1, s2), object(), key=(None,)) is event
        assert add("published_edition_results", (confirmed, event), object(), key=(clock,)) is rows
        reversed_result, other_clock = object(), object()
        assert add("canonical_slot_result", (a, s2, s1), reversed_result, key=(None,)) is reversed_result
        assert add("published_edition_results", (confirmed, event), other_clock, key=(object(),)) is other_clock


def test_replaced_or_removed_slot_and_unowned_authority_drop_projections():
    a, s1, s2, confirmed, state = fixture()
    event = object()
    with replay_value_scope(fresh=True):
        add("canonical_slot_result", (a, s1, s2), event, key=(None,))
        add("published_edition_results", (confirmed, event), object(), key=(object(),))
        assert not prune((s1, SimpleNamespace(authorities=(a,))), state)
        add("canonical_slot_result", (a, s1, s2), event, key=(None,))
        assert not prune((s1,), state)
        add("canonical_slot_result", (object(), s1, s2), event, key=(None,))
        assert not prune((s1, s2), state)


def test_incomplete_foreign_and_unrelated_values_are_not_retained():
    a, s1, s2, confirmed, state = fixture()
    with replay_value_scope(fresh=True):
        add("canonical_slot_result", (a, s1), None, key=(None,))
        add("canonical_slot_result", (a, s1, s2), object(), key=("foreign",))
        add("any_other_composite", (a,), object())
        add("published_edition_results", (confirmed, object()), object(), key=(object(),))
        assert not prune((s1, s2), state)


def test_changed_confirmed_authority_or_event_cannot_reuse_publication():
    a, s1, s2, confirmed, state = fixture()
    result = object()
    with replay_value_scope(fresh=True):
        add("canonical_slot_result", (a, s1, s2), result, key=(None,))
        add("published_edition_results", (confirmed, result), object(), key=(object(),))
        replaced = SimpleNamespace(result_confirmed=True)
        assert len(prune((s1, s2), SimpleNamespace(editions=(replaced,)))) == 1
        add("published_edition_results", (replaced, object()), object(), key=(object(),))
        assert len(prune((s1, s2), SimpleNamespace(editions=(replaced,)))) == 1


def test_retention_is_capped_and_fresh_scope_is_empty():
    slots, authorities, results = [], [], []
    with replay_value_scope(fresh=True):
        for i in range(MAX_RETAINED_TERMINAL_PROJECTIONS + 3):
            a, slot, event = object(), None, object()
            slot = SimpleNamespace(authorities=(a,))
            confirmed = SimpleNamespace(result_confirmed=True)
            slots.append(slot)
            authorities.append(confirmed)
            results.append(event)
            add("canonical_slot_result", (a, slot), event, key=(None,))
            add("published_edition_results", (confirmed, event), object(), key=(object(),))
        retained = prune(slots, SimpleNamespace(editions=authorities))
        assert len(retained) == 2 * MAX_RETAINED_TERMINAL_PROJECTIONS
        assert not any(entry[1] is results[0] for entry in retained.values())
    with replay_value_scope(fresh=True):
        assert not active_memo().get("composite")
