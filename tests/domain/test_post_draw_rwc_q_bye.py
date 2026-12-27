"""Domain regression suite for Phase III approved post-draw RWC Q-BYE rules."""
from __future__ import annotations

import json

import pytest

from beta_engine.application.canonical_tournament_points import (
    build_knockout_player_point_awards,
)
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
)
from tests.support.v13_draw_repair_support import (
    V13ScenarioSpec,
    build_v13_domain_fixture,
    open_cutoff,
)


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


@pytest.mark.parametrize(
    ("q_window", "repair_seed", "expected_actions"),
    [
        pytest.param(1, 555, {"full_redraw"}, id="q-full-redraw"),
        pytest.param(2, None, {"seed_cascade", "direct_slot_fill"}, id="q-seed-cascade"),
        pytest.param(3, None, {"frozen_rwc_q_bye"}, id="q-draw-frozen"),
    ],
)
@pytest.mark.parametrize(
    ("rwc_candidate", "label"),
    [
        pytest.param("P07", "seeded-q-rwc", id="seeded-q-player"),
        pytest.param("P12", "unseeded-q-rwc", id="unseeded-q-player"),
    ],
)
def test_q_rwc_zero_backfill_places_q_bye_across_all_three_q_phases_v13(
    q_window: int,
    repair_seed: int | None,
    expected_actions: set[str],
    rwc_candidate: str,
    label: str,
):
    """Exact 14-player Q-WC fixture (0 below-cut reserves) resolves Q-BYE cleanly in all 3 phases."""
    fx = build_v13_domain_fixture(
        V13ScenarioSpec(
            player_count=14,
            main_wcs=("P05", "P06"),
            main_rwcs=(rwc_candidate,),
            q_wcs=("P13", "P14"),
            q_rwcs=(),
        )
    )
    assert fx.q_wc.below_cut_player_ids == ()
    repair = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=fx.draw,
        predecessor_draw_input=fx.draw_input,
        base_wild_card_authority=fx.main_wc,
        command_id=f"cmd-qbye-{label}-w{q_window}",
        withdrawn_player_id="P05",
        unavailable_player_ids=(),
        replacement_cutoff_authority=open_cutoff(fx.draw, "P05"),
        qualification_wild_card_authority=fx.q_wc,
    )
    assert repair.schema_version == "tournament_post_draw_wild_card_repair.v4"
    assert repair.replacement_source == "qualification"
    assert repair.replacement_player_id == rwc_candidate
    assert repair.qualification_backfill_player_id is None

    succ_input = TournamentDrawInputAuthorityBuilder.build_post_draw_wild_card_repair(
        previous=fx.draw_input,
        command_id=f"cmd-qbye-{label}-w{q_window}",
        withdrawn_player_id=repair.withdrawn_player_id,
        replacement_player_id=repair.replacement_player_id,
        repair_authority_fingerprint=repair.fingerprint,
        qualification_replacement_player_id=repair.replacement_player_id,
        qualification_backfill_player_id=None,
        main_vacated_seed_number=repair.vacated_main_seed_number,
        qualification_vacated_seed_number=repair.vacated_qualification_seed_number,
        qualification_full_redraw_reseed=(q_window == 1),
    )
    assert succ_input.schema_version == Q_WC_REPAIR_DRAW_INPUT_SCHEMA
    assert len(succ_input.qualification_player_ids) == 7
    assert rwc_candidate in succ_input.wild_card_player_ids
    assert rwc_candidate not in succ_input.qualification_player_ids

    revision = TournamentDrawRevisionBuilder.build_frozen_wild_card_repair(
        predecessor=fx.draw,
        successor_field=fx.field,
        successor_draw_input=succ_input,
        process_authority=fx.process,
        main_process_window_ordinal=3,
        qualification_process_window_ordinal=q_window,
        repair_draw_seed=repair_seed,
        sequence=1,
        command_id=f"cmd-qbye-{label}-w{q_window}",
        wild_card_repair_authority=repair,
    )
    assert revision.qualification_repair_action in expected_actions
    assert len(_q_players(revision.successor_draw)) == 7
    assert rwc_candidate not in _q_players(revision.successor_draw)
    byes = _q_bye_slots(revision.successor_draw)
    assert len(byes) == 1
    if q_window == 3:
        # Master §15.4: frozen late BYE remains in the exact vacated physical Q slot.
        assert byes == [(repair.qualification_section_id, repair.qualification_physical_slot_index)]


def test_q_rwc_zero_backfill_q_bye_is_deterministic_and_preserves_v1_v2_v3_and_non_collision():
    """Verify determinism, v1..v3 immutability with backfill, and zero collision with ATP v14."""
    assert Q_WC_REPAIR_DRAW_INPUT_SCHEMA == "tournament_draw_input_authority.q_wc_repair.v1"
    assert "v14" not in Q_WC_REPAIR_DRAW_INPUT_SCHEMA

    fx_zero = build_v13_domain_fixture(
        V13ScenarioSpec(
            player_count=14, main_wcs=("P05", "P06"), main_rwcs=("P07",), q_wcs=("P13", "P14"), q_rwcs=()
        )
    )
    r1 = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=fx_zero.draw,
        predecessor_draw_input=fx_zero.draw_input,
        base_wild_card_authority=fx_zero.main_wc,
        command_id="cmd-det",
        withdrawn_player_id="P05",
        unavailable_player_ids=(),
        replacement_cutoff_authority=open_cutoff(fx_zero.draw, "P05"),
        qualification_wild_card_authority=fx_zero.q_wc,
    )
    r2 = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=fx_zero.draw,
        predecessor_draw_input=fx_zero.draw_input,
        base_wild_card_authority=fx_zero.main_wc,
        command_id="cmd-det",
        withdrawn_player_id="P05",
        unavailable_player_ids=(),
        replacement_cutoff_authority=open_cutoff(fx_zero.draw, "P05"),
        qualification_wild_card_authority=fx_zero.q_wc,
    )
    assert r1 == r2 and r1.fingerprint == r2.fingerprint

    # Historical backfill path keeps v2/v3 schema untouched.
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
    fx = build_v13_domain_fixture(
        V13ScenarioSpec(
            player_count=14, main_wcs=("P05", "P06"), main_rwcs=("P07",), q_wcs=("P13", "P14"), q_rwcs=()
        )
    )
    repair = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=fx.draw,
        predecessor_draw_input=fx.draw_input,
        base_wild_card_authority=fx.main_wc,
        command_id="cmd-tamper",
        withdrawn_player_id="P05",
        unavailable_player_ids=(),
        replacement_cutoff_authority=open_cutoff(fx.draw, "P05"),
        qualification_wild_card_authority=fx.q_wc,
    )
    raw = repair.model_dump(mode="json")
    with pytest.raises(ValueError, match="exhausted below-cut backfill"):
        TournamentPostDrawWildCardRepairAuthority.model_validate_json(
            json.dumps({**raw, "replacement_source": "external_reserve"})
        )
    with pytest.raises(ValueError, match="exhausted below-cut backfill"):
        TournamentPostDrawWildCardRepairAuthority.model_validate_json(
            json.dumps({**raw, "qualification_backfill_player_id": "P99", "qualification_backfill_ordinal": 1})
        )

    succ_input = TournamentDrawInputAuthorityBuilder.build_post_draw_wild_card_repair(
        previous=fx.draw_input,
        command_id="cmd-tamper",
        withdrawn_player_id="P05",
        replacement_player_id="P07",
        repair_authority_fingerprint=repair.fingerprint,
        qualification_replacement_player_id="P07",
        qualification_backfill_player_id=None,
        main_vacated_seed_number=repair.vacated_main_seed_number,
        qualification_vacated_seed_number=repair.vacated_qualification_seed_number,
        qualification_full_redraw_reseed=False,
    )
    rev = TournamentDrawRevisionBuilder.build_frozen_wild_card_repair(
        predecessor=fx.draw,
        successor_field=fx.field,
        successor_draw_input=succ_input,
        process_authority=fx.process,
        main_process_window_ordinal=3,
        qualification_process_window_ordinal=3,
        repair_draw_seed=None,
        sequence=1,
        command_id="cmd-tamper",
        wild_card_repair_authority=repair,
    )
    rev_raw = rev.model_dump(mode="json")
    with pytest.raises(ValueError, match="exact Q backfill/BYE action"):
        TournamentDrawRevision.model_validate_json(
            json.dumps({**rev_raw, "qualification_repair_action": "frozen_rwc_q_backfill"})
        )


def _resolve_node_sides(node, slots, winners, q_terminal_winners) -> list[str | None]:
    sides: list[str | None] = []
    for src in (node.source_top, node.source_bottom):
        if src.startswith("slot:"):
            slot = slots[int(src.removeprefix("slot:"))]
            if slot.entrant_kind == "bye":
                sides.append(None)
            elif slot.entrant_kind == "qualifier_placeholder":
                sides.append(q_terminal_winners[slot.placeholder_id])
            else:
                sides.append(slot.player_id)
        else:
            sides.append(winners[src.removeprefix("winner:")])
    return sides


def _simulate_results_with_q_bye_losing_first_real_match(
    draw: TournamentDrawAuthority,
) -> tuple[str, tuple[TournamentMatchResultAuthority, ...]]:
    bye_recipient: str | None = None
    results: list[TournamentMatchResultAuthority] = []
    winners: dict[str, str] = {}
    q_terminal_winners: dict[str, str] = {}
    for bracket in (*draw.qualification_brackets, draw.main):
        slots = {s.slot_index: s for s in bracket.slots}
        for node in sorted(bracket.nodes, key=lambda n: (n.round_number, n.round_sequence)):
            a, b = _resolve_node_sides(node, slots, winners, q_terminal_winners)
            if a is None or b is None:
                winner = b if a is None else a
                assert winner is not None
                if bracket.draw_type == "qualification":
                    bye_recipient = winner
                loser, scoreline, fp = None, "BYE", "a" * 64
            else:
                winner, loser = (b, a) if a == bye_recipient else (a, b)
                scoreline, fp = "11-5 11-5 11-5", "b" * 64
            winners[node.node_id] = winner
            results.append(
                TournamentMatchResultAuthority(
                    match_id=node.node_id,
                    draw_type=bracket.draw_type,
                    round_number=node.round_number,
                    bracket_position=node.round_sequence,
                    winner_player_id=winner,
                    loser_player_id=loser,
                    scoreline=scoreline,
                    result_fingerprint=fp,
                )
            )
        if bracket.draw_type == "qualification":
            term = max(bracket.nodes, key=lambda n: (n.round_number, n.round_sequence))
            q_terminal_winners[bracket.section_id or "Q1"] = winners[term.node_id]
    assert bye_recipient is not None
    return bye_recipient, tuple(results)


def test_master_15_4_q_bye_does_not_unlock_higher_round_points_on_first_real_loss():
    """Master §15.4: a player advancing via Q-BYE who loses their first real Q match gets Q R1 points."""
    from beta_engine.application.season_point_awards_service import (
        FrozenPointAwardAuthority,
    )
    from beta_engine.domain.rankings.official import RankingWeek
    from beta_engine.domain.tournaments.result_authority import (
        assemble_knockout_tournament_result,
    )

    fx = build_v13_domain_fixture(
        V13ScenarioSpec(
            player_count=14, main_wcs=("P05", "P06"), main_rwcs=("P07",), q_wcs=("P13", "P14"), q_rwcs=()
        )
    )
    repair = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=fx.draw,
        predecessor_draw_input=fx.draw_input,
        base_wild_card_authority=fx.main_wc,
        command_id="cmd-pts",
        withdrawn_player_id="P05",
        unavailable_player_ids=(),
        replacement_cutoff_authority=open_cutoff(fx.draw, "P05"),
        qualification_wild_card_authority=fx.q_wc,
    )
    succ_input = TournamentDrawInputAuthorityBuilder.build_post_draw_wild_card_repair(
        previous=fx.draw_input,
        command_id="cmd-pts",
        withdrawn_player_id="P05",
        replacement_player_id="P07",
        repair_authority_fingerprint=repair.fingerprint,
        qualification_replacement_player_id="P07",
        qualification_backfill_player_id=None,
        main_vacated_seed_number=repair.vacated_main_seed_number,
        qualification_vacated_seed_number=repair.vacated_qualification_seed_number,
        qualification_full_redraw_reseed=False,
    )
    rev = TournamentDrawRevisionBuilder.build_frozen_wild_card_repair(
        predecessor=fx.draw,
        successor_field=fx.field,
        successor_draw_input=succ_input,
        process_authority=fx.process,
        main_process_window_ordinal=3,
        qualification_process_window_ordinal=3,
        repair_draw_seed=None,
        sequence=1,
        command_id="cmd-pts",
        wild_card_repair_authority=repair,
    )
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
    # A 4-player Q section has R1=qualification_semifinal and R2=qualification_final.
    # Advancing past R1 via Q-BYE and losing the first real match (Q final) must NOT unlock qualification_final points!
    assert by_player[bye_recipient].race_points_awarded == point_table["qualification_semifinal"]
    assert by_player[bye_recipient].point_stage == "qualification_semifinal"
