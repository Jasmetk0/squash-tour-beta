"""Bulk effect inputs are the exact ordered subset of the original slot roster."""
from types import SimpleNamespace

import pytest

from beta_engine.domain.players.calendar_continuation_match import continuation_states
from beta_engine.domain.tournaments.calendar_global_slots import (
    _effect_players,
    _slot_effect_roster,
)


def player(pid, form=100):
    return SimpleNamespace(
        player_id=pid, current_form=form, match_sharpness=70, long_term_fatigue=10,
    )


@pytest.mark.pr_critical
@pytest.mark.parametrize("ids", [("a", "z"), ("z", "a"), ("a", "a"), ("missing", "a"), ("x", "y"), ()])
def test_slot_roster_preserves_original_selection_including_duplicates(ids):
    players = (player("z"), player("a", 91), player("c"), player("a", 98))
    indexed = _slot_effect_roster(players)
    selected = _effect_players(players, indexed, ids)
    expected = tuple(p for p in players if p.player_id in ids)
    assert len(selected) == len(expected)
    assert all(a is b for a, b in zip(selected, expected, strict=True))
    assert continuation_states(SimpleNamespace(players=selected), ids) == continuation_states(
        SimpleNamespace(players=players), ids
    )


@pytest.mark.pr_critical
def test_foreign_or_missing_index_is_never_used():
    first = (player("a", 91), player("z"))
    second = (player("a", 100), player("z"))
    assert _effect_players(second, _slot_effect_roster(first), ("a", "z")) is second
    assert _effect_players(second, None, ("a", "z")) is second


class CountingRoster(tuple):
    visits = 0

    def __iter__(self):
        for row in super().__iter__():
            self.visits += 1
            yield row


@pytest.mark.pr_critical
def test_1040_player_64_match_slot_scans_roster_once():
    players = CountingRoster(player(f"p-{i:04d}", 90 + i % 20) for i in range(1040))
    pairs = tuple((f"p-{i:04d}", f"p-{1039-i:04d}") for i in range(64))
    expected = tuple(continuation_states(SimpleNamespace(players=players), ids) for ids in pairs)
    assert players.visits == 1040 * 64
    players.visits = 0
    roster = _slot_effect_roster(players)
    actual = tuple(
        continuation_states(SimpleNamespace(players=_effect_players(players, roster, ids)), ids)
        for ids in pairs
    )
    assert actual == expected
    assert players.visits == 1040
