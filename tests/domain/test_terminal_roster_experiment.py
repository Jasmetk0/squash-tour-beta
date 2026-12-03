"""Differential replay of accepted effects; no new match simulation."""
from types import SimpleNamespace
import random

import pytest

from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.calendar_native_competition import terminal_players, terminal_players_scan
from beta_engine.domain.players.sporting import PlayerSportingRecord


def fixture(n, m, seed):
    rng = random.Random(seed)
    players = tuple(PlayerSportingRecord(
        player_id=f"p{i:05d}", attributes=tuple((a, 100) for a in CANONICAL_PLAYER_ATTRIBUTES),
        potential_ovr=150, potential_identity="id", potential_provenance="seed",
        development_timing="Standard", current_form=100, long_term_form_norm=100,
        match_sharpness=100, long_term_fatigue=0,
    ) for i in range(n))
    matches = tuple(SimpleNamespace(effects=tuple(SimpleNamespace(
        player_id=players[i].player_id, form_after=rng.randrange(201),
        sharpness_after=rng.randrange(101), fatigue_after=rng.randrange(101),
    ) for i in rng.sample(range(n), 2))) for _ in range(m))
    return players, matches


@pytest.mark.parametrize("n", [4, 17, 1040])
@pytest.mark.parametrize("m", [0, 1, 2, 3, 7, 31])
def test_terminal_projection_equivalence(n, m):
    players, matches = fixture(n, m, 1986)
    for roster, batch in (
        (players, matches), (tuple(reversed(players)), matches),
        (players + (players[0],), matches),
        (players, tuple(SimpleNamespace(effects=x.effects+x.effects[:1]) for x in matches)),
        (players, tuple(SimpleNamespace(effects=x.effects+(SimpleNamespace(player_id="unknown"),)) for x in matches)),
        (players, tuple(SimpleNamespace(effects=()) for x in matches)),
    ):
        before = tuple(x.model_dump_json() for x in roster)
        a = terminal_players_scan(roster, batch)
        b = terminal_players(roster, batch)
        assert tuple(x.model_dump_json() for x in a) == tuple(x.model_dump_json() for x in b)
        assert all((x is original) == (y is original) for x, y, original in zip(a, b, roster))
        assert tuple(x.model_dump_json() for x in roster) == before
        if not batch:
            assert a is b is roster


def test_iterable_fallback():
    players, matches = fixture(4, 7, 1986)
    assert terminal_players(players, iter(matches)) == terminal_players_scan(players, iter(matches))
