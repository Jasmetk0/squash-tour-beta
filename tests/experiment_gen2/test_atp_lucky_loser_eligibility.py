"""Synthetic LL eligibility with three different Q terminals on the same Draw."""
import pytest

from beta_engine.domain.matches import MatchTerminationReason
from beta_engine.experiment_gen2.ordinary_template_lucky_losers import _played_order
from tests.api.test_gen2_qualification_eligibility import _qualification, _simulate

pytestmark = pytest.mark.smoke


@pytest.mark.parametrize("retire_index", [None, 0, 1])
def test_one_auto_bye_with_played_and_retired_qualification_finals(retire_index):
    ranking, draw, topology = _qualification(5, sections=3)
    contested = [i for i, section in enumerate(draw.qualification_brackets)
                 if all(s.player_id for s in section.slots)]
    assert len(contested) == 2 and len(topology.bye_winners) == 1
    retirement = () if retire_index is None else (contested[retire_index],)
    matches = tuple(_simulate(draw, retirement))
    assert len(matches) == 2 and all(m.result.rally_log.events for m in matches)
    finished = [m for m in matches if m.result.termination_reason == MatchTerminationReason.COMPLETED]
    assert len(finished) == (1 if retirement else 2)
    order = _played_order(draw, ranking, topology, matches)
    assert order == _played_order(draw, ranking, topology, matches[::-1])
    assert len(order.qualification_terminal_result_fingerprints) == 3
    auto, = order.qualification_auto_bye_terminals
    assert (auto.match_id, auto.winner_player_id) == topology.bye_winners[0]
    assert auto.winner_player_id not in order.ordered_player_ids
    rank = {r.player_id: r.rank for r in ranking.ranking_snapshot.rows}
    expected = sorted(finished, key=lambda match: rank[match.result.loser_player_id])
    assert order.ordered_player_ids == tuple(m.result.loser_player_id for m in expected)
    assert [(row.priority_ordinal, row.elimination_match_id) for row in order.candidates] == [
        (i, m.match_id) for i, m in enumerate(expected, 1)
    ]
    for missing in matches:
        with pytest.raises(ValueError, match="until Qualification is complete"):
            _played_order(draw, ranking, topology, tuple(m for m in matches if m is not missing))
