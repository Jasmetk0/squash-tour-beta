"""Independent group ranking controls for the synthetic W52 exercises."""
import pytest

from tests.support.atp_finals_standings import check_positions, rank_group

pytestmark = pytest.mark.smoke


def _cycle(lost, *, best_of=3, against_d=(4, 4, 4)):
    # A, B and C each have two wins. D loses to all three.
    result = []
    for i, ((winner, loser), taken) in enumerate(zip(("ab", "bc", "ca", "ad", "bd", "cd"), lost, strict=True)):
        low = 4 if i < 3 else against_d[i-3]
        games = [(loser, 11, 4)] * taken + [(winner, 11, low)] * (best_of // 2 + 1)
        result.append((winner, loser, best_of, games))
    return result


@pytest.mark.parametrize("lost, best_of, against_d, expected", [
    ((0, 0, 1, 0, 0, 1), 3, (4, 4, 4), "abcd"),  # 9, 8, 6 table points
    ((0, 0, 1, 1, 0, 1), 3, (4, 4, 4), "abcd"),  # A beat B despite a lower game ratio
    ((1, 1, 0, 0, 1, 2), 5, (9, 8, 0), "abcd"),  # 11 each, 6/4 then 7/5 twice, B beat C
    ((0, 0, 0, 0, 0, 0), 3, (7, 5, 1), "cbad"),  # points from all games, including D
    ((0, 0, 0, 0, 0, 0), 3, (9, 2, 2), "bcad"),  # head to head after the points ratio
])
def test_three_players_on_two_wins(lost, best_of, against_d, expected):
    completed = _cycle(lost, best_of=best_of, against_d=against_d)
    ranked = rank_group(completed)
    assert "".join(p for p, _ in ranked) == expected
    assert rank_group(list(reversed(completed))) == ranked
    assert [row.wins for _, row in ranked] == [2, 2, 2, 0]
    assert sum(row.group_points for _, row in ranked) == 6 * (best_of + 1)


def test_tied_teams_do_not_use_player_identity_or_undocumented_draw_order():
    with pytest.raises(AssertionError, match="Admin decision"):
        rank_group(_cycle((0,) * 6))


@pytest.mark.parametrize("defect", ["missing", "extra", "too_many_games", "unfinished", "wrong_game_score"])
def test_only_six_fully_played_matches_supply_ratios(defect):
    completed = _cycle((0, 0, 1, 1, 0, 1))
    if defect == "missing":
        completed.pop()
    elif defect == "extra":
        completed.append(completed[1])
    elif defect == "too_many_games":
        completed[0][3].append(("a", 11, 0))
    elif defect == "unfinished":
        completed[0][3].pop()
    else:
        completed[0][3][-1] = ("a", 11, 10)
    with pytest.raises(AssertionError):
        rank_group(completed)


@pytest.mark.parametrize("defect", ["exchange", "seeding", "two_thirds"])
def test_identical_awards_cannot_hide_a_changed_group_finish_or_crossover(defect):
    ordered = [list("abcd"), list("efgh")]
    semis = [("a", "f"), ("e", "b")]
    awards = [{"player_id": p, "reached_stage": f"group_position_{i+1}" if i >= 2 else "semifinal"}
              for group in ordered for i, p in enumerate(group)]
    check_positions(ordered, semis, awards)
    if defect == "exchange":
        awards[2]["reached_stage"], awards[3]["reached_stage"] = "group_position_4", "group_position_3"
    elif defect == "seeding":
        semis = [("a", "e"), ("b", "f")]
    else:
        awards[3]["reached_stage"] = "group_position_3"
    with pytest.raises(AssertionError):
        check_positions(ordered, semis, awards)
