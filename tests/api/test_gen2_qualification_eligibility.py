"""Only a completed, lost squash match creates LL eligibility."""
import pytest

from beta_engine.core import DeterministicRng
from beta_engine.domain.matches import MatchEngine, MatchTerminationReason, RetirementRule
from beta_engine.domain.tournaments.canonical_knockout_topology import project_canonical_draw_nodes
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthorityBuilder
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication, TournamentEntryFieldCapacity, TournamentEntryFieldResolver,
)
from beta_engine.experiment_gen2.ordinary_template_lucky_losers import _played_order
from tests.domain.test_match_engine import _player, _context
from tests.domain.test_ordinary_knockout_template import build_fixture_ranking

pytestmark = pytest.mark.pr_critical


def _qualification(n, *, sections=2):
    ids = tuple(f"p{i}" for i in range(4-sections+n))
    ranking = build_fixture_ranking("eligibility", ids)
    applications = tuple(TournamentEntryApplication(
        application_id=f"app-{pid}", run_id="run", branch_id="branch", event_id="eligibility",
        player_id=pid, entry_window="main", decision_slot_ordinal=1, nr_tie_break_token=pid,
    ) for pid in ids)
    cap = TournamentEntryFieldCapacity(main_draw_size=4, qualification_draw_size=2*sections, qualifier_spots=sections)
    field = TournamentEntryFieldResolver.build_initial(authority=ranking, applications=applications, capacity=cap)
    inputs = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking, field=field, field_sequence=1, command_id="entry", draw_seed=19,
        main_seed_count=None, qualification_seed_count=None, schema_version="tournament_draw_input_authority.v2",
    )
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="draw")
    return ranking, draw, project_canonical_draw_nodes(draw=draw)


def _simulate(draw, retire):
    from types import SimpleNamespace

    engine = MatchEngine(rng=DeterministicRng(777))
    for i, bracket in enumerate(draw.qualification_brackets):
        players = [_player(player_id=s.player_id, base=76) for s in bracket.slots if s.player_id]
        if len(players) == 1:
            continue
        key = bracket.nodes[0].node_id
        ctx = _context(key, *players)
        if i in retire:
            ctx = ctx.model_copy(update={"retirement_rule": RetirementRule(
                enabled=True, retired_player_id=players[0].player_id, set_number=2,
            )})
        result = engine.simulate(ctx)
        if i in retire:
            assert result.termination_reason == MatchTerminationReason.RETIREMENT
            assert result.winner_player_id == players[1].player_id
        yield SimpleNamespace(match_id=key, result=result)


@pytest.mark.parametrize("size,retire,count", [(4, (0,), 1), (4, (0, 1), 0), (3, (), 1)])
def test_retirement_and_auto_bye_preserve_terminal_but_do_not_create_candidates(size, retire, count):
    ranking, draw, topology = _qualification(size)
    matches = tuple(_simulate(draw, retire))
    order = _played_order(draw, ranking, topology, matches)
    assert len(order.qualification_terminal_result_fingerprints) == 2
    assert len(order.qualification_auto_bye_terminals) == 4-size
    assert len(order.candidates) == count
    assert tuple(c.priority_ordinal for c in order.candidates) == tuple(range(1, count+1))
    assert {c.elimination_match_id for c in order.candidates} == {
        m.match_id for m in matches if m.result.termination_reason == MatchTerminationReason.COMPLETED
    }
    assert _played_order(draw, ranking, topology, matches[::-1]) == order
    with pytest.raises(ValueError, match="until Qualification is complete"):
        _played_order(draw, ranking, topology, matches[:-1])
