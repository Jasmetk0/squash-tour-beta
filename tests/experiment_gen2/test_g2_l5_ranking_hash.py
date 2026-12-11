"""The L5 ranking hash streams the same JSON bytes as the production hash."""

from types import SimpleNamespace

import pytest

from beta_engine.domain.rankings.calendar_official import _hash
from beta_engine.experiment_gen2.runtime_l5 import (
    L5Runtime,
    _official_bytes,
    _official_ranking_input_fingerprint,
)


@pytest.mark.parametrize("count", (0, 1, 511, 512, 513, 1025))
def test_l5_ranking_hash_matches_production_at_batch_boundaries(count):
    players = [{"player_id": "hráč"}]
    results = [{"edition_id": f"edice-{index:04}", "player_id": "hráč", "points": index} for index in range(count)]
    calendar = {"weeks_per_year": 61, "start_year": 2000}

    assert _official_ranking_input_fingerprint(
        players, (_official_bytes(row) for row in results), calendar,
    ) == _hash({"players": players, "results": results, "run_calendar": calendar})


class _RankingRow(dict):
    @property
    def edition_id(self):
        return self["edition_id"]

    @property
    def player_id(self):
        return self["player_id"]

    def model_dump(self, *, mode):
        assert mode == "json"
        return dict(self)


def test_l5_ranking_hash_merges_closed_and_window_authorities_in_production_order():
    calendar = {"weeks_per_year": 52}
    closed = _RankingRow(edition_id="b", player_id="hráč-a", points=5)
    early = _RankingRow(edition_id="a", player_id="hráč-a", points=4)
    later = _RankingRow(edition_id="c", player_id="hráč-z", points=3)
    stale_copy = _RankingRow(edition_id="b", player_id="hráč-a", points=99)
    players = [_RankingRow(player_id="hráč-z"), _RankingRow(player_id="hráč-a")]
    runtime = SimpleNamespace(
        closed_result_texts=lambda meta: (
            [(closed.edition_id, closed.player_id, _official_bytes(dict(closed)))],
            {closed.edition_id},
        ),
    )
    inputs = {
        "run_calendar": SimpleNamespace(to_metadata=lambda: calendar),
        "players": players,
        "results": [later, stale_copy, early],
    }

    assert L5Runtime.ranking_input(runtime, inputs) == _hash({
        "players": [dict(player) for player in reversed(players)],
        "results": [dict(early), dict(closed), dict(later)],
        "run_calendar": calendar,
    })
