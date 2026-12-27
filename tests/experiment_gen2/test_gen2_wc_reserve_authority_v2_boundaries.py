"""Boundary, negative-control, and authentication tests for WC field positions v1 vs v2."""

from __future__ import annotations

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.experiment_gen2.native_entry_portfolio import _complete
from beta_engine.experiment_gen2.native_fax_v03_season import (
    build_fax_v03_multi_season_portfolio_document,
    build_fax_v03_ordinary_portfolio_document,
    build_fax_v03_portfolio_document,
    load_fax_v03_design,
)
from beta_engine.experiment_gen2.native_initial_wild_cards import (
    FIELD_POSITION_SOURCE_POLICY,
    FIELD_POSITION_SOURCE_POLICY_V2,
    ReviewedInitialQualificationWildCards,
    ReviewedInitialWildCardFieldPositionsV2,
    ReviewedInitialWildCardReserveEvidence,
    attach_wc_reserve_evidence,
    initial_qualification_wc_reserve_evidence,
    initial_qualification_wild_cards,
    initial_wild_cards,
    verify_wc_reserve_evidence,
)
from tests.support.wc_reserve_authority_support import (
    build_ranked_wc_field,
    load_fax_wc_spec,
)


def test_fax_v03_builders_default_to_v1_and_opt_in_v2_explicitly():
    design = load_fax_v03_design()
    clock = RunCalendar.fax_default(start_year=2030, season_count=3)

    v1_ord = build_fax_v03_ordinary_portfolio_document(design, clock, target_season_index=1)
    v2_ord = build_fax_v03_ordinary_portfolio_document(
        design, clock, target_season_index=1, wc_field_position_version="v2",
    )
    assert "wc_field_position_policy" not in v1_ord.provenance
    assert v2_ord.provenance["wc_field_position_policy"] == "reviewed_initial_wc_field_positions.v2"
    assert v1_ord.source_fingerprint != v2_ord.source_fingerprint

    for entity in v1_ord.entities:
        assert entity.payload["reviewed_initial_main_wild_cards"]["schema_version"] == "reviewed_initial_wc_field_positions.v1"
        assert entity.payload["reviewed_initial_qualification_wild_cards"]["schema_version"] == "reviewed_initial_wc_field_positions.v1"
    for entity in v2_ord.entities:
        for key in ("reviewed_initial_main_wild_cards", "reviewed_initial_qualification_wild_cards"):
            cfg = entity.payload[key]
            assert cfg["schema_version"] == "reviewed_initial_wc_field_positions.v2"
            assert cfg["max_reserve_count"] == 32
            assert len(cfg["reserve_order"]) == 32

    v2_full = build_fax_v03_portfolio_document(design, clock, target_season_index=1, wc_field_position_version="v2")
    assert v2_full.provenance["wc_field_position_policy"] == "reviewed_initial_wc_field_positions.v2"

    v2_multi = build_fax_v03_multi_season_portfolio_document(
        design, clock, first_season_index=1, season_count=2, wc_field_position_version="v2",
    )
    assert v2_multi.provenance["wc_field_position_policy"] == "reviewed_initial_wc_field_positions.v2"
    with pytest.raises(ValueError, match="must be 'v1' or 'v2'"):
        build_fax_v03_ordinary_portfolio_document(design, clock, wc_field_position_version="v3")


@pytest.mark.parametrize(
    ("adjusted_q_pool", "v1_passes", "v2_passes", "expected_reserves"),
    [
        (191, False, False, None),
        (192, False, True, 0),
        (193, False, True, 1),
        (223, False, True, 31),
        (224, True, True, 32),
        (225, True, True, 32),
    ],
)
def test_q192_boundary_matrix_v1_vs_v2(adjusted_q_pool, v1_passes, v2_passes, expected_reserves):
    _, _, _, spec_v1 = load_fax_wc_spec(wc_field_position_version="v1")
    _, _, _, spec_v2 = load_fax_wc_spec(wc_field_position_version="v2")
    _ranking_v1, field_v1, players_v1 = build_ranked_wc_field(spec_v1, adjusted_q_pool_size=adjusted_q_pool)
    ranking_v2, field_v2, players_v2 = build_ranked_wc_field(spec_v2, adjusted_q_pool_size=adjusted_q_pool)
    assert players_v1 == players_v2
    assert _complete(spec_v1, field_v1) and _complete(spec_v2, field_v2)

    if not v2_passes:
        with pytest.raises(ValueError, match="cannot fill the whole initial Draw"):
            initial_wild_cards(spec_v1, field_v1, "cmd-v1", eligible=set(players_v1), owned=set(players_v1))
        with pytest.raises(ValueError, match="cannot fill the whole initial Draw"):
            initial_wild_cards(spec_v2, field_v2, "cmd-v2", eligible=set(players_v2), owned=set(players_v2))
        return

    main_v1 = initial_wild_cards(spec_v1, field_v1, "cmd-wc", eligible=set(players_v1), owned=set(players_v1))
    main_v2 = initial_wild_cards(spec_v2, field_v2, "cmd-wc", eligible=set(players_v2), owned=set(players_v2))
    assert main_v1.selection_policy_id == FIELD_POSITION_SOURCE_POLICY
    assert main_v2.selection_policy_id == FIELD_POSITION_SOURCE_POLICY_V2
    assert main_v1.active_wild_card_player_ids == main_v2.active_wild_card_player_ids == players_v2[96:104]

    q_v2 = initial_qualification_wild_cards(
        spec_v2, field_v2, "cmd-wc", main_v2, eligible=set(players_v2), owned=set(players_v2),
    )
    assert len(q_v2.direct_qualification_player_ids) == 188
    assert len(q_v2.active_player_ids) == 4
    assert len(q_v2.qualification_player_ids) == 192
    assert len(q_v2.reserve_player_ids) == expected_reserves
    assert q_v2.reserve_player_ids == players_v2[296 : 296 + expected_reserves]
    assert len(set(q_v2.qualification_player_ids) | set(main_v2.active_wild_card_player_ids) | set(field_v2.direct_main_player_ids)) == 296
    assert q_v2.below_cut_player_ids == players_v2[296:]

    evidence = initial_qualification_wc_reserve_evidence(spec_v2, field_v2, main_v2, q_v2)
    assert evidence is not None
    assert evidence.pool_size == adjusted_q_pool
    assert evidence.max_reserve_count == 32
    assert evidence.materialized_reserve_count == expected_reserves
    assert evidence.shortfall_count == 32 - expected_reserves
    assert evidence.materialized_reserve_player_ids == q_v2.reserve_player_ids
    assert evidence.authority_fingerprint == q_v2.fingerprint

    draw_input = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking_v2,
        field=field_v2,
        field_sequence=1,
        command_id="cmd-wc",
        draw_seed=spec_v2.seed,
        main_seed_count=spec_v2.shape.standard_main_seeds,
        qualification_seed_count=None,
        schema_version="tournament_draw_input_authority.v13",
        wild_card_authority=main_v2,
        qualification_wild_card_authority=q_v2,
    )
    assert draw_input.qualification_wild_card_authority_fingerprint == q_v2.fingerprint
    assert draw_input.wild_card_authority_fingerprint == main_v2.fingerprint

    if not v1_passes:
        with pytest.raises(ValueError, match="outside the actual frozen field"):
            initial_qualification_wild_cards(
                spec_v1, field_v1, "cmd-wc", main_v1, eligible=set(players_v1), owned=set(players_v1),
            )
    else:
        q_v1 = initial_qualification_wild_cards(
            spec_v1, field_v1, "cmd-wc", main_v1, eligible=set(players_v1), owned=set(players_v1),
        )
        assert q_v1.reserve_player_ids == q_v2.reserve_player_ids
        assert q_v1.active_player_ids == q_v2.active_player_ids
        assert q_v1.qualification_player_ids == q_v2.qualification_player_ids
        assert q_v1.below_cut_player_ids == q_v2.below_cut_player_ids


def test_v2_zero_reserves_custom_cap_and_non_contiguous_declared_order():
    _, _, _, spec_zero = load_fax_wc_spec(reserve_depth=0, wc_field_position_version="v2")
    _, field_192, players = build_ranked_wc_field(spec_zero, adjusted_q_pool_size=192)
    main = initial_wild_cards(spec_zero, field_192, "cmd-zero", eligible=set(players), owned=set(players))
    q_wc = initial_qualification_wild_cards(spec_zero, field_192, "cmd-zero", main, eligible=set(players), owned=set(players))
    assert main.reserve_wild_card_player_ids == ()
    assert q_wc.reserve_player_ids == ()
    assert len(q_wc.qualification_player_ids) == 192

    # Non-contiguous custom order capped by max_reserve_count=2 skips out-of-range ordinals
    # while strictly preserving declared order and player uniqueness.
    cfg = ReviewedInitialWildCardFieldPositionsV2(
        nominees=(189, 190, 191, 192),
        reserve_order=(250, 195, 193, 194, 240),
        max_reserve_count=2,
        operator_label="Ordered v2 test",
        audit_reason="Custom candidate order with explicit cap",
    )
    pool = tuple(f"p-{i:03d}" for i in range(1, 196))
    mat = cfg.materialize(pool, ReviewedInitialQualificationWildCards)
    assert mat.nominees == ("p-189", "p-190", "p-191", "p-192")
    assert mat.reserve_order == ("p-195", "p-193")


def test_v2_strict_nominee_and_exhaustion_guards_fail_closed():
    _, _, _, spec = load_fax_wc_spec(wc_field_position_version="v2")
    _, field, players = build_ranked_wc_field(spec, adjusted_q_pool_size=192)
    main = initial_wild_cards(spec, field, "cmd-nom", eligible=set(players), owned=set(players))

    # Nominee position 193 outside 192-player pool must fail closed.
    bad_nominee = ReviewedInitialWildCardFieldPositionsV2(
        nominees=(189, 190, 191, 193),
        reserve_order=(194,),
        max_reserve_count=1,
        operator_label="Nominee check",
        audit_reason="Out of range nominee",
    )
    spec_bad_nom = spec.model_copy(update={"reviewed_initial_qualification_wild_cards": bad_nominee})
    with pytest.raises(ValueError, match="nominee field position is outside"):
        initial_qualification_wild_cards(spec_bad_nom, field, "cmd-nom", main)

    # Unavailable nominee with zero available reserves must fail closed (never infer fallback).
    exhausted = ReviewedInitialWildCardFieldPositionsV2(
        nominees=(189, 190, 191, 192),
        reserve_order=(193, 194),
        max_reserve_count=2,
        explicitly_unavailable=(189,),
        operator_label="Exhaustion check",
        audit_reason="Released nominee without available reserves",
    )
    spec_exhausted = spec.model_copy(update={"reviewed_initial_qualification_wild_cards": exhausted})
    with pytest.raises(ValueError, match="cannot fill the whole initial Draw"):
        initial_qualification_wild_cards(spec_exhausted, field, "cmd-nom", main)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"nominees": (1, 1), "reserve_order": (2,), "max_reserve_count": 1},
        {"nominees": (1, 2), "reserve_order": (3, 3), "max_reserve_count": 2},
        {"nominees": (1, 2), "reserve_order": (2, 3), "max_reserve_count": 1},
        {"nominees": (0, 2), "reserve_order": (), "max_reserve_count": 0},
        {"nominees": (True,), "reserve_order": (), "max_reserve_count": 0},
        {"nominees": (1,), "reserve_order": (2,), "max_reserve_count": 0},
        {"nominees": (1,), "reserve_order": (2,), "max_reserve_count": 2},
        {"nominees": (1,), "reserve_order": (), "max_reserve_count": 1},
        {"nominees": (1,), "reserve_order": (2,), "max_reserve_count": 1, "explicitly_unavailable": (3,)},
        {"nominees": (1,), "reserve_order": (), "max_reserve_count": 0, "operator_label": " padded "},
    ],
)
def test_v2_malformed_and_duplicate_configurations_rejected(kwargs):
    params = {
        "operator_label": "Strict validator",
        "audit_reason": "Reject malformed review",
        **kwargs,
    }
    with pytest.raises(ValueError):
        ReviewedInitialWildCardFieldPositionsV2(**params)


def test_v2_duplicate_pool_rejected_and_reserve_evidence_tamper_detection():
    cfg = ReviewedInitialWildCardFieldPositionsV2(
        nominees=(1, 2), reserve_order=(3, 4), max_reserve_count=2,
        operator_label="Pool check", audit_reason="Duplicate identity rejection",
    )
    with pytest.raises(ValueError, match="duplicate player identities"):
        cfg.materialize(("p-1", "p-2", "p-2"), ReviewedInitialQualificationWildCards)

    _, _, _, spec_v2 = load_fax_wc_spec(wc_field_position_version="v2")
    _, _, _, spec_v1 = load_fax_wc_spec(wc_field_position_version="v1")
    _, field_v2, _players = build_ranked_wc_field(spec_v2, adjusted_q_pool_size=224)
    _, field_v1, _ = build_ranked_wc_field(spec_v1, adjusted_q_pool_size=224)
    main_v2 = initial_wild_cards(spec_v2, field_v2, "cmd-tamper")
    q_v2 = initial_qualification_wild_cards(spec_v2, field_v2, "cmd-tamper", main_v2)
    main_v1 = initial_wild_cards(spec_v1, field_v1, "cmd-tamper")
    q_v1 = initial_qualification_wild_cards(spec_v1, field_v1, "cmd-tamper", main_v1)

    detail_v2: dict = {}
    attach_wc_reserve_evidence(detail_v2, spec_v2, field_v2, main_v2, q_v2)
    verify_wc_reserve_evidence(detail_v2, spec_v2, field_v2, main_v2, q_v2)

    # Repeated calls are deterministic and byte-identical.
    detail_v2_again: dict = {}
    attach_wc_reserve_evidence(detail_v2_again, spec_v2, field_v2, main_v2, q_v2)
    assert detail_v2 == detail_v2_again

    # Tampering reserve list or fingerprint fails verification immediately.
    tampered = dict(detail_v2)
    tampered["initial_qualification_wc_reserve_evidence"] = {
        **detail_v2["initial_qualification_wc_reserve_evidence"],
        "materialized_reserve_player_ids": list(reversed(q_v2.reserve_player_ids)),
    }
    with pytest.raises(ValueError, match="reserve evidence differs"):
        verify_wc_reserve_evidence(tampered, spec_v2, field_v2, main_v2, q_v2)

    # v1 receipts carry zero v2 reserve evidence keys and reject spurious injected ones.
    detail_v1: dict = {}
    attach_wc_reserve_evidence(detail_v1, spec_v1, field_v1, main_v1, q_v1)
    assert detail_v1 == {}
    verify_wc_reserve_evidence(detail_v1, spec_v1, field_v1, main_v1, q_v1)
    with pytest.raises(ValueError, match="Unexpected v2 reserve evidence"):
        verify_wc_reserve_evidence(detail_v2, spec_v1, field_v1, main_v1, q_v1)

    # Direct inconsistent evidence model fails validation.
    with pytest.raises(ValueError, match="internally inconsistent"):
        ReviewedInitialWildCardReserveEvidence(
            lane="qualification", pool_size=192, max_reserve_count=32,
            candidate_reserve_count=32, materialized_reserve_positions=(193,),
            materialized_reserve_player_ids=("p-193",), materialized_reserve_count=1,
            shortfall_count=31, authority_fingerprint="a" * 64,
        )


def test_v1_historical_parsing_validation_and_fingerprints_unchanged():
    from beta_engine.domain.tournaments.draw_authority import (
        TournamentDrawAuthorityBuilder,
    )
    from beta_engine.experiment_gen2.native_initial_wild_cards import (
        ReviewedInitialWildCardFieldPositions,
    )

    _, _, _, spec_v1 = load_fax_wc_spec(wc_field_position_version="v1")
    assert isinstance(spec_v1.initial_main_wild_cards, ReviewedInitialWildCardFieldPositions)
    assert isinstance(spec_v1.initial_qualification_wild_cards, ReviewedInitialWildCardFieldPositions)
    assert not hasattr(spec_v1.initial_qualification_wild_cards, "max_reserve_count")

    # Historical v1 schema strictly forbids v2-only fields.
    raw_v1 = spec_v1.initial_qualification_wild_cards.model_dump(mode="json")
    with pytest.raises(ValueError):
        ReviewedInitialWildCardFieldPositions.model_validate({**raw_v1, "max_reserve_count": 32})

    ranking, field, players = build_ranked_wc_field(spec_v1, adjusted_q_pool_size=224)
    main_a = initial_wild_cards(spec_v1, field, "cmd-v1-inv", eligible=set(players), owned=set(players))
    q_a = initial_qualification_wild_cards(spec_v1, field, "cmd-v1-inv", main_a, eligible=set(players), owned=set(players))
    main_b = initial_wild_cards(spec_v1, field, "cmd-v1-inv", eligible=set(players), owned=set(players))
    q_b = initial_qualification_wild_cards(spec_v1, field, "cmd-v1-inv", main_b, eligible=set(players), owned=set(players))
    assert main_a.fingerprint == main_b.fingerprint
    assert q_a.fingerprint == q_b.fingerprint
    assert main_a.selection_policy_id == FIELD_POSITION_SOURCE_POLICY

    draw_input = TournamentDrawInputAuthorityBuilder.build(
        authority=ranking, field=field, field_sequence=1, command_id="cmd-v1-inv",
        draw_seed=spec_v1.seed, main_seed_count=spec_v1.shape.standard_main_seeds,
        qualification_seed_count=None, schema_version="tournament_draw_input_authority.v13",
        wild_card_authority=main_a, qualification_wild_card_authority=q_a,
    )
    draw = TournamentDrawAuthorityBuilder.build(draw_input=draw_input, command_id="cmd-v1-inv")
    assert draw.draw_input_fingerprint == draw_input.fingerprint
    detail: dict = {}
    attach_wc_reserve_evidence(detail, spec_v1, field, main_a, q_a)
    assert detail == {}
    verify_wc_reserve_evidence(detail, spec_v1, field, main_a, q_a)


@pytest.mark.parametrize("lane", ["main", "qualification"])
def test_opt_in_v2_stays_on_reviewed_v7_v8_without_widening_atp_templates(lane):
    from pydantic import TypeAdapter, ValidationError

    from beta_engine.experiment_gen2 import native_portfolio_editions as editions

    raw = ReviewedInitialWildCardFieldPositionsV2(
        nominees=(1,), max_reserve_count=0, operator_label="Synthetic", audit_reason="Boundary check",
    ).model_dump_json()

    def parse(model):
        field = model.model_fields[f"reviewed_initial_{lane}_wild_cards"]
        return TypeAdapter(field.annotation).validate_json(raw)

    for model in (editions.ReviewedQualificationWildCardPortfolioEdition, editions.ReviewedFaxV03PortfolioEdition):
        assert isinstance(parse(model), ReviewedInitialWildCardFieldPositionsV2)
    for model in (
        editions.TemplateSeedPortfolioEdition, editions.SeededOpeningPortfolioEdition,
        editions.SeededPhasePortfolioEdition, editions.ReservedPhasePortfolioEdition,
    ):
        with pytest.raises(ValidationError):
            parse(model)
