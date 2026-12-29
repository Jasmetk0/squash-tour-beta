"""Domain regression suite for Phase III approved post-draw RWC Q-BYE rules."""
from __future__ import annotations

import json
from dataclasses import dataclass

import pytest

from beta_engine.application.canonical_tournament_points import (
    build_knockout_player_point_awards,
)
from beta_engine.application.season_point_awards_service import (
    FrozenPointAwardAuthority,
)
from beta_engine.domain.rankings.official import RankingWeek
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.draw_input_authority import (
    Q_WC_REPAIR_DRAW_INPUT_SCHEMA,
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.draw_revision_authority import (
    TournamentDrawRevision,
    TournamentDrawRevisionBuilder,
)
from beta_engine.domain.tournaments.post_draw_wild_card_repair import (
    TournamentPostDrawWildCardRepairAuthority,
    TournamentPostDrawWildCardRepairAuthorityBuilder,
)
from beta_engine.domain.tournaments.result_authority import (
    TournamentMatchResultAuthority,
    assemble_knockout_tournament_result,
)
from tests.support.v13_draw_repair_support import (
    V13ScenarioSpec,
    build_v13_domain_fixture,
    open_cutoff,
)


@dataclass(frozen=True, slots=True)
class _QByePhaseCase:
    q_window: int
    repair_seed: int | None
    expected_actions: frozenset[str]
    rwc_candidate: str
    label: str


def _q_players(draw: TournamentDrawAuthority) -> set[str]:
    return {
        slot.player_id
        for bracket in draw.qualification_brackets
        for slot in bracket.slots
        if slot.player_id is not None
    }


def _q_bye_slots(draw: TournamentDrawAuthority) -> list[tuple[str | None, int]]:
    return [
        (bracket.section_id, slot.slot_index)
        for bracket in draw.qualification_brackets
        for slot in bracket.slots
        if slot.entrant_kind == "bye"
    ]


def _build_zero_backfill_fixture(rwc_candidate: str = "P07"):
    return build_v13_domain_fixture(
        V13ScenarioSpec(
            player_count=14,
            main_wcs=("P05", "P06"),
            main_rwcs=(rwc_candidate,),
            q_wcs=("P13", "P14"),
            q_rwcs=(),
        )
    )


def _build_q_bye_repair_and_revision(fx, *, cmd: str, q_window: int = 3, repair_seed: int | None = None):
    repair = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=fx.draw,
        predecessor_draw_input=fx.draw_input,
        base_wild_card_authority=fx.main_wc,
        command_id=cmd,
        withdrawn_player_id="P05",
        unavailable_player_ids=(),
        replacement_cutoff_authority=open_cutoff(fx.draw, "P05"),
        qualification_wild_card_authority=fx.q_wc,
    )
    succ_input = TournamentDrawInputAuthorityBuilder.build_post_draw_wild_card_repair(
        previous=fx.draw_input,
        command_id=cmd,
        withdrawn_player_id=repair.withdrawn_player_id,
        replacement_player_id=repair.replacement_player_id,
        repair_authority_fingerprint=repair.fingerprint,
        qualification_replacement_player_id=repair.replacement_player_id,
        qualification_backfill_player_id=None,
        main_vacated_seed_number=repair.vacated_main_seed_number,
        qualification_vacated_seed_number=repair.vacated_qualification_seed_number,
        qualification_full_redraw_reseed=(q_window == 1),
    )
    revision = TournamentDrawRevisionBuilder.build_frozen_wild_card_repair(
        predecessor=fx.draw,
        successor_field=fx.field,
        successor_draw_input=succ_input,
        process_authority=fx.process,
        main_process_window_ordinal=3,
        qualification_process_window_ordinal=q_window,
        repair_draw_seed=repair_seed,
        sequence=1,
        command_id=cmd,
        wild_card_repair_authority=repair,
    )
    return repair, succ_input, revision


_PHASE_CASES = [
    pytest.param(
        _QByePhaseCase(q_win, seed, frozenset(actions), cand, lbl),
        id=f"{lbl}-w{q_win}",
    )
    for q_win, seed, actions in (
        (1, 555, ("full_redraw",)),
        (2, None, ("seed_cascade", "direct_slot_fill")),
        (3, None, ("frozen_rwc_q_bye",)),
    )
    for cand, lbl in (("P07", "seeded-q-rwc"), ("P12", "unseeded-q-rwc"))
]


@pytest.mark.parametrize("case", _PHASE_CASES)
def test_q_rwc_zero_backfill_places_q_bye_across_all_three_q_phases_v13(case: _QByePhaseCase):
    """Exact 14-player Q-WC fixture (0 below-cut reserves) resolves Q-BYE cleanly in all 3 phases."""
    fx = _build_zero_backfill_fixture(case.rwc_candidate)
    assert fx.q_wc.below_cut_player_ids == ()
    repair, succ_input, revision = _build_q_bye_repair_and_revision(
        fx,
        cmd=f"cmd-qbye-{case.label}-w{case.q_window}",
        q_window=case.q_window,
        repair_seed=case.repair_seed,
    )
    assert repair.schema_version == "tournament_post_draw_wild_card_repair.v4"
    assert repair.replacement_source == "qualification"
    assert repair.replacement_player_id == case.rwc_candidate
    assert repair.qualification_backfill_player_id is None
    assert succ_input.schema_version == Q_WC_REPAIR_DRAW_INPUT_SCHEMA
    assert len(succ_input.qualification_player_ids) == 7
    assert case.rwc_candidate in succ_input.wild_card_player_ids
    assert case.rwc_candidate not in succ_input.qualification_player_ids
    assert revision.qualification_repair_action in case.expected_actions
    assert len(_q_players(revision.successor_draw)) == 7
    assert case.rwc_candidate not in _q_players(revision.successor_draw)
    byes = _q_bye_slots(revision.successor_draw)
    assert len(byes) == 1
    if case.q_window == 3:
        assert byes == [(repair.qualification_section_id, repair.qualification_physical_slot_index)]


def test_q_rwc_zero_backfill_q_bye_is_deterministic_and_preserves_v1_v2_v3_and_non_collision():
    """Verify determinism, v1..v3 immutability with backfill, and zero collision with ATP v14."""
    assert Q_WC_REPAIR_DRAW_INPUT_SCHEMA == "tournament_draw_input_authority.q_wc_repair.v1"
    assert "v14" not in Q_WC_REPAIR_DRAW_INPUT_SCHEMA

    fx_zero = _build_zero_backfill_fixture()
    r1, _, _ = _build_q_bye_repair_and_revision(fx_zero, cmd="cmd-det")
    r2, _, _ = _build_q_bye_repair_and_revision(fx_zero, cmd="cmd-det")
    assert r1 == r2 and r1.fingerprint == r2.fingerprint

    fx_backfill = build_v13_domain_fixture()
    r_bf = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=fx_backfill.draw,
        predecessor_draw_input=fx_backfill.draw_input,
        base_wild_card_authority=fx_backfill.main_wc,
        command_id="cmd-bf",
        withdrawn_player_id="P05",
        unavailable_player_ids=("P17",),
        replacement_cutoff_authority=open_cutoff(fx_backfill.draw, "P05"),
        qualification_wild_card_authority=fx_backfill.q_wc,
    )
    assert r_bf.schema_version in {
        "tournament_post_draw_wild_card_repair.v2",
        "tournament_post_draw_wild_card_repair.v3",
    }
    assert r_bf.qualification_backfill_player_id == "P13"


def test_v4_q_bye_validators_reject_tampered_payloads_and_wrong_v7_action():
    fx = _build_zero_backfill_fixture()
    repair, _, rev = _build_q_bye_repair_and_revision(fx, cmd="cmd-tamper")
    raw = repair.model_dump(mode="json")
    with pytest.raises(ValueError, match="exhausted below-cut backfill"):
        TournamentPostDrawWildCardRepairAuthority.model_validate_json(
            json.dumps({**raw, "replacement_source": "external_reserve"})
        )
    with pytest.raises(ValueError, match="exhausted below-cut backfill"):
        TournamentPostDrawWildCardRepairAuthority.model_validate_json(
            json.dumps({**raw, "qualification_backfill_player_id": "P99", "qualification_backfill_ordinal": 1})
        )
    rev_raw = rev.model_dump(mode="json")
    with pytest.raises(ValueError, match="exact Q backfill/BYE action"):
        TournamentDrawRevision.model_validate_json(
            json.dumps({**rev_raw, "qualification_repair_action": "frozen_rwc_q_backfill"})
        )


def _resolve_source(src: str, slots: dict, winners: dict, q_winners: dict) -> str | None:
    if not src.startswith("slot:"):
        return winners[src.removeprefix("winner:")]
    slot = slots[int(src.removeprefix("slot:"))]
    if slot.entrant_kind == "bye":
        return None
    if slot.entrant_kind == "qualifier_placeholder":
        return q_winners[slot.placeholder_id]
    return slot.player_id


def _resolve_node_outcome(
    bracket, sides: tuple[str | None, str | None], bye_recipient: str | None
) -> tuple[str, str | None, str | None, str, str]:
    a, b = sides
    if a is None or b is None:
        winner = b or a
        assert winner is not None
        next_bye = winner if bracket.draw_type == "qualification" else bye_recipient
        return winner, None, next_bye, "BYE", "a" * 64
    winner, loser = (b, a) if a == bye_recipient else (a, b)
    return winner, loser, bye_recipient, "11-5 11-5 11-5", "b" * 64


def _play_single_node(bracket, node, sides: tuple[str | None, str | None], bye_recipient: str | None):
    winner, loser, next_bye, scoreline, fp = _resolve_node_outcome(bracket, sides, bye_recipient)
    record = TournamentMatchResultAuthority(
        match_id=node.node_id,
        draw_type=bracket.draw_type,
        round_number=node.round_number,
        bracket_position=node.round_sequence,
        winner_player_id=winner,
        loser_player_id=loser,
        scoreline=scoreline,
        result_fingerprint=fp,
    )
    return winner, next_bye, record


def _simulate_results_with_q_bye_losing_first_real_match(
    draw: TournamentDrawAuthority,
) -> tuple[str, tuple[TournamentMatchResultAuthority, ...]]:
    bye_recipient: str | None = None
    results: list[TournamentMatchResultAuthority] = []
    winners: dict[str, str] = {}
    q_winners: dict[str, str] = {}
    for bracket in (*draw.qualification_brackets, draw.main):
        slots = {s.slot_index: s for s in bracket.slots}
        for node in sorted(bracket.nodes, key=lambda n: (n.round_number, n.round_sequence)):
            sides = (
                _resolve_source(node.source_top, slots, winners, q_winners),
                _resolve_source(node.source_bottom, slots, winners, q_winners),
            )
            winner, bye_recipient, record = _play_single_node(bracket, node, sides, bye_recipient)
            winners[node.node_id] = winner
            results.append(record)
        if bracket.draw_type == "qualification":
            term = max(bracket.nodes, key=lambda n: (n.round_number, n.round_sequence))
            q_winners[bracket.section_id or "Q1"] = winners[term.node_id]
    assert bye_recipient is not None
    return bye_recipient, tuple(results)


def test_master_15_4_q_bye_does_not_unlock_higher_round_points_on_first_real_loss():
    """Master §15.4: a player advancing via Q-BYE who loses their first real Q match gets Q R1 points."""
    fx = _build_zero_backfill_fixture()
    _, _, rev = _build_q_bye_repair_and_revision(fx, cmd="cmd-pts")
    bye_recipient, match_results = _simulate_results_with_q_bye_losing_first_real_match(rev.successor_draw)
    result = assemble_knockout_tournament_result(
        run_id=rev.run_id,
        branch_id=rev.branch_id,
        week=RankingWeek(season_index=0, week=10),
        draw=rev.successor_draw,
        matches=match_results,
        native_feeder_plan_fingerprint="c" * 64,
    )
    point_table = {
        "champion": 100,
        "finalist": 60,
        "semifinal": 40,
        "quarterfinal": 20,
        "qualification_winner": 12,
        "qualification_final": 8,
        "qualification_semifinal": 4,
        "qualification_round": 2,
    }
    awards = build_knockout_player_point_awards(
        result=result,
        point_authority=FrozenPointAwardAuthority(
            ranking_status="ranked",
            point_distribution=point_table,
            point_distribution_source="saved_native_fax_draw.ranking_points.v1",
        ),
        seed=42,
    )
    by_player = {award.player_id: award for award in awards}
    assert by_player[bye_recipient].race_points_awarded == point_table["qualification_semifinal"]
    assert by_player[bye_recipient].point_stage == "qualification_semifinal"
