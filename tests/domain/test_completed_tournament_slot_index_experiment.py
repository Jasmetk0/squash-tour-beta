"""First frozen slot selection preserves replay memo identity and missing-source failure."""
from types import SimpleNamespace as N

import pytest

from beta_engine.domain.tournaments import calendar_global_slots as slots
from tests.domain.test_calendar_global_slot_contracts import authority


@pytest.mark.parametrize("owner", [None, "fork"])
def test_first_slot_is_the_first_in_ledger_not_last(owner):
    a = authority("edition")
    ordered = tuple(N(match_id=f"edition:{suffix}") for suffix in slots.bracket(a))
    first = slots.GlobalSlot.model_construct(
        authorities=(a,), accepted=ordered,
        scheduled=(N(edition_id="edition"),),
    )
    later = slots.GlobalSlot.model_construct(
        authorities=(a,), accepted=(),
        scheduled=(N(edition_id="edition"),),
    )
    marker = object()
    key = ("edition", id(a), tuple(map(id, ordered)), id(first), owner)
    scope = {"tournaments": {}, "completed_knockouts": {key: ((a, ordered, first), marker)}}
    token = slots._replay_projections.set(scope)
    try:
        # Intentionally synthetic slot bodies: this exercises memo lookup and
        # first-slot selection, not the sporting model validation.
        assert slots.completed_tournaments((first, later), owner=owner) == (marker,)
        assert slots.completed_tournaments((first,), owner=owner) == (marker,)
        missing = first.model_copy(update={"scheduled": ()})
        with pytest.raises(StopIteration):
            slots.completed_tournaments((missing,), owner=owner)
        partial = missing.model_copy(update={"accepted": ()})
        assert slots.completed_tournaments((partial,), owner=owner) == ()
    finally:
        slots._replay_projections.reset(token)
