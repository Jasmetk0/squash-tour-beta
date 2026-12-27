"""Lifecycle, withdrawal, Lucky Loser, concurrent-week, and long-career audit tests for WC v2."""

from __future__ import annotations

from collections import defaultdict

import pytest

from beta_engine.application.fax_reference_v03_round_plan import (
    build_fax_v03_round_plan,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.entry_field import (
    TournamentEntryApplication,
    TournamentEntryFieldResolver,
)
from beta_engine.domain.tournaments.lucky_loser_authority import (
    TournamentLuckyLoserOrderAuthorityBuilder,
    TournamentLuckyLoserQualificationMatchEvidence,
)
from beta_engine.domain.tournaments.post_draw_wild_card_repair import (
    TournamentPostDrawWildCardRepairAuthorityBuilder,
)
from beta_engine.domain.tournaments.replacement_cutoff_authority import (
    TournamentPlayerReplacementCutoffAuthority,
)
from beta_engine.domain.tournaments.replacement_source_authority import (
    TournamentDrawStartEvidence,
    TournamentReplacementSourceAuthorityBuilder,
)
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import _complete
from beta_engine.experiment_gen2.native_fax_v03_season import (
    build_fax_v03_multi_season_portfolio_document,
    build_fax_v03_ordinary_portfolio_document,
    load_fax_v03_design,
)
from beta_engine.experiment_gen2.native_initial_wild_cards import (
    initial_qualification_wc_reserve_evidence,
    initial_qualification_wild_cards,
    initial_wild_cards,
)
from tests.support.wc_reserve_authority_support import (
    Q16DocumentOptions,
    build_analogous_q16_document,
    build_ranked_field_for_total,
    build_ranked_wc_field,
    load_fax_wc_spec,
)


def _open_main_cutoff(draw, player_id: str) -> TournamentPlayerReplacementCutoffAuthority:
    return TournamentPlayerReplacementCutoffAuthority(
        run_id=draw.run_id,
        branch_id=draw.branch_id,
        event_id=draw.event_id,
        player_id=player_id,
        status="replacement_open",
        played_matches=(),
    )


def _resolve_node_source(
    ref: str,
    slot_players: dict[int, str | None],
    node_winners: dict[str, str],
) -> str:
    if ref.startswith("slot:"):
        player = slot_players[int(ref.removeprefix("slot:"))]
        assert player is not None
        return player
    assert ref.startswith("winner:")
    return node_winners[ref.removeprefix("winner:")]


def _complete_qualification_matches(
    draw,
) -> tuple[TournamentLuckyLoserQualificationMatchEvidence, ...]:
    """Deterministically resolve all Q matches (top slot wins) to produce real LL candidates."""
    completed: list[TournamentLuckyLoserQualificationMatchEvidence] = []
    for bracket in draw.qualification_brackets:
        slot_players = {slot.slot_index: slot.player_id for slot in bracket.slots}
        node_winners: dict[str, str] = {}
        for node in sorted(bracket.nodes, key=lambda n: (n.round_number, n.round_sequence)):
            p_a = _resolve_node_source(node.source_top, slot_players, node_winners)
            p_b = _resolve_node_source(node.source_bottom, slot_players, node_winners)
            node_winners[node.node_id] = p_a
            completed.append(
                TournamentLuckyLoserQualificationMatchEvidence(
                    match_id=node.node_id,
                    section_id=bracket.section_id or "",
                    round_number=node.round_number,
                    winner_player_id=p_a,
                    loser_player_id=p_b,
                    result_fingerprint=canonical_hash(["q-match", node.node_id, p_a, p_b]),
                )
            )
    return tuple(completed)


def _build_q16_v2_draw(*, adjusted_q_pool: int, main_reserves: tuple[int, ...], q_reserves: tuple[int, ...]):
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    doc = build_analogous_q16_document(
        clock,
        Q16DocumentOptions(
            q_reserve_order=q_reserves,
            main_reserve_order=main_reserves,
            version="v2",
        ),
    )
    spec, = _read_edition_document(doc.entities, clock, doc.explicit_scope).editions
    ranking, field, players = build_ranked_wc_field(spec, adjusted_q_pool_size=adjusted_q_pool)
    main_wc = initial_wild_cards(spec, field, "cmd-draw-q16", eligible=set(players), owned=set(players))
    q_wc = initial_qualification_wild_cards(
        spec, field, "cmd-draw-q16", main_wc, eligible=set(players), owned=set(players),
    )
    draw_input = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking,
        field=field,
        field_sequence=1,
        command_id="cmd-draw-q16",
        draw_seed=spec.seed,
        main_seed_count=spec.shape.standard_main_seeds,
        qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v13",
        wild_card_authority=main_wc,
        qualification_wild_card_authority=q_wc,
    )
    draw = TournamentDrawAuthorityBuilder.build(draw_input=draw_input, command_id="cmd-draw-q16")
    return spec, ranking, field, main_wc, q_wc, draw_input, draw


def test_pre_draw_withdrawal_repair_across_v2_reserve_boundary():
    _, _, _, spec_v1 = load_fax_wc_spec(wc_field_position_version="v1")
    _, _, _, spec_v2 = load_fax_wc_spec(wc_field_position_version="v2")
    ranking, initial_field, players = build_ranked_wc_field(spec_v2, adjusted_q_pool_size=193)
    apps = tuple(
        TournamentEntryApplication(
            application_id=f"app-{i:04d}",
            run_id=initial_field.run_id,
            branch_id=initial_field.branch_id,
            event_id=spec_v2.edition_id,
            player_id=pid,
            entry_window="main",
            decision_slot_ordinal=1,
            nr_tie_break_token=f"nr-{i:04d}",
            eligible=True,
        )
        for i, pid in enumerate(players, start=1)
    )
    # 1 withdrawal drops adjusted Q pool from 193 -> 192 (0 reserves left).
    repaired_192 = TournamentEntryFieldResolver.repair_pre_draw(
        authority=ranking,
        applications=apps,
        previous=initial_field,
        withdrawn_player_ids=(players[-1],),
    )
    # Use initial mode wrapper over the exact remaining applicants to evaluate WC resolution.
    remaining_192 = TournamentEntryFieldResolver.build_initial(
        authority=ranking,
        applications=tuple(a for a in apps if a.player_id not in repaired_192.withdrawn_player_ids),
        capacity=initial_field.capacity,
    )
    main_v2 = initial_wild_cards(spec_v2, remaining_192, "cmd-pre-w")
    q_v2 = initial_qualification_wild_cards(spec_v2, remaining_192, "cmd-pre-w", main_v2)
    assert q_v2.reserve_player_ids == ()
    assert len(q_v2.qualification_player_ids) == 192

    main_v1 = initial_wild_cards(spec_v1, remaining_192, "cmd-pre-w")
    with pytest.raises(ValueError, match="outside the actual frozen field"):
        initial_qualification_wild_cards(spec_v1, remaining_192, "cmd-pre-w", main_v1)

    # A second withdrawal drops adjusted Q pool to 191 -> even v2 must fail closed.
    remaining_191 = TournamentEntryFieldResolver.build_initial(
        authority=ranking,
        applications=tuple(a for a in apps if a.player_id not in {players[-1], players[-2]}),
        capacity=initial_field.capacity,
    )
    with pytest.raises(ValueError, match="cannot fill the whole initial Draw"):
        initial_wild_cards(spec_v2, remaining_191, "cmd-pre-w2")


def test_v2_pre_q_withdrawal_rwc_then_q_promotion_on_exhaustion():
    # Adjusted Q pool = 16 -> total 36 entrants (0 below-cut players), 1 Main RWC inside Q (pos 21).
    _, _, _, main_wc, q_wc, draw_input, draw = _build_q16_v2_draw(
        adjusted_q_pool=16,
        main_reserves=(21, 50),  # only pos 21 materializes; pos 50 exceeds pool 36
        q_reserves=(17, 18, 19, 20),  # 0 Q reserves materialize on pool 16
    )
    assert len(main_wc.reserve_wild_card_player_ids) == 1
    assert q_wc.reserve_player_ids == ()

    wc_holder = main_wc.active_wild_card_player_ids[0]
    only_rwc = main_wc.reserve_wild_card_player_ids[0]
    cutoff = _open_main_cutoff(draw, wc_holder)

    # 1) Pre-Q withdrawal with 1 available RWC -> uses that exact RWC.
    src_rwc = TournamentReplacementSourceAuthorityBuilder.build(
        predecessor=draw,
        predecessor_draw_input=draw_input,
        withdrawn_player_id=wc_holder,
        replacement_cutoff_authority=cutoff,
        qualification_start_evidence=None,
        main_start_evidence=None,
        base_wild_card_authority=main_wc,
        lucky_loser_order_authority=None,
        external_reserve_player_ids=(),
    )
    assert src_rwc.source == "reserve_wild_card"
    assert src_rwc.selected_player_id == only_rwc

    # 2) Pre-Q withdrawal when that sole RWC is unavailable (exhausted) -> ordinary Q promotion.
    src_q_promo = TournamentReplacementSourceAuthorityBuilder.build(
        predecessor=draw,
        predecessor_draw_input=draw_input,
        withdrawn_player_id=wc_holder,
        replacement_cutoff_authority=cutoff,
        qualification_start_evidence=None,
        main_start_evidence=None,
        base_wild_card_authority=main_wc,
        lucky_loser_order_authority=None,
        external_reserve_player_ids=(),
        unavailable_player_ids=(only_rwc,),
    )
    assert src_q_promo.source == "qualification_promotion"
    assert src_q_promo.selected_player_id in draw_input.qualification_player_ids


def test_v2_post_q_lucky_loser_and_bye_fallback_on_exhaustion():
    _, ranking, _, main_wc, _, draw_input, draw = _build_q16_v2_draw(
        adjusted_q_pool=16,
        main_reserves=(21, 50),
        q_reserves=(17, 18, 19, 20),
    )
    wc_holder = main_wc.active_wild_card_player_ids[0]
    only_rwc = main_wc.reserve_wild_card_player_ids[0]
    cutoff = _open_main_cutoff(draw, wc_holder)

    # 3) Post-Q withdrawal with real completed Q matches & Lucky Loser order when RWC is exhausted.
    q_matches = _complete_qualification_matches(draw)
    ll_order = TournamentLuckyLoserOrderAuthorityBuilder.build(
        draw=draw,
        tournament_ranking_authority=ranking,
        completed_qualification_matches=q_matches,
    )
    assert len(ll_order.candidates) == 12
    assert ll_order.candidates[0].qualification_round_reached == 2
    q_start = TournamentDrawStartEvidence(
        match_id=q_matches[0].match_id,
        result_fingerprint=q_matches[0].result_fingerprint,
    )
    src_ll = TournamentReplacementSourceAuthorityBuilder.build(
        predecessor=draw,
        predecessor_draw_input=draw_input,
        withdrawn_player_id=wc_holder,
        replacement_cutoff_authority=cutoff,
        qualification_start_evidence=q_start,
        main_start_evidence=None,
        base_wild_card_authority=main_wc,
        lucky_loser_order_authority=ll_order,
        external_reserve_player_ids=(),
        unavailable_player_ids=(only_rwc,),
    )
    assert src_ll.source == "lucky_loser"
    assert src_ll.selected_player_id == ll_order.candidates[0].player_id

    # 4) Exhausting RWC + all LL candidates + 0 external reserves before Main start -> clean BYE.
    all_ll_ids = tuple(c.player_id for c in ll_order.candidates)
    src_bye = TournamentReplacementSourceAuthorityBuilder.build(
        predecessor=draw,
        predecessor_draw_input=draw_input,
        withdrawn_player_id=wc_holder,
        replacement_cutoff_authority=cutoff,
        qualification_start_evidence=q_start,
        main_start_evidence=None,
        base_wild_card_authority=main_wc,
        lucky_loser_order_authority=ll_order,
        external_reserve_player_ids=(),
        unavailable_player_ids=(only_rwc, *all_ll_ids),
    )
    assert src_bye.source == "bye"


def test_v2_post_draw_rwc_repair_v13_and_zero_backfill_q_bye():
    spec, ranking, field, main_wc, q_wc, draw_input, draw = _build_q16_v2_draw(
        adjusted_q_pool=16,
        main_reserves=(21, 50),
        q_reserves=(17, 18, 19, 20),
    )
    wc_holder = main_wc.active_wild_card_player_ids[0]
    cutoff = _open_main_cutoff(draw, wc_holder)

    # 5a) v13 post-draw RWC repair rejects missing Q-WC authority, and succeeds with matching Q-WC -> v4 Q-BYE.
    with pytest.raises(ValueError, match="matching Qualification WC authority"):
        TournamentPostDrawWildCardRepairAuthorityBuilder.build(
            predecessor=draw,
            predecessor_draw_input=draw_input,
            base_wild_card_authority=main_wc,
            command_id="cmd-rwc-repair-v13-missing-qwc",
            withdrawn_player_id=wc_holder,
            unavailable_player_ids=(),
            replacement_cutoff_authority=cutoff,
        )
    repair_v13 = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=draw,
        predecessor_draw_input=draw_input,
        base_wild_card_authority=main_wc,
        command_id="cmd-rwc-repair-v13",
        withdrawn_player_id=wc_holder,
        unavailable_player_ids=(),
        replacement_cutoff_authority=cutoff,
        qualification_wild_card_authority=q_wc,
    )
    assert repair_v13.schema_version == "tournament_post_draw_wild_card_repair.v4"
    assert repair_v13.qualification_backfill_player_id is None

    # 5b) On v3 Main-WC draw with 0 below-cut players, Q-RWC promotion emits approved v4 Q-BYE.
    draw_input_v3 = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking,
        field=field,
        field_sequence=1,
        command_id="cmd-draw-v3",
        draw_seed=spec.seed,
        main_seed_count=spec.shape.standard_main_seeds,
        qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v3",
        wild_card_authority=main_wc,
    )
    draw_v3 = TournamentDrawAuthorityBuilder.build(draw_input=draw_input_v3, command_id="cmd-draw-v3")
    repair_v3 = TournamentPostDrawWildCardRepairAuthorityBuilder.build(
        predecessor=draw_v3,
        predecessor_draw_input=draw_input_v3,
        base_wild_card_authority=main_wc,
        command_id="cmd-rwc-repair-v3",
        withdrawn_player_id=wc_holder,
        unavailable_player_ids=(),
        replacement_cutoff_authority=_open_main_cutoff(draw_v3, wc_holder),
    )
    assert repair_v3.schema_version == "tournament_post_draw_wild_card_repair.v4"
    assert repair_v3.qualification_backfill_player_id is None


def test_multi_season_population_decline_under_v2_tracks_reserves_cleanly():
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=2030, season_count=5)
    doc = build_fax_v03_multi_season_portfolio_document(
        design, clock, first_season_index=1, season_count=3, wc_field_position_version="v2",
    )
    pilot = _read_edition_document(doc.entities, clock, doc.explicit_scope)
    wc_specs = sorted(
        (e for e in pilot.editions if e.edition_id.endswith("XWC")),
        key=lambda e: e.week.season_index,
    )
    assert len(wc_specs) == 3

    # Simulate declining late-career adjusted Q pool across 3 consecutive seasons.
    for spec, pool_size, expected_reserves in zip(wc_specs, (225, 205, 192), (32, 13, 0), strict=True):
        _, field, players = build_ranked_wc_field(spec, adjusted_q_pool_size=pool_size)
        main = initial_wild_cards(spec, field, f"cmd-s{spec.week.season_index}")
        q_wc = initial_qualification_wild_cards(spec, field, f"cmd-s{spec.week.season_index}", main)
        ev = initial_qualification_wc_reserve_evidence(spec, field, main, q_wc)
        assert ev is not None
        assert len(q_wc.qualification_player_ids) == 192
        assert len(q_wc.reserve_player_ids) == expected_reserves
        assert ev.shortfall_count == 32 - expected_reserves
        assert q_wc.reserve_player_ids == players[296 : 296 + expected_reserves]


def test_long_career_audit_w47_overlap_demand():
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=2030, season_count=3)
    rp = build_fax_v03_round_plan(design=design, calendar=clock, target_season_index=1)
    by_week: dict[int, list[dict]] = defaultdict(list)
    rounds_by_id = {row.event_id: row for row in rp.ordinary}
    for row in design["editions"]:
        sched = rounds_by_id[f"FAX-V03-{row['id']}"].schedule
        for week_no in {r.week.week for r in (*sched.qualification, *sched.main)}:
            by_week[week_no].append(row)
    assert {row["id"] for row in by_week[47]} == {"P06", "WC"}
    w47_draw_demand = sum(
        row["main_direct_slots"] + row["main_wild_cards"] + row["qualification_draw_size"]
        for row in by_week[47]
    )
    assert w47_draw_demand == 384  # P06 (88) + WC (296); v1 needs 416 with static 32 reserves!


def test_long_career_audit_bronze_main_wc_symmetry():
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=2030, season_count=3)
    doc_v1 = build_fax_v03_ordinary_portfolio_document(design, clock, wc_field_position_version="v1")
    doc_v2 = build_fax_v03_ordinary_portfolio_document(design, clock, wc_field_position_version="v2")
    editions_v1 = _read_edition_document(doc_v1.entities, clock, doc_v1.explicit_scope).editions
    editions_v2 = _read_edition_document(doc_v2.entities, clock, doc_v2.explicit_scope).editions
    bronze_v1 = next(
        e for e in editions_v1 if e.shape.main_entrants == 24 and e.shape.qualification_entrants == 16
    )
    bronze_v2 = next(e for e in editions_v2 if e.edition_id == bronze_v1.edition_id)
    _, bronze_field_36, _ = build_ranked_field_for_total(bronze_v1, total_players=36)
    with pytest.raises(ValueError, match="outside the actual frozen field"):
        initial_wild_cards(bronze_v1, bronze_field_36, "cmd-b-v1")
    b_main_v2 = initial_wild_cards(bronze_v2, bronze_field_36, "cmd-b-v2")
    b_q_v2 = initial_qualification_wild_cards(bronze_v2, bronze_field_36, "cmd-b-v2", b_main_v2)
    assert len(b_main_v2.reserve_wild_card_player_ids) == 16
    assert len(b_q_v2.reserve_player_ids) == 0


def test_long_career_audit_complete_cliff_and_season_50_cap():
    design = load_fax_v03_design()

    # Audit Finding 3: _complete(spec, field) vs Main WC promotion cliff (288..295 on FAX WC).
    _, _, _, wc_v2 = load_fax_wc_spec(wc_field_position_version="v2")
    _, field_287, _ = build_ranked_field_for_total(wc_v2, total_players=287)
    _, field_288, _ = build_ranked_field_for_total(wc_v2, total_players=288)
    _, field_295, _ = build_ranked_field_for_total(wc_v2, total_players=295)
    assert not _complete(wc_v2, field_287)  # graceful insufficient_applications
    assert _complete(wc_v2, field_288)  # passes _complete, then crashes in initial_wild_cards!
    assert _complete(wc_v2, field_295)
    with pytest.raises(ValueError, match="cannot fill the whole initial Draw"):
        initial_wild_cards(wc_v2, field_288, "cmd-cliff-288")
    with pytest.raises(ValueError, match="cannot fill the whole initial Draw"):
        initial_wild_cards(wc_v2, field_295, "cmd-cliff-295")

    # Audit Finding 4: Multi-season FAX builder caps season indices at 1..49 (blocks 50-season target).
    clock_51 = RunCalendar.fax_default(start_year=2030, season_count=51)
    with pytest.raises(ValueError, match="indices 1..49"):
        build_fax_v03_multi_season_portfolio_document(
            design, clock_51, first_season_index=1, season_count=50,
        )
