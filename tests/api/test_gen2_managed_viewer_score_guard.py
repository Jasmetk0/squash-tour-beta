"""Public score projection has no synthetic default for missing game totals."""

from types import SimpleNamespace

import pytest

from beta_engine.api.gen2_managed_viewer_results import _public_games
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def test_two_actual_player_totals_including_a_recorded_zero_are_preserved():
    assert _public_games(SimpleNamespace(sets_won={"home": 3, "away": 0}), "home", "away") == (3, 0)


@pytest.mark.parametrize("scores", [{"home": 3}, {"home": 3, "away": -1},
                                    {"home": 3, "away": 0, "external": 2}])
def test_unverified_score_is_never_translated_to_a_public_zero(scores):
    with pytest.raises(G2IntegrityError, match="two exact public game totals"):
        _public_games(SimpleNamespace(sets_won=scores), "home", "away")
