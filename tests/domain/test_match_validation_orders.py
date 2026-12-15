"""Check both input orders and every distance in the persisted control schema."""

import itertools

import pytest
from pydantic import ValidationError

from beta_engine.domain.matches.rallies import (
    RallyControlSegment, RallyControlState, RallyControlTransitionKind,
)
from beta_engine.domain.matches.stamina import StaminaTransition
from tests.domain.test_match_stamina import _result

pytestmark = pytest.mark.pr_critical


def _workload(pid):
    return dict(player_id=pid, effort_level="NORMAL", intensity_multiplier=1,
                control_pressure_factor=1, workload_units=1)


def _control():
    return dict(segment_index=1, phase_pace="FAST", estimated_shot_count=2, elapsed_seconds=3,
                closure_probability=0.25, closure_roll=0.25, closed_rally=False,
                player_workloads=[_workload("a"), _workload("b")])


@pytest.mark.parametrize("before,after", itertools.product(RallyControlState, repeat=2))
def test_exactly_one_valid_control_distance(before, after):
    order = list(RallyControlState)
    distance = abs(order.index(before) - order.index(after))
    kind = {0: "STAY", 1: "LOCAL_SHIFT", 4: "DIRECT_REVERSAL"}.get(distance, "SIGNIFICANT_BREAK")
    for option in RallyControlTransitionKind:
        data = dict(_control(), state_before=before, state_after=after, transition_kind=option)
        if option.value == kind:
            segment = RallyControlSegment.model_validate(data)
            assert RallyControlSegment.model_validate_json(segment.model_dump_json()) == segment
        else:
            with pytest.raises(ValidationError, match="distance"):
                RallyControlSegment.model_validate(data)


def test_empty_and_changed_effort_require_the_same_pair():
    data = dict(_control(), state_before="NEUTRAL", state_after="NEUTRAL", transition_kind="STAY")
    change = dict(player_id="a", from_level="NORMAL", to_level="INCREASED", reason="TACTICAL_VARIATION")
    segment = RallyControlSegment.model_validate(dict(data, effort_changes=[change, dict(change, player_id="b")]))
    assert len(segment.effort_changes) == 2
    for overrides, reason in [
        (dict(effort_changes=[change, change]), "only once"),
        (dict(effort_changes=[dict(change, player_id="x")]), "non-participant"),
        (dict(player_workloads=[_workload("a")] * 2), "distinct"),
        (dict(closed_rally=True), "probability"),
    ]:
        with pytest.raises(ValidationError, match=reason):
            RallyControlSegment.model_validate(dict(data, **overrides))


def test_every_independent_bar_order_accepts_correct_deltas_and_rejects_mismatch():
    item = _result().stamina_log.transitions[0]
    for before, after in itertools.product(itertools.permutations(range(3)), repeat=2):
        payload = item.model_dump(mode="json")
        for key, order in (("states_before", before), ("states_after", after)):
            bars = payload[key][0]["bars"]
            payload[key][0]["bars"] = [bars[i] for i in order]
        state = item.model_copy(update={
            key: tuple(type(player).model_validate(row) for player, row in zip(getattr(item, key), payload[key], strict=True))
            for key in ("states_before", "states_after")
        })
        payload["transition_hash"] = StaminaTransition._transition_hash(state)
        assert StaminaTransition.model_validate(payload).transition_index == item.transition_index
        first = payload["states_after"][0]["bars"][0]
        first["current"] = 0 if first["current"] else first["capacity"]
        with pytest.raises(ValidationError, match="delta does not match"):
            StaminaTransition.model_validate(payload)
