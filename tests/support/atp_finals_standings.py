"""Independent check of two four-player, fully played squash Finals groups.

This is a test oracle for these synthetic workloads only. It never advances
a tournament or resolves an outstanding Admin decision.
"""
from collections import Counter, defaultdict
from dataclasses import dataclass
from fractions import Fraction


@dataclass
class Totals:
    wins: int = 0
    group_points: int = 0
    games_won: int = 0
    games_lost: int = 0
    points_won: int = 0
    points_lost: int = 0


def _buckets(players, criterion):
    groups = defaultdict(list)
    for player in players:
        groups[criterion(player)].append(player)
    return [groups[value] for value in sorted(groups, reverse=True)]


def _ratio(won, lost):
    assert won or lost
    return (lost == 0, Fraction(won, lost or 1))


def rank_group(completed):
    """Master §15.14. Recompute from the original games, using all six matches."""
    scores, head_to_head = defaultdict(Totals), {}
    for winner, loser, best_of, games in completed:
        pair = frozenset((winner, loser))
        assert len(pair) == 2 and pair not in head_to_head and best_of in (3, 5)
        head_to_head[pair] = winner
        target = best_of // 2 + 1
        won = Counter()
        for pid, high, low in games:
            assert pid in pair and low >= 0 and high == max(11, low + 2)
            opponent = loser if pid == winner else winner
            assert won[pid] < target and won[opponent] < target
            won[pid] += 1
            scores[pid].games_won += 1
            scores[opponent].games_lost += 1
            scores[pid].points_won += high
            scores[pid].points_lost += low
            scores[opponent].points_won += low
            scores[opponent].points_lost += high
        assert won[winner] == target and won[loser] < target
        scores[winner].wins += 1
        scores[winner].group_points += 2 * target - won[loser]
        scores[loser].group_points += won[loser]
    assert len(scores) == 4 and len(head_to_head) == 6

    def resolve(players, criteria):
        if len(players) == 1:
            return players
        if len(players) == 2:
            winner = head_to_head[frozenset(players)]
            loser, = set(players) - {winner}
            return [winner, loser]
        assert criteria, "Group tie requires an explicit Admin decision"
        parts = _buckets(players, criteria[0])
        return [p for part in parts for p in resolve(part, criteria[1:])]

    tied = _buckets(scores, lambda p: (scores[p].wins, scores[p].group_points))
    ratios = (lambda p: _ratio(scores[p].games_won, scores[p].games_lost),
              lambda p: _ratio(scores[p].points_won, scores[p].points_lost))
    return [(player, scores[player]) for group in tied for player in resolve(group, ratios)]


def check_positions(ordered, semis, awards):
    """First meets second from the other group. Both nonqualifying places matter."""
    assert len(ordered) == 2 and len(semis) == 2
    left, right = ordered
    assert len(left) == len(right) == 4 and len(set(left) | set(right)) == 8
    assert {frozenset(pair) for pair in semis} == {
        frozenset((left[0], right[1])), frozenset((right[0], left[1])),
    }
    by_player = {row["player_id"]: row["reached_stage"] for row in awards}
    assert len(awards) == 8 and by_player.keys() == set(left) | set(right)
    for group in ordered:
        for i in (3, 4):
            assert by_player[group[i-1]] == f"group_position_{i}"


def check_standings(authority, matches, proof, semis):
    from beta_engine.domain.tournaments.calendar_groups import group_standings

    actual = group_standings(authority, matches)
    assert len(actual.groups) == 2 and not actual.admin_tie_resolutions
    played = defaultdict(list)
    for slot in authority.draw.schedule.matches:
        result = matches[slot.match_id].result
        assert result.termination_reason.value == "COMPLETED"
        games = [(g.winner_player_id, g.winner_games, g.loser_games) for g in result.sets]
        played[slot.group_index].append((result.winner_player_id, result.loser_player_id, result.best_of, games))
    assert set(played) == {1, 2}
    ordered = []
    for group in actual.groups:
        expected = rank_group(played[group.group_index])
        ordered.append([player for player, _ in expected])
        for place, (row, (player, totals)) in enumerate(zip(group.rows, expected, strict=True), 1):
            assert (row.position, row.player_id, row.played_matches) == (place, player, 3)
            assert all(getattr(row, name) == value for name, value in vars(totals).items())
    check_positions(ordered, semis, proof["awards"])
