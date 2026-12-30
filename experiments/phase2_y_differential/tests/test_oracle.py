"""Real standalone engine controls and corruptions of their decoded copies only."""

import pytest

from experiments.phase2_y_differential.oracle import check_match


@pytest.fixture(scope="module")
def cases():
    # The existing synthetic benchmark fixture also binds import paths to this tree.
    from tools.bench_match_engine import build_cases

    return build_cases(7)


def _play(case, retire=None):
    from beta_engine.core import DeterministicRng
    from beta_engine.domain.matches import MatchEngine
    from beta_engine.domain.matches.models import RetirementRule

    context = case.context
    if retire:
        # The leading player can be the one who retires.
        rule = RetirementRule(
            enabled=True,
            retired_player_id=context.player_b.player.player_id,
            set_number=retire,
        )
        context = context.model_copy(update={"retirement_rule": rule})
    return MatchEngine(DeterministicRng(case.simulation_seed)).simulate(context)


@pytest.fixture(scope="module")
def played(cases):
    return _play(cases[0])


def _check(result):
    mid = result["match_id"]
    check_match(mid, {"match_id": mid, "result": result})


def test_scoring_includes_lets_and_deuce(cases, played):
    result = played.model_dump(mode="json")
    assert result["rally_log"]["replay_rallies"] > 0
    _check(result)
    deuce = _play(cases[6]).model_dump(mode="json")
    assert any(game["winner_games"] > deuce["games_to"] for game in deuce["sets"])
    _check(deuce)


@pytest.mark.parametrize("number", [1, 2])
def test_pre_set_retirement_does_not_invent_play(cases, number):
    result = _play(cases[0], retire=number).model_dump(mode="json")
    assert (result["termination_reason"], result["retired_at_set_start"]) == (
        "RETIREMENT",
        number,
    )
    assert len(result["sets"]) == number - 1
    assert result["sets_won"][result["loser_player_id"]] == number - 1
    _check(result)
    result["retired_player_id"] = result["winner_player_id"]
    with pytest.raises(AssertionError, match="retirement"):
        _check(result)


@pytest.mark.parametrize(
    ("path", "replacement", "rule"),
    [
        (("rally_log", "events", 3, "score_after", "points_a"), 500, "rally score"),
        (("rally_log", "events", 4, "score_before", "points_a"), 500, "rally score"),
        (("rally_log", "events", 0, "score_before", "sets_b"), True, "rally score"),
        (
            ("rally_log", "events", 0, "post_rally_state", "match_complete"),
            True,
            "boundary flags",
        ),
        (("rally_log", "events", 0, "rally_in_set"), 2, "rally boundary"),
        (("rally_log", "events", 0, "rally_seed"), "²", "rally seed"),
        (
            ("rally_log", "events", 0, "rules_resolution", "point_winner_player_id"),
            "P3",
            "rally decision",
        ),
        (("rally_log", "events", 0, "previous_event_hash"), "wrong", "rally chain"),
        (
            ("rally_log", "events", 0, "score_mutations", 0, "player_id"),
            "P3",
            "point award",
        ),
        (("rally_log", "events", 0, "official_resolution"), "YES_LET", "Yes Let point"),
        (
            ("timeline_log", "events", 0, "rally_event_hash"),
            "wrong",
            "timeline rally reference",
        ),
        (("timeline_log", "events", 0, "rally_index"), 2, "rally order"),
        (
            ("stamina_log", "transitions", 0, "source_timeline_event_hash"),
            "wrong",
            "stamina reference",
        ),
        (("stamina_log", "transitions", 1, "states_before"), [], "stamina continuity"),
        (("stamina_log", "final_states"), [], "log ends"),
        (("retired_player_id",), "P3", "match winner"),
        (("sets", 0, "winner_games"), 12, "set and rally score"),
        (("sets", 0, "ended_by_retirement"), True, "played set boundary"),
        (("sets_won", "PA-000"), 3, "game tally"),  # both sides reported at target
        (("best_of",), 3, "boundary flags"),
    ],
)
def test_drift_rejected_even_if_both_profiles_emit_it(played, path, replacement, rule):
    result = played.model_dump(mode="json")
    target = result
    for name in path[:-1]:
        target = target[name]
    assert target[path[-1]] != replacement
    target[path[-1]] = replacement
    with pytest.raises(AssertionError, match=rule):
        _check(result)


def test_matching_score_summary_cannot_mask_an_extra_point(played):
    result = played.model_dump(mode="json")
    last = result["sets"][-1]
    score = result["rally_log"]["events"][-1]["score_after"]
    assert last["winner_games"] == 11 and last["loser_games"] == 0
    side = (
        "points_a" if last["winner_player_id"] == result["player_a_id"] else "points_b"
    )
    last["winner_games"] = score[side] = 12
    with pytest.raises(AssertionError, match="set and rally score"):
        _check(result)


def test_label_cannot_turn_a_finished_match_into_a_retirement(played):
    result = played.model_dump(mode="json")
    result.update(
        termination_reason="RETIREMENT",
        retired_player_id=result["loser_player_id"],
        retired_at_set_start=len(result["sets"]) + 1,
    )
    with pytest.raises(AssertionError, match="retirement"):
        _check(result)


def test_older_rally_schema_is_not_interpreted_as_current(played):
    result = played.model_dump(mode="json")
    result["rally_log"]["schema_version"] = "match_rally_log.v5"
    with pytest.raises(NotImplementedError, match="v6"):
        _check(result)


def test_interior_drift_identifies_match_and_rally(played):
    result = played.model_dump(mode="json")
    result["rally_log"]["events"][3]["score_after"]["points_a"] = 500
    with pytest.raises(
        AssertionError, match=f"{result['match_id']}.*rally score at index 4"
    ):
        _check(result)
