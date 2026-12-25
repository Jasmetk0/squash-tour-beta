"""Issue #2454: FAX v0.3 W46 WC Q192 reserve-boundary reproduction and SQLite checks.

Verifies current production behavior without altering sporting rules or runtime code:
1. Reference FAX v0.3 JSON + builder geometry for W46 WC (Main 128, Q 192, 24 qualifiers)
   and how promoting 8 Main WCs shifts the available Q/below-cut pool.
2. Parametrized boundary checks over post-Main-WC adjusted Q pool sizes
   191, 192, 193, 223, 224, and 225, plus duplicate and invalid-position negative controls.
3. Explicitly authored shorter reserve lists in the input vs no silent clipping of a frozen list.
4. Real Gen II HTTP/SQLite check on a smaller analogous Q16 tournament proving a rejected
   Q WC reserve check mutates neither Saved HEAD/root, Working Draft, nor prior history across
   cold reopen, while an explicitly authored shorter reserve list saves and reopens cleanly.
"""

from __future__ import annotations

import pytest
from pydantic import ValidationError

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryField
from beta_engine.domain.tournaments.fax_reference_bracket_topology import (
    build_configured_qmain_topology,
)
from beta_engine.domain.tournaments.qualification_wild_card_authority import (
    build_qualification_wild_cards,
)
from beta_engine.domain.tournaments.wild_card_authority import (
    TournamentWildCardAuthorityBuilder,
)
from beta_engine.experiment_gen2.native_entry_portfolio import _complete
from beta_engine.experiment_gen2.native_initial_wild_cards import (
    ReviewedInitialMainWildCards,
    ReviewedInitialQualificationWildCards,
    ReviewedInitialWildCardFieldPositions,
    initial_qualification_wild_cards,
    initial_wild_cards,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.support.fax_wc_reserve_boundary import (
    build_analogous_q16_document,
    build_ranked_wc_field,
    load_fax_wc_spec,
    snapshot_sqlite_state,
)
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer


@pytest.mark.pr_critical
def test_fax_v03_wc_w46_geometry_and_main_wc_promotion_shift():
    """Confirm W46 WC geometry from the reviewed JSON/builder and the 8-player Main WC shift."""
    design, _, pilot, spec = load_fax_wc_spec(target_season_index=1, reserve_depth=32)

    # Multi-season S19 identity rule reconstruction (preceding preparation season 0 + 18 seasons).
    _, _, _, s19_spec = load_fax_wc_spec(
        target_season_index=19,
        reserve_depth=32,
        season_qualified_ids=True,
    )
    assert s19_spec.edition_id == "FAX-V03-S19XWC"
    assert s19_spec.draw_week.season_index == 19
    assert s19_spec.draw_week.week == 46
    assert 19 * 61 + 45 == 1204

    # Independent counts from the reviewed 75-edition FAX v0.3 season.
    assert len(pilot.editions) == 75
    assert [e.edition_id for e in pilot.editions if e.draw_week.week == 46] == ["FAX-V03-WC"]
    assert sum(1 for e in pilot.editions if e.draw_week.week < 46) == 68
    assert sorted(e.edition_id for e in pilot.editions if e.draw_week.week == 45) == [
        "FAX-V03-P06",
        "FAX-V03-S17",
    ]
    ended_by_day_315 = [row for row in design["editions"] if max(row["main_round_days"]) <= 315]
    assert len(ended_by_day_315) == 66
    assert sum(row["main_match_count"] + row["qualification_match_count"] for row in ended_by_day_315) == 4448

    # Exact WC geometry: Main 128 (96 direct + 8 Main WC + 24 qualifiers), Q 192 (188 direct + 4 Q WC).
    wc_row, = [row for row in design["editions"] if row["id"] == "WC"]
    assert wc_row["entry_weeks"]["draw"] == 46
    assert wc_row["main_draw_size"] == 128
    assert wc_row["main_direct_slots"] == 96
    assert wc_row["main_wild_cards"] == 8
    assert wc_row["qualifier_spots"] == 24
    assert wc_row["qualification_draw_size"] == 192
    assert wc_row["qualification_direct_slots"] == 188
    assert wc_row["qualification_wild_cards"] == 4

    topology = build_configured_qmain_topology(spec.source_event())
    assert topology.main.source_main_entrants == 128
    assert topology.main.bracket_capacity == 128
    assert topology.main.direct_main_slots == 96
    assert topology.main.wild_card_slots == 8
    assert len(topology.main.qualifier_placeholder_ids) == 24
    assert topology.main.unplaced_byes == 0
    assert len(topology.qualification_sections) == 24
    assert all(
        section.bracket_capacity == 8 and section.source_entrant_count == 8
        for section in topology.qualification_sections
    )

    assert spec.initial_main_wild_cards.schema_version == "reviewed_initial_wc_field_positions.v1"
    assert spec.initial_main_wild_cards.nominees == tuple(range(97, 105))
    assert spec.initial_main_wild_cards.reserve_order == tuple(range(105, 137))
    assert spec.initial_qualification_wild_cards.schema_version == "reviewed_initial_wc_field_positions.v1"
    assert spec.initial_qualification_wild_cards.nominees == tuple(range(189, 193))
    assert spec.initial_qualification_wild_cards.reserve_order == tuple(range(193, 225))

    # Promoting 8 players from Q into Main WC removes them from the Q/below-cut pool.
    _, field, ranked = build_ranked_wc_field(spec, adjusted_q_pool_size=224)
    assert len(ranked) == 328
    assert len(field.direct_main_player_ids) == 96
    assert len(field.qualification_player_ids) == 192
    assert len(field.below_qualification_cut_player_ids) == 40
    pre_main_wc_q_pool = (*field.qualification_player_ids, *field.below_qualification_cut_player_ids)
    assert len(pre_main_wc_q_pool) == 232

    eligible = set(ranked)
    main_wc = initial_wild_cards(spec, field, "cmd-shift-check", eligible=eligible, owned=eligible)
    assert main_wc.active_wild_card_player_ids == ranked[96:104]
    assert set(main_wc.active_wild_card_player_ids) <= set(field.qualification_player_ids)

    post_main_wc_q_pool = (
        *main_wc.adjusted_qualification_player_ids,
        *main_wc.adjusted_below_qualification_cut_player_ids,
    )
    assert len(post_main_wc_q_pool) == 224 == len(pre_main_wc_q_pool) - 8
    assert post_main_wc_q_pool == ranked[104:328]
    assert not (set(main_wc.active_wild_card_player_ids) & set(post_main_wc_q_pool))


@pytest.mark.pr_critical
@pytest.mark.parametrize(
    ("adjusted_q_pool_size", "expected_stage"),
    [
        (191, "main_wc_short_adjusted_q"),
        (192, "q_wc_short_reserves"),
        (193, "q_wc_short_reserves"),
        (223, "q_wc_short_reserves"),
        (224, "pass"),
        (225, "pass"),
    ],
)
def test_fax_wc_q192_adjusted_pool_boundary(adjusted_q_pool_size: int, expected_stage: str):
    """Verify exact production failure layer and output order across adjusted Q sizes 191..225."""
    _, _, _, spec = load_fax_wc_spec(target_season_index=1, reserve_depth=32)
    command_id = f"cmd-wc-boundary-{adjusted_q_pool_size}"
    ranking, field, ranked = build_ranked_wc_field(
        spec,
        adjusted_q_pool_size=adjusted_q_pool_size,
        command_id=command_id,
    )
    eligible = set(ranked)

    # Pre-Main-WC completeness always passes for 191..225 (total applicants 295..329 >= 96 + 192).
    assert len(ranked) == 104 + adjusted_q_pool_size
    assert _complete(spec, field) is True

    if expected_stage == "main_wc_short_adjusted_q":
        # Confirm via the domain builder that Main WC itself promoted 8 players, shrinking
        # adjusted Q to 191 (< 192), so initial_wild_cards fails BEFORE Q WC is even reached.
        raw_pool = (
            *field.direct_main_player_ids,
            *field.qualification_player_ids,
            *field.below_qualification_cut_player_ids,
        )
        materialized_main = spec.initial_main_wild_cards.materialize(
            raw_pool,
            ReviewedInitialMainWildCards,
        )
        raw_main_wc = TournamentWildCardAuthorityBuilder.build(
            field=field,
            field_sequence=1,
            command_id=command_id,
            original_wild_card_player_ids=materialized_main.nominees,
            reserve_wild_card_player_ids=materialized_main.reserve_order,
        )
        assert len(raw_main_wc.active_wild_card_player_ids) == 8
        assert len(raw_main_wc.adjusted_qualification_player_ids) == 191
        assert len(raw_main_wc.adjusted_below_qualification_cut_player_ids) == 0

        with pytest.raises(
            ValueError,
            match="Synthetic WC/RWC cannot fill the whole initial Draw; no fallback is inferred",
        ):
            initial_wild_cards(spec, field, command_id, eligible=eligible, owned=eligible)
        return

    # For 192..225, Main WC resolution succeeds and leaves a full 192-player adjusted Q field.
    main_wc = initial_wild_cards(spec, field, command_id, eligible=eligible, owned=eligible)
    assert len(main_wc.active_wild_card_player_ids) == 8
    assert main_wc.active_wild_card_player_ids == ranked[96:104]
    assert len(main_wc.adjusted_qualification_player_ids) == 192
    assert len(main_wc.adjusted_below_qualification_cut_player_ids) == adjusted_q_pool_size - 192

    adjusted_pool = (
        *main_wc.adjusted_qualification_player_ids,
        *main_wc.adjusted_below_qualification_cut_player_ids,
    )
    assert len(adjusted_pool) == adjusted_q_pool_size
    assert adjusted_pool == ranked[104:]

    # Direct Q (188) and all 4 Q WC nominees (positions 189..192) are present for all 192..225.
    assert len(adjusted_pool[:188]) == 188
    assert len(adjusted_pool[188:192]) == 4
    available_reserves = len(adjusted_pool[192:])

    if expected_stage == "q_wc_short_reserves":
        assert 0 <= available_reserves < 32
        assert max(spec.initial_qualification_wild_cards.nominees) <= len(adjusted_pool)
        assert max(spec.initial_qualification_wild_cards.reserve_order) == 224 > len(adjusted_pool)
        # Frozen v1 positional list must fail closed and never silently clip the reserve tail.
        with pytest.raises(
            ValueError,
            match="Reviewed WC field position is outside the actual frozen field",
        ):
            initial_qualification_wild_cards(
                spec,
                field,
                command_id,
                main_wc,
                eligible=eligible,
                owned=eligible,
            )
        return

    # For 224 and 225, Q WC succeeds with exact order, exact reserve tail, and full uniqueness.
    assert available_reserves == adjusted_q_pool_size - 192 >= 32
    q_wc = initial_qualification_wild_cards(
        spec,
        field,
        command_id,
        main_wc,
        eligible=eligible,
        owned=eligible,
    )
    assert q_wc.slot_count == 4
    assert q_wc.direct_qualification_player_ids == adjusted_pool[:188]
    assert q_wc.original_player_ids == adjusted_pool[188:192]
    assert q_wc.active_player_ids == adjusted_pool[188:192]
    assert all(slot.source == "original_wc" for slot in q_wc.slots)
    assert q_wc.reserve_player_ids == adjusted_pool[192:224]
    assert len(q_wc.reserve_player_ids) == 32
    assert q_wc.qualification_player_ids == adjusted_pool[:192]
    assert q_wc.below_cut_player_ids == adjusted_pool[192:]
    assert len(q_wc.below_cut_player_ids) == adjusted_q_pool_size - 192

    # Disjointness and exact conservation of all ranked applicants (no silent mutation/reordering).
    partitions = (
        field.direct_main_player_ids,
        main_wc.active_wild_card_player_ids,
        q_wc.direct_qualification_player_ids,
        q_wc.active_player_ids,
        q_wc.below_cut_player_ids,
    )
    flattened = [pid for part in partitions for pid in part]
    assert len(flattened) == len(set(flattened)) == len(ranked)
    assert set(flattened) == set(ranked)
    q_wc.verify_sources(field=field, main_wild_cards=main_wc, field_sequence=1)

    # Confirm the full Q192 / Main128 draw binds cleanly through the production draw builders.
    draw_input = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking,
        field=field,
        field_sequence=1,
        command_id=command_id,
        draw_seed=spec.seed,
        schema_version="tournament_draw_input_authority.v13",
        main_seed_count=spec.shape.standard_main_seeds,
        qualification_seed_count=None,
        wild_card_authority=main_wc,
        qualification_wild_card_authority=q_wc,
    )
    draw = TournamentDrawAuthorityBuilder.build(draw_input=draw_input, command_id=command_id)
    assert draw.main.bracket_size == 128
    assert len(draw.qualification_sections) == 24
    q_wc_in_draw = {
        slot.player_id
        for section in draw.qualification_sections
        for slot in section.slots
        if slot.entry_status == "wild_card"
    }
    assert q_wc_in_draw == set(q_wc.active_player_ids)


@pytest.mark.pr_critical
def test_fax_wc_duplicate_and_invalid_position_negative_controls():
    """Duplicate identities at sufficient length and malformed position orders must fail closed."""
    _, _, _, spec = load_fax_wc_spec(target_season_index=1, reserve_depth=32)
    _, field, ranked = build_ranked_wc_field(spec, adjusted_q_pool_size=225, command_id="cmd-neg")
    eligible = set(ranked)
    main_wc = initial_wild_cards(spec, field, "cmd-neg", eligible=eligible, owned=eligible)
    adjusted_pool = (
        *main_wc.adjusted_qualification_player_ids,
        *main_wc.adjusted_below_qualification_cut_player_ids,
    )
    assert len(adjusted_pool) == 225

    # 1. Duplicate player at sufficient length (225) in the pool passed to materialize.
    dup_pool = (*adjusted_pool[:-1], adjusted_pool[0])
    assert len(dup_pool) == 225
    with pytest.raises(
        ValueError,
        match="Reviewed WC field position is outside the actual frozen field",
    ):
        spec.initial_qualification_wild_cards.materialize(
            dup_pool,
            ReviewedInitialQualificationWildCards,
        )

    # 2. Duplicate player in TournamentEntryField partitions.
    with pytest.raises(ValueError, match="contains a player more than once"):
        TournamentEntryField.model_validate(
            {
                **field.model_dump(),
                "below_qualification_cut_player_ids": (field.qualification_player_ids[0],),
            }
        )

    # 3. Duplicate player in explicit Q WC reserve list at domain builder level.
    with pytest.raises(ValueError, match="duplicate or empty players"):
        build_qualification_wild_cards(
            field=field,
            main_wild_cards=main_wc,
            field_sequence=1,
            command_id="cmd-neg",
            slot_count=4,
            original_player_ids=adjusted_pool[188:192],
            reserve_player_ids=(adjusted_pool[192], adjusted_pool[192]),
        )

    # 4. Duplicate player in explicit reviewed model (overlap between nominees and reserves).
    with pytest.raises(ValueError, match="unique reviewed nominations"):
        ReviewedInitialQualificationWildCards(
            nominees=adjusted_pool[188:192],
            reserve_order=(adjusted_pool[191], adjusted_pool[192]),
            explicitly_available=adjusted_pool[188:193],
            operator_label="Negative control",
            audit_reason="Overlapping nominee and reserve identity",
        )

    # 5. Invalid positional configurations (duplicates, zero/negative, bool, out-of-set unavailable, overflow).
    invalid_position_payloads = [
        {"nominees": (189, 189, 191, 192), "reserve_order": (193,)},
        {"nominees": (189, 190, 191, 192), "reserve_order": (192, 193)},
        {"nominees": (189, 190, 191, 192), "reserve_order": (193, 193)},
        {"nominees": (0, 190, 191, 192), "reserve_order": ()},
        {"nominees": (-1, 190, 191, 192), "reserve_order": ()},
        {"nominees": (189, 190, 191, 192), "reserve_order": (0,)},
        {"nominees": (True, 190, 191, 192), "reserve_order": ()},
        {"nominees": (), "reserve_order": ()},
        {"nominees": (189, 190, 191, 192), "reserve_order": tuple(range(193, 193 + 129))},
        {
            "nominees": (189, 190, 191, 192),
            "reserve_order": (193,),
            "explicitly_unavailable": (194,),
        },
        {
            "nominees": (189, 190, 191, 192),
            "reserve_order": (193,),
            "explicitly_unavailable": (193, 193),
        },
    ]
    for kwargs in invalid_position_payloads:
        with pytest.raises((ValidationError, ValueError)):
            ReviewedInitialWildCardFieldPositions(
                operator_label="Negative control",
                audit_reason="Invalid ordinal order check",
                **kwargs,
            )

    # 6. Out-of-bounds ordinal (226 on a 225-player adjusted pool).
    out_of_bounds = ReviewedInitialWildCardFieldPositions(
        nominees=(189, 190, 191, 192),
        reserve_order=(226,),
        operator_label="Negative control",
        audit_reason="Out-of-bounds ordinal beyond 225",
    )
    with pytest.raises(ValueError, match="outside the actual frozen field"):
        out_of_bounds.materialize(adjusted_pool, ReviewedInitialQualificationWildCards)

    # 7. Unfilled Q WC when nominees are direct Q acceptances and reserve_order is empty.
    direct_nominees_no_reserve = ReviewedInitialWildCardFieldPositions(
        nominees=(1, 2, 3, 4),
        reserve_order=(),
        operator_label="Negative control",
        audit_reason="Direct Q nominees without reserves leave Q WC unfilled",
    )
    spec_unfilled = spec.model_copy(
        update={"reviewed_initial_qualification_wild_cards": direct_nominees_no_reserve}
    )
    with pytest.raises(ValueError, match="cannot fill the whole initial Draw"):
        initial_qualification_wild_cards(
            spec_unfilled,
            field,
            "cmd-neg",
            main_wc,
            eligible=eligible,
            owned=eligible,
        )

    # 8. Main WC ordinal review cannot declare explicitly_unavailable.
    bad_main_wc = ReviewedInitialWildCardFieldPositions(
        nominees=tuple(range(97, 105)),
        reserve_order=tuple(range(105, 113)),
        explicitly_unavailable=(97,),
        operator_label="Negative control",
        audit_reason="Main WC positional unavailability is forbidden",
    )
    spec_bad_main = spec.model_copy(update={"reviewed_initial_main_wild_cards": bad_main_wc})
    with pytest.raises(ValueError, match="cannot withdraw a player from the already frozen field"):
        initial_wild_cards(spec_bad_main, field, "cmd-neg", eligible=eligible, owned=eligible)


@pytest.mark.pr_critical
@pytest.mark.parametrize(
    ("authored_reserve_depth", "passing_adjusted_q", "failing_adjusted_q"),
    [
        (0, 192, 191),
        (1, 193, 192),
        (31, 223, 222),
    ],
)
def test_explicitly_authored_shorter_reserve_order_vs_frozen_no_clipping(
    authored_reserve_depth: int,
    passing_adjusted_q: int,
    failing_adjusted_q: int,
):
    """Input-authored shorter reserve_order works in v1, but frozen lists never auto-clip."""
    _, _, _, short_spec = load_fax_wc_spec(
        target_season_index=1,
        reserve_depth=authored_reserve_depth,
    )
    assert len(short_spec.initial_qualification_wild_cards.reserve_order) == authored_reserve_depth
    assert short_spec.initial_qualification_wild_cards.nominees == (189, 190, 191, 192)

    # Passing exact boundary for the explicitly authored shorter input.
    _, field_ok, ranked_ok = build_ranked_wc_field(
        short_spec,
        adjusted_q_pool_size=passing_adjusted_q,
        command_id=f"cmd-short-ok-{authored_reserve_depth}",
    )
    eligible_ok = set(ranked_ok)
    main_ok = initial_wild_cards(
        short_spec,
        field_ok,
        f"cmd-short-ok-{authored_reserve_depth}",
        eligible=eligible_ok,
        owned=eligible_ok,
    )
    q_ok = initial_qualification_wild_cards(
        short_spec,
        field_ok,
        f"cmd-short-ok-{authored_reserve_depth}",
        main_ok,
        eligible=eligible_ok,
        owned=eligible_ok,
    )
    assert len(q_ok.direct_qualification_player_ids) == 188
    assert len(q_ok.active_player_ids) == 4
    assert len(q_ok.qualification_player_ids) == 192
    assert len(q_ok.reserve_player_ids) == authored_reserve_depth
    assert q_ok.reserve_player_ids == ranked_ok[296 : 296 + authored_reserve_depth]

    # One player below the explicitly authored shorter list MUST still fail closed (no auto-clipping).
    _, field_short, ranked_short = build_ranked_wc_field(
        short_spec,
        adjusted_q_pool_size=failing_adjusted_q,
        command_id=f"cmd-short-fail-{authored_reserve_depth}",
    )
    eligible_short = set(ranked_short)
    if failing_adjusted_q == 191:
        with pytest.raises(ValueError, match="Synthetic WC/RWC cannot fill the whole initial Draw"):
            initial_wild_cards(
                short_spec,
                field_short,
                f"cmd-short-fail-{authored_reserve_depth}",
                eligible=eligible_short,
                owned=eligible_short,
            )
    else:
        main_short = initial_wild_cards(
            short_spec,
            field_short,
            f"cmd-short-fail-{authored_reserve_depth}",
            eligible=eligible_short,
            owned=eligible_short,
        )
        with pytest.raises(ValueError, match="outside the actual frozen field"):
            initial_qualification_wild_cards(
                short_spec,
                field_short,
                f"cmd-short-fail-{authored_reserve_depth}",
                main_short,
                eligible=eligible_short,
                owned=eligible_short,
            )

    # Confirm explicit player-ID v1 schema also supports empty reserve_order when authored in input.
    if authored_reserve_depth == 0:
        adjusted_192 = (*main_ok.adjusted_qualification_player_ids, *main_ok.adjusted_below_qualification_cut_player_ids)
        explicit_empty = ReviewedInitialQualificationWildCards(
            nominees=adjusted_192[188:192],
            reserve_order=(),
            explicitly_available=adjusted_192[188:192],
            operator_label="Explicit empty reserve review",
            audit_reason="Explicit zero-reserve Q WC authored in input",
        )
        explicit_spec = short_spec.model_copy(
            update={"reviewed_initial_qualification_wild_cards": explicit_empty}
        )
        q_explicit = initial_qualification_wild_cards(
            explicit_spec,
            field_ok,
            "cmd-short-ok-0",
            main_ok,
            eligible=eligible_ok,
            owned=eligible_ok,
        )
        assert q_explicit == q_ok


@pytest.mark.pr_critical
def test_real_gen2_sqlite_rejected_q_wc_reserve_preserves_state_and_success_reopens(tmp_path):
    """Real Gen II HTTP/SQLite check on a smaller analogous Q16 (24/16/4) tournament.

    Clearly distinct from the FAX Q192 geometry: exercises the exact same production
    ReviewedInitialWildCardFieldPositions.materialize failure path through L5Runtime,
    FastAPI /preview and /execute, SQLite, cold OS process reopen, and anchor-free audit.
    """
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)

    def create_career(document, label: str) -> NativeCareer:
        source = tmp_path / f"{label}.json"
        db = tmp_path / f"{label}.sqlite"
        source.write_text(document.model_dump_json(), encoding="utf-8")
        args = (
            "create",
            db,
            "--edition-package",
            source,
            "--name",
            f"Issue 2454 analogous Q16 ({label})",
            "--world",
            "official_fax_world",
            "--players",
            "64",
            "--seed",
            "802",
            "--year",
            "2030",
            "--weeks",
            "61",
            "--offset",
            "37",
            "--seasons",
            "2",
        )
        preview = run_cli(*args)
        career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
        source.unlink()
        return career

    def advance_to_draw_week(tour):
        for week in range(1, 8):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week + 1}")
            tour.save()
        due = tour.view()["pending_auto_entry"]
        assert due["stage"] == "draw"
        return due

    # --- Part A: Rejected Q WC reserve shortfall (64 reserves demanded from a 64-player Run) ---
    # After 18 direct Main + 2 Main WC = 20 Main players, adjusted Q pool <= 44 (< 80),
    # while Q16 itself is full (>= 16) so _complete and initial_wild_cards both pass.
    rejected_doc = build_analogous_q16_document(
        clock,
        q_reserve_order=tuple(range(17, 17 + 64)),
    )
    rejected_career = create_career(rejected_doc, "analogous-q16-rejected")
    with rejected_career.serve() as tour:
        due = advance_to_draw_week(tour)
        before_view = tour.view()
        before_lineage = tour.lineage()
        before_sql = snapshot_sqlite_state(rejected_career)

        assert before_view["saved"] is True
        assert before_lineage["total_count"] >= 8
        assert before_sql.drafts == ()
        assert len(before_sql.blobs) > 0

        # 1. Preview fails closed at the exact same materialize check.
        rejection = tour.review(
            "resolve-live-entry",
            due["command_id"],
            data=due["data"],
            expected=409,
        )
        assert rejection["detail"]["code"] == "calendar_tour_conflict"
        assert "Reviewed WC field position is outside the actual frozen field" in rejection["detail"]["message"]

        # 2. Direct Execute attempt is rejected by the same materialize check (before preview
        # fingerprint comparison) without mutating any Saved, Draft, or SQLite blob state.
        direct_exec_rejection = tour.execute(
            {
                "command": {
                    "action": "resolve-live-entry",
                    "command_id": due["command_id"],
                    "edition_id": None,
                    "expected_saved_head": before_view["saved_head_revision_id"],
                    "expected_checkpoint_fingerprint": before_view["checkpoint_fingerprint"],
                    "expected_tour_fingerprint": before_view["tour_fingerprint"],
                    "seed": 231,
                    "operator_label": "Admin",
                    "audit_reason": "Negative execute check after rejected preview",
                    "data": due["data"],
                },
                "expected_preview_fingerprint": "0" * 64,
                "explicit_confirmation": True,
            },
            expected=409,
        )
        assert direct_exec_rejection["detail"]["code"] == "calendar_tour_conflict"
        assert (
            "Reviewed WC field position is outside the actual frozen field"
            in direct_exec_rejection["detail"]["message"]
        )

        # 3. Live view (including draft_version), Saved lineage, and SQLite tables are untouched.
        assert tour.view() == before_view
        assert tour.lineage() == before_lineage
        assert snapshot_sqlite_state(rejected_career) == before_sql

    # 4. Cold OS process reopen confirms Saved HEAD/root, clean Working Draft, and history are intact.
    with rejected_career.serve() as reopened:
        reopened_view = reopened.view()
        assert reopened_view["saved"] is True
        assert reopened_view["draft_version"] == 0
        assert {k: v for k, v in reopened_view.items() if k != "draft_version"} == {
            k: v for k, v in before_view.items() if k != "draft_version"
        }
        assert reopened.lineage() == before_lineage
        assert snapshot_sqlite_state(rejected_career) == before_sql
    assert rejected_career.audit()["head"] == before_view["saved_head_revision_id"]

    # --- Part B: Successful analogous variant with explicitly authored shorter reserve list ---
    success_doc = build_analogous_q16_document(
        clock,
        q_reserve_order=(17, 18, 19, 20),
    )
    success_career = create_career(success_doc, "analogous-q16-success")
    with success_career.serve() as tour:
        due = advance_to_draw_week(tour)
        receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        assert receipt["entry"]["outcome"] == "drawn"

        main_auth = receipt["initial_wild_card_authority"]
        q_auth = receipt["initial_qualification_wild_card_authority"]
        assert len(main_auth["slots"]) == 2
        assert q_auth["slot_count"] == 4
        assert len(q_auth["direct_qualification_player_ids"]) == 12
        assert len(q_auth["qualification_player_ids"]) == 16
        assert len(q_auth["reserve_player_ids"]) == 4
        assert all(slot["source"] == "original_wc" for slot in q_auth["slots"])

        saved_after = tour.save()
        saved_lineage = tour.lineage()
        edition_row, = saved_after["state"]["editions"]
        draw_input = edition_row["canonical_binding"]["draw_input"]
        expected_q_wc_ids = [slot["active_player_id"] for slot in q_auth["slots"]]
        assert draw_input["qualification_wild_card_slot_count"] == 4
        assert draw_input["qualification_wild_card_player_ids"] == expected_q_wc_ids
        assert draw_input["qualification_wild_card_authority_fingerprint"] is not None
        assert draw_input["wild_card_authority_fingerprint"] is not None

    # Cold reopen + anchor-free audit verify persisted HEAD/root and exact WC assignments.
    with success_career.serve() as reopened:
        reopened_view = reopened.view()
        reopened_lineage = reopened.lineage()
        assert reopened_view["saved"] is True
        assert reopened_view["draft_version"] == 0
        assert reopened_view["saved_head_revision_id"] == saved_after["saved_head_revision_id"]
        assert reopened_lineage["head_root"] == saved_lineage["head_root"]
        reopened_edition, = reopened_view["state"]["editions"]
        assert reopened_edition["canonical_binding"]["draw_input"] == draw_input
    assert success_career.audit()["head"] == saved_after["saved_head_revision_id"]
