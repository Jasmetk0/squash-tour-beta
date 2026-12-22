"""Contracts for narrowly retaining pure canonical values between native steps."""
from types import SimpleNamespace

from beta_engine.domain.replay_scope import active_memo, identity_values, replay_value_scope
from beta_engine.experiment_gen2.runtime_l2 import (
    MAX_RETAINED_TERMINAL_PROJECTIONS, _retain_terminal_projection_values,
)


def add(name, objects, value, *, key=()):
    return identity_values(name, objects, lambda: value, key=key)


def prune(slots):
    memo = active_memo()
    memo["composite"] = _retain_terminal_projection_values(memo["composite"], slots)
    return memo["composite"]


def fixture():
    authority = object()
    slot_one = SimpleNamespace(authorities=(authority,))
    slot_two = SimpleNamespace(authorities=(authority,))
    return authority, slot_one, slot_two


def test_exact_terminal_retained_but_publication_is_not():
    a, s1, s2 = fixture()
    event, rows, clock, confirmed = object(), object(), object(), object()
    with replay_value_scope(fresh=True):
        add("canonical_slot_result", (a, s1, s2), event, key=(None,))
        add("published_edition_results", (confirmed, event), rows, key=(clock,))
        assert len(prune((s1, s2))) == 1
        assert add("canonical_slot_result", (a, s1, s2), object(), key=(None,)) is event
        new_rows = object()
        assert add("published_edition_results", (confirmed, event), new_rows, key=(clock,)) is new_rows
        reversed_result = object()
        assert add("canonical_slot_result", (a, s2, s1), reversed_result, key=(None,)) is reversed_result


def test_replaced_or_removed_slot_and_unowned_authority_drop_projections():
    a, s1, s2 = fixture()
    event = object()
    with replay_value_scope(fresh=True):
        add("canonical_slot_result", (a, s1, s2), event, key=(None,))
        assert not prune((s1, SimpleNamespace(authorities=(a,))))
        add("canonical_slot_result", (a, s1, s2), event, key=(None,))
        assert not prune((s1,))
        add("canonical_slot_result", (object(), s1, s2), event, key=(None,))
        assert not prune((s1, s2))


def test_incomplete_foreign_and_unrelated_values_are_not_retained():
    a, s1, s2 = fixture()
    with replay_value_scope(fresh=True):
        add("canonical_slot_result", (a, s1), None, key=(None,))
        add("canonical_slot_result", (a, s1, s2), object(), key=("foreign",))
        add("any_other_composite", (a,), object())
        add("published_edition_results", (object(), object()), object(), key=(object(),))
        assert not prune((s1, s2))


def test_reordered_or_duplicate_current_slots_cannot_retain_old_projection():
    a, s1, s2 = fixture()
    with replay_value_scope(fresh=True):
        add("canonical_slot_result", (a, s1, s2), object(), key=(None,))
        assert not prune((s2, s1))
        add("canonical_slot_result", (a, s1, s1), object(), key=(None,))
        assert not prune((s1, s1, s2))


def test_retention_is_capped_and_fresh_scope_is_empty():
    slots, results = [], []
    with replay_value_scope(fresh=True):
        for _ in range(MAX_RETAINED_TERMINAL_PROJECTIONS + 3):
            a, event = object(), object()
            slot = SimpleNamespace(authorities=(a,))
            slots.append(slot)
            results.append(event)
            add("canonical_slot_result", (a, slot), event, key=(None,))
            add("published_edition_results", (object(), event), object(), key=(object(),))
        retained = prune(slots)
        assert len(retained) == MAX_RETAINED_TERMINAL_PROJECTIONS
        assert list(entry[1] for entry in retained.values()) == results[-MAX_RETAINED_TERMINAL_PROJECTIONS:]
    with replay_value_scope(fresh=True):
        assert not active_memo().get("composite")


def test_failed_computation_is_never_admitted():
    a, s1, s2 = fixture()
    def failed():
        raise ValueError("fixture")
    import pytest
    with replay_value_scope(fresh=True):
        with pytest.raises(ValueError):
            identity_values("canonical_slot_result", (a, s1, s2), failed, key=(None,))
        assert not prune((s1, s2))
