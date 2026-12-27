"""Domain regression tests for tournament_draw_input_authority.v13 -> q_wc_repair.v1 draw repair."""

from __future__ import annotations

import pytest

from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority,
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.draw_revision_authority import (
    TournamentDrawRevisionBuilder,
)
from beta_engine.domain.tournaments.post_draw_wild_card_repair import (
    TournamentPostDrawWildCardRepairAuthorityBuilder,
)
from tests.support.v13_draw_repair_support import (
    V13ScenarioSpec,
    build_v13_domain_fixture,
    open_cutoff,
)


def _q_wc_slot_players(draw) -> set[str]:
    return {
        slot.player_id
        for bracket in draw.qualification_brackets
        for slot in bracket.slots
        if slot.player_id is not None and slot.entry_status == "wild_card"
    }


def _q_all_players(draw) -> set[str]:
    return {
        slot.player_id
        for bracket in draw.qualification_brackets
        for slot in bracket.slots
        if slot.player_id is not None
    }


@pytest.mark.parametrize(
    ("q_window", "repair_seed", "expected_action"),
    [
        (1, 9001, "full_redraw"),
        (2, None, "seed_cascade"),
        (3, None, "frozen_rwc_q_backfill"),
    ],
)
def test_v13_q_wc_holder_promoted_via_rwc_uses_q_wc_below_cut_pool_across_q_phases(
    q_window: int, repair_seed: int | None, expected_action: str
):
    # P15 is both a Q-WC and Main RWC; P13 & P14 were displaced from direct Q into q_wc.below_cut_player_ids.
    fx = build_v13_domain_fixture(
        V13ScenarioSpec(main_rwcs=("P15",), q_wcs=("P15", "P16"), q_rwcs=("P18",))
    )
    assert fx.q_wc.below_cut_player_ids == ("P13", "P14", "P17", "P18")
    assert _q_wc_slot_players(fx.draw) == {"P15", "P16"}

    repair = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=fx.draw,
        predecessor_draw_input=fx.draw_input,
        base_wild_card_authority=fx.main_wc,
        command_id="cmd-rwc-qwc",
        withdrawn_player_id="P05",
        unavailable_player_ids=(),
        replacement_cutoff_authority=open_cutoff(fx.draw, "P05"),
        qualification_wild_card_authority=fx.q_wc,
    )
    assert repair.replacement_player_id == "P15"
    assert repair.replacement_source == "qualification"
    # Displaced higher-ranked ordinary player P13 is chosen from q_wc.below_cut_player_ids (NOT skipped!).
    assert repair.qualification_backfill_player_id == "P13"
    assert repair.qualification_backfill_ordinal == 1

    successor_input = TournamentDrawInputAuthorityBuilder.build_post_draw_wild_card_repair(
        previous=fx.draw_input,
        command_id="cmd-rwc-qwc",
        withdrawn_player_id="P05",
        replacement_player_id="P15",
        repair_authority_fingerprint=repair.fingerprint,
        qualification_replacement_player_id="P15",
        qualification_backfill_player_id="P13",
        main_vacated_seed_number=repair.vacated_main_seed_number,
        qualification_vacated_seed_number=repair.vacated_qualification_seed_number,
        qualification_full_redraw_reseed=(q_window == 1),
    )
    assert successor_input.schema_version == "tournament_draw_input_authority.q_wc_repair.v1"
    relabelled = successor_input.model_copy(update={"schema_version": "tournament_draw_input_authority.v14"})
    with pytest.raises(ValueError, match="Q_SEED_RULE_REQUIRED"):
        TournamentDrawInputAuthority.model_validate_json(relabelled.model_dump_json())
    assert successor_input.qualification_wild_card_authority_fingerprint == fx.q_wc.fingerprint
    assert successor_input.qualification_wild_card_slot_count == 2
    assert successor_input.qualification_wild_card_player_ids == ("P16",)
    assert TournamentDrawInputAuthority.model_validate_json(successor_input.model_dump_json()) == successor_input

    revision = TournamentDrawRevisionBuilder.build_frozen_wild_card_repair(
        predecessor=fx.draw,
        successor_field=fx.field,
        successor_draw_input=successor_input,
        process_authority=fx.process,
        main_process_window_ordinal=3,
        qualification_process_window_ordinal=q_window,
        repair_draw_seed=repair_seed,
        sequence=1,
        command_id="cmd-rwc-qwc",
        wild_card_repair_authority=repair,
    )
    assert revision.qualification_repair_action in {expected_action, "direct_slot_fill"}
    assert "P15" not in _q_all_players(revision.successor_draw)
    assert "P13" in _q_all_players(revision.successor_draw)
    # Surviving Q-WC P16 preserves entry_status="wild_card", while ordinary backfill P13 is NOT a Q-WC.
    assert _q_wc_slot_players(revision.successor_draw) == {"P16"}

    _assert_predecessor_run_scope(fx.draw, revision)


def _assert_predecessor_run_scope(draw, revision):
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.native_post_draw_repair_verify import (
        _ChainContext,
        _verify_single_revision,
    )

    scope = _ChainContext(
        schema="native_entry_portfolio_post_draw_repair.v1",
        run_id=draw.run_id,
        edition_id=draw.event_id,
        portfolio_fp="a" * 64,
        field=revision.successor_field,
    )
    raw = revision.model_dump(mode="json")
    assert _verify_single_revision(raw, scope, draw) == revision
    foreign = SimpleNamespace(run_id="foreign-run", branch_id=draw.branch_id, fingerprint=draw.fingerprint)
    with pytest.raises(ValueError, match="breaks predecessor/field lineage"):
        _verify_single_revision(raw, scope, foreign)


def test_v13_zero_below_cut_q_rwc_promotion_emits_approved_v4_q_bye():
    # Exact 14-player pool: 4 DM + 2 Main WC + 8 Q = 0 below-cut players.
    fx = build_v13_domain_fixture(
        V13ScenarioSpec(
            player_count=14,
            main_wcs=("P05", "P06"),
            main_rwcs=("P07",),
            q_wcs=("P13", "P14"),
            q_rwcs=(),
        )
    )
    assert fx.q_wc.below_cut_player_ids == ()
    repair = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=fx.draw,
        predecessor_draw_input=fx.draw_input,
        base_wild_card_authority=fx.main_wc,
        command_id="cmd-rwc-zero-backfill",
        withdrawn_player_id="P05",
        unavailable_player_ids=(),
        replacement_cutoff_authority=open_cutoff(fx.draw, "P05"),
        qualification_wild_card_authority=fx.q_wc,
    )
    assert repair.schema_version == "tournament_post_draw_wild_card_repair.v4"
    assert repair.replacement_source == "qualification"
    assert repair.replacement_player_id == "P07"
    assert repair.qualification_backfill_player_id is None
    assert repair.qualification_backfill_ordinal is None


def test_q_wc_repair_rejects_missing_lineage_or_missing_q_wc_authority():
    import json

    fx = build_v13_domain_fixture()
    with pytest.raises(ValueError, match="post-draw repair lineage"):
        TournamentDrawInputAuthority.model_validate_json(
            json.dumps(
                {**fx.draw_input.model_dump(mode="json"), "schema_version": "tournament_draw_input_authority.q_wc_repair.v1"}
            )
        )
    with pytest.raises(ValueError, match="matching Qualification WC authority"):
        TournamentPostDrawWildCardRepairAuthorityBuilder.build(
            predecessor=fx.draw,
            predecessor_draw_input=fx.draw_input,
            base_wild_card_authority=fx.main_wc,
            command_id="cmd-missing-qwc",
            withdrawn_player_id="P05",
            unavailable_player_ids=(),
            replacement_cutoff_authority=open_cutoff(fx.draw, "P05"),
            qualification_wild_card_authority=None,
        )


def test_v3_non_q_wc_repair_rejects_q_wc_and_preserves_v4_schema():
    fx = build_v13_domain_fixture()
    v3_input = TournamentDrawInputAuthorityBuilder.build(
        authority=fx.ranking,
        field=fx.field,
        field_sequence=1,
        command_id="cmd-v3",
        draw_seed=424242,
        main_seed_count=None,
        qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v3",
        wild_card_authority=fx.main_wc,
    )
    v3_draw = TournamentDrawAuthorityBuilder.build(draw_input=v3_input, command_id="cmd-v3")
    with pytest.raises(ValueError, match="cannot carry Qualification WC authority"):
        TournamentPostDrawWildCardRepairAuthorityBuilder.build(
            predecessor=v3_draw,
            predecessor_draw_input=v3_input,
            base_wild_card_authority=fx.main_wc,
            command_id="cmd-v3-bad",
            withdrawn_player_id="P05",
            unavailable_player_ids=(),
            replacement_cutoff_authority=open_cutoff(v3_draw, "P05"),
            qualification_wild_card_authority=fx.q_wc,
        )
    v3_repair = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=v3_draw,
        predecessor_draw_input=v3_input,
        base_wild_card_authority=fx.main_wc,
        command_id="cmd-v3-ok",
        withdrawn_player_id="P05",
        unavailable_player_ids=(),
        replacement_cutoff_authority=open_cutoff(v3_draw, "P05"),
    )
    v4_input = TournamentDrawInputAuthorityBuilder.build_post_draw_wild_card_repair(
        previous=v3_input,
        command_id="cmd-v3-ok",
        withdrawn_player_id="P05",
        replacement_player_id=v3_repair.replacement_player_id,
        repair_authority_fingerprint=v3_repair.fingerprint,
        main_vacated_seed_number=v3_repair.vacated_main_seed_number,
    )
    assert v4_input.schema_version == "tournament_draw_input_authority.v4"
    assert v4_input.qualification_wild_card_authority_fingerprint is None
