"""A different ranking reference may reorder the same two played Q losses."""
import pytest

from beta_engine.core import DeterministicRng
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.matches import MatchEngine, MatchTerminationReason
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity, TournamentEntryFieldResolver
from beta_engine.domain.tournaments.lucky_loser_authority import (
    TournamentLuckyLoserOrderAuthorityBuilder, TournamentLuckyLoserQualificationMatchEvidence,
)
from beta_engine.domain.tournaments.phase_rankings import DrawPublications, PhaseRankingTemplate
from tests.domain.test_match_engine import _context, _player
from tests.domain.test_phase_rankings import commit, cut, example

pytestmark = pytest.mark.pr_critical


def _frozen(base, role):
    policy = base.entry.policy
    if role:
        policy = policy.model_copy(update={"revision": 2, "lucky_loser_reference": role})
    entry = base.entry.model_copy(update={"policy": policy})
    selected = base.model_copy(update={"entry": entry})
    pubs = DrawPublications.model_validate_json(selected.model_dump_json())
    apps, _ = cut(pubs.entry)
    cap = TournamentEntryFieldCapacity(main_draw_size=4, qualification_draw_size=4, qualifier_spots=2)
    field = TournamentEntryFieldResolver.build_initial(authority=pubs.entry, applications=apps, capacity=cap)
    inputs = commit(pubs, field)
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="draw")
    return pubs, inputs, draw


def _play(draw):
    engine = MatchEngine(rng=DeterministicRng(777))
    for section, bracket in enumerate(draw.qualification_brackets, 1):
        a, b = [_player(player_id=s.player_id, base=76) for s in bracket.slots]
        node, = bracket.nodes
        result = engine.simulate(_context(node.node_id, a, b))
        assert result.termination_reason == MatchTerminationReason.COMPLETED
        yield TournamentLuckyLoserQualificationMatchEvidence(
            match_id=node.node_id, section_id=bracket.section_id or f"Q{section}", round_number=node.round_number,
            winner_player_id=result.winner_player_id, loser_player_id=result.loser_player_id,
            result_fingerprint=canonical_hash(result.model_dump(mode="json")),
        )


@pytest.mark.parametrize("clock", [RunCalendar.earth_default, RunCalendar.fax_default])
def test_role_switch_reverses_real_losers_across_the_season_boundary(clock):
    base = example(clock, 1, 3)
    roles = dict(main_entry=base.entry.main, qualification_entry=base.entry.qualification,
                 main_seed=base.main_seed, qualification_seed=base.qualification_seed)
    before, initial, draw = _frozen(base, None)
    assert "lucky_loser_reference" not in before.model_dump_json()
    with pytest.raises(ValueError, match="LL_EXPLICIT_RANKING_ROLE_REQUIRED"):
        before.lucky_loser_publication(initial)
    evidence = tuple(_play(draw))
    assert len(evidence) == 2
    orders = {}
    for role, expected in roles.items():
        tables, inputs, same = _frozen(base, role)
        assert inputs.ranking_snapshot_fingerprint == initial.ranking_snapshot_fingerprint
        assert same.qualification_brackets == draw.qualification_brackets
        assert same.main == draw.main
        with pytest.raises(ValueError, match="LL_PHASE_BINDING_MISMATCH"):
            tables.lucky_loser_publication(initial)
        chosen = tables.lucky_loser_publication(inputs)
        assert chosen == expected
        order = TournamentLuckyLoserOrderAuthorityBuilder.build(
            draw=same, tournament_ranking_authority=chosen, completed_qualification_matches=evidence,
        )
        assert order.tournament_ranking_authority_fingerprint == expected.fingerprint
        ranks = {row.player_id: row.rank for row in expected.ranking_snapshot.rows}
        assert order.ordered_player_ids == tuple(sorted((m.loser_player_id for m in evidence), key=ranks.get))
        orders[role] = order
    assert orders["main_entry"].ordered_player_ids == orders["qualification_entry"].ordered_player_ids[::-1]


def test_wrong_role_scope_and_snapshot_are_rejected():
    tables, inputs, _ = _frozen(example(), "qualification_entry")
    for patch in ({"branch_id": "foreign"}, {"event_id": "another"}, {"ranking_snapshot_fingerprint": "1"*64}):
        with pytest.raises(ValueError, match="LL_PHASE_BINDING_MISMATCH"):
            tables.lucky_loser_publication(inputs.model_copy(update=patch))
    unknown = tables.entry.policy.model_copy(update={"lucky_loser_reference": "latest"})
    with pytest.raises(ValueError):
        PhaseRankingTemplate.model_validate_json(unknown.model_dump_json())
