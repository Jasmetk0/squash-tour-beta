"""Opt-in MA-15-0293 regression. Run from repository root with pytest on ddfd9ecb."""

import pytest

from beta_engine.domain.matches.models import MatchResult, MatchTerminationReason
from beta_engine.domain.tournaments.group_standings_authority import (
    TournamentGroupStandingsBuilder,
    TournamentGroupStandingsUnresolvedTie,
)
from beta_engine.domain.tournaments.walkover_authority import TournamentWalkoverResult
from tests.domain.test_tournament_group_standings_authority import fp, played, schedule_four


def standings(ab):
    schedule = schedule_four()
    results = {
        "A-D": played("A-D", "A", "D", "A", (2, 0)),
        "B-C": played("B-C", "B", "C", "B", (2, 0)),
        "A-C": played("A-C", "A", "C", "C", (0, 2)),
        "B-D": played("B-D", "B", "D", "B", (2, 0)),
        "A-B": ab,
        # The losing game point keeps C and D out of a second two-way tie.
        "C-D": played("C-D", "C", "D", "D", (1, 2)),
    }
    receipts = tuple(
        TournamentGroupStandingsBuilder.receipt_from_result(
            scheduled_match=match,
            result=results[match.match_id],
            result_fingerprint=fp(str(i)),
            retirement_policy=True,
        )
        for i, match in enumerate(schedule.matches, start=1)
    )
    table = TournamentGroupStandingsBuilder.build(
        schedule=schedule,
        receipts=receipts,
        command_id="audit-15-0293",
        schema_version="tournament_group_standings_authority.v3",
    )
    return table.groups[0].rows


def test_completed_head_to_head():
    rows = standings(played("A-B", "A", "B", "A", (2, 0)))
    assert [(r.player_id, r.wins, r.group_points) for r in rows] == [
        ("A", 2, 8), ("B", 2, 8), ("C", 1, 5), ("D", 1, 3)
    ]


def test_walkover_is_not_a_played_head_to_head():
    with pytest.raises(TournamentGroupStandingsUnresolvedTie) as caught:
        standings(TournamentWalkoverResult(
            match_id="A-B", winner_player_id="A", loser_player_id="B"
        ))
    assert caught.value.player_ids == ("A", "B")
    assert caught.value.reason == "head_to_head_is_walkover_not_played_match"


def test_retirement_decides_head_to_head_but_not_game_ratios():
    # Keep one actually completed game. The generic fixture defaults to set 3.
    partial = played(
        "A-B", "A", "B", "A", (1, 0), termination=MatchTerminationReason.RETIREMENT
    )
    ab = MatchResult.model_validate({**partial.model_dump(), "retired_at_set_start": 2})
    rows = standings(ab)
    assert [(r.player_id, r.wins, r.group_points) for r in rows[:2]] == [
        ("A", 2, 8), ("B", 2, 8)
    ]
    assert [(r.games_won, r.games_lost) for r in rows[:2]] == [(2, 2), (4, 0)]
    assert [(r.points_won, r.points_lost) for r in rows[:2]] == [(32, 32), (44, 20)]
    assert all(r.played_matches == 3 and not r.walkovers_received and not r.walkovers_conceded for r in rows)
