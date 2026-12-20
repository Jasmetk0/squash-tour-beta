"""Fixed two-player structural checks remain exact on the rally hot path."""
from itertools import product

import pytest

from beta_engine.domain.matches.rallies import RallyControlSegment, RallyControlTrace


def workload(pid):
    return dict(player_id=pid, effort_level="NORMAL", intensity_multiplier=1.0,
                control_pressure_factor=1.0, workload_units=0.1)


def change(pid):
    return dict(player_id=pid, from_level="NORMAL", to_level="INCREASED",
                reason="TACTICAL_VARIATION")


def segment_data():
    return dict(segment_index=1, state_before="NEUTRAL", state_after="NEUTRAL",
                transition_kind="STAY", phase_pace="BALANCED", estimated_shot_count=2,
                elapsed_seconds=1.0, closure_probability=0.5, closure_roll=0.25,
                closed_rally=True, player_workloads=[workload("a"), workload("b")])


@pytest.mark.parametrize("ids", [ids for n in range(4) for ids in product(("a", "b", "foreign"), repeat=n)])
def test_segment_effort_change_guard_matches_original_predicate(ids):
    body = {**segment_data(), "effort_changes": [change(pid) for pid in ids]}
    if any(pid not in ("a", "b") for pid in ids):
        with pytest.raises(ValueError, match="non-participant"):
            RallyControlSegment.model_validate(body)
    elif len(set(ids)) != len(ids):
        with pytest.raises(ValueError, match="only once"):
            RallyControlSegment.model_validate(body)
    else:
        validated = RallyControlSegment.model_validate(body)
        assert tuple(c.player_id for c in validated.effort_changes) == ids


def test_segment_retains_distinct_players_transition_and_closure_checks():
    original = segment_data()
    for changes, match in (
        ({"player_workloads": [workload("a"), workload("a")]}, "two distinct player"),
        ({"transition_kind": "LOCAL_SHIFT"}, "transition kind"),
        ({"closed_rally": False}, "closure does not match"),
    ):
        with pytest.raises(ValueError, match=match):
            RallyControlSegment.model_validate({**original, **changes})


def trace_data():
    def total(pid):
        return dict(player_id=pid, opening_workload_units=0.1, segment_workload_units=0.1,
                    terminal_workload_units=0.1, mean_control_pressure_factor=1.0,
                    total_workload_units=0.3)
    return dict(trace_seed="1234", opening_state="NEUTRAL", opening_terminal_probability=0.1,
                opening_terminal_roll=0.6, segments=[segment_data()], final_state="NEUTRAL",
                closure_reason="NATURAL_TERMINAL", control_segment_count=1,
                opening_shot_count=2, terminal_shot_count=1, estimated_shot_count=5,
                opening_elapsed_seconds=1.0, terminal_elapsed_seconds=1.0,
                active_rally_duration=3.0, probability_before_control_player_a=0.5,
                terminal_probability_player_a=0.5, terminal_roll=0.5,
                player_workloads=[total("a"), total("b")])


@pytest.mark.parametrize("ids", [("a", "b"), ("b", "a"), ("a", "foreign")])
def test_trace_keeps_exact_segment_workload_order(ids):
    body = trace_data()
    body["segments"][0]["player_workloads"] = [workload(pid) for pid in ids]
    if ids == ("a", "b"):
        model = RallyControlTrace.model_validate(body)
        assert RallyControlTrace.model_validate_json(model.model_dump_json()) == model
    else:
        with pytest.raises(ValueError, match="workload order is inconsistent"):
            RallyControlTrace.model_validate(body)


def test_trace_rejects_repeated_player_in_summary():
    body = trace_data()
    body["player_workloads"][1]["player_id"] = "a"
    with pytest.raises(ValueError, match="two distinct player"):
        RallyControlTrace.model_validate(body)
