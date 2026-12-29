"""Reservation admission, pre-Draw repair, frozen WC and the shared W52 bracket."""
import pytest

from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthorityBuilder
from beta_engine.domain.tournaments.entry_field import TournamentEntryField, TournamentEntryFieldResolver
from beta_engine.domain.tournaments.main_reservation_field import build_reserved_main_field
from beta_engine.domain.tournaments.main_reservation_review import project_main_reservations
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthorityBuilder
from tests.domain.test_main_reservation_review import IDS, _case, _use
from tests.domain.test_ordinary_knockout_template import VECTORS, assert_schedule_plan, build_fixture_ranking

pytestmark = pytest.mark.pr_critical
WC = ("wc-1", "wc-2", "wc-3")


def _resolved(*, release=False):
    case = _case()
    ranking = build_fixture_ranking(case["review"].edition.edition_id, IDS + WC)
    special = _use("special_exempt", released=2) if release else _use("special_exempt", IDS[30:32])
    review = case["review"].model_copy(update={
        "uses": (special, _use("late_entry", released=1)), "ranking_authority_fingerprint": ranking.fingerprint,
    })
    return dict(case, review=review, authority=ranking)


def _repair(case, field, *withdrawn):
    return TournamentEntryFieldResolver.repair_pre_draw(
        authority=case["authority"], applications=case["applications"],
        previous=field, withdrawn_player_ids=withdrawn,
    )


def test_review_does_not_change_direct_priority_or_duplicate_assignees_in_q():
    case = _resolved()
    projection = project_main_reservations(**case)
    field = build_reserved_main_field(**dict(case, applications=reversed(case["applications"])))
    assert field.main_reservation.projection_fingerprint == projection.fingerprint
    assert field.main_reservation.assigned_player_ids == IDS[30:32]
    assert field.direct_main_player_ids == IDS[:19] + IDS[30:32]
    assert field.qualification_player_ids == IDS[19:30] + IDS[32:37]
    assert field.below_qualification_cut_player_ids == IDS[37:39]
    assert TournamentEntryField.model_validate_json(field.model_dump_json()) == field
    assert not projection.sporting_execution_ready
    assert build_reserved_main_field(**case) == field


def test_short_direct_field_precedes_conflict_with_an_assigned_player():
    case = _case()
    apps = case["applications"][:1]
    priority, digest = TournamentEntryFieldResolver.review_main_priority(
        authority=case["authority"], applications=apps,
    )
    assert priority == IDS[:1]
    review = case["review"].model_copy(update={
        "uses": (_use("late_entry", priority), _use("special_exempt", released=2)),
        "applications_fingerprint": digest,
    })
    with pytest.raises(ValueError, match="^MAIN_RESERVATION_DIRECT_SHORTFALL$"):
        build_reserved_main_field(**dict(case, applications=apps, review=review))


def test_released_seats_keep_distinct_evidence_even_with_identical_player_lists():
    case = _resolved(release=True)
    field = build_reserved_main_field(**case)
    original = TournamentEntryFieldResolver.build_initial(
        authority=case["authority"], applications=case["applications"], capacity=field.capacity,
    )
    assert original.direct_main_player_ids == field.direct_main_player_ids == IDS[:21]
    assert original.qualification_player_ids == field.qualification_player_ids
    assert "main_reservation" not in original.model_dump(mode="json")
    assert original.fingerprint != field.fingerprint
    assert not field.main_reservation.assigned_player_ids
    with pytest.raises(ValueError, match="FIELD_VERSION"):
        TournamentEntryField.model_validate_json(field.model_dump_json(exclude={"main_reservation"}))


def test_review_must_be_complete_and_match_exact_applications():
    with pytest.raises(ValueError, match="RESERVATION_PENDING"):
        build_reserved_main_field(**_case())
    case = _resolved()
    with pytest.raises(ValueError, match="APPLICATIONS_CHANGED"):
        build_reserved_main_field(**dict(case, applications=case["applications"][:-1]))


def test_withdrawn_reservation_requires_a_new_decision():
    case = _resolved()
    field = build_reserved_main_field(**case)
    with pytest.raises(ValueError, match="WITHDRAWAL_REQUIRES_REVIEW"):
        _repair(case, field, IDS[0], IDS[31])
    assert field == build_reserved_main_field(**case)


def test_main_and_q_withdrawals_backfill_without_displacing_reservations_and_enter_real_draw():
    case = _resolved()
    field = build_reserved_main_field(**case)
    revised = _repair(case, field, IDS[0], IDS[20])
    assert revised.main_reservation == field.main_reservation
    assert revised.base_field_fingerprint == field.fingerprint
    assert revised.direct_main_player_ids == IDS[1:20] + IDS[30:32]
    assert revised.qualification_player_ids == IDS[21:30] + IDS[32:39]
    assert not revised.below_qualification_cut_player_ids
    assert _repair(case, revised, IDS[0]) == revised
    wc = TournamentWildCardAuthorityBuilder.build(
        field=revised, field_sequence=2, command_id="synthetic-wc", original_wild_card_player_ids=WC,
    )
    inputs = TournamentDrawInputAuthorityBuilder.build(
        authority=case["authority"], field=revised, field_sequence=2, command_id="commit",
        draw_seed=1729, main_seed_count=8, qualification_seed_count=4,
        schema_version="tournament_draw_input_authority.v3", wild_card_authority=wc,
    )
    assert inputs.entry_field_fingerprint == revised.fingerprint
    assert set(inputs.direct_main_player_ids) == set(revised.direct_main_player_ids)
    assert set(inputs.wild_card_player_ids) == set(WC)
    draw = TournamentDrawAuthorityBuilder.build(draw_input=inputs, command_id="draw")
    assert_schedule_plan(draw, VECTORS[0])


def test_repair_rejects_stripped_or_displaced_reservation_proof():
    case = _resolved()
    field = build_reserved_main_field(**case)
    with pytest.raises(ValueError, match="FIELD_VERSION"):
        _repair(case, field.model_copy(update={"main_reservation": None}), IDS[0])
    stamp = field.main_reservation.model_copy(update={"assigned_player_ids": IDS[22:23]})
    with pytest.raises(ValueError, match="FIELD_SCOPE"):
        _repair(case, field.model_copy(update={"main_reservation": stamp}), IDS[0])


def test_later_repair_keeps_the_original_proof_and_rejects_new_reserved_withdrawal():
    case = _resolved()
    field = build_reserved_main_field(**case)
    once = _repair(case, field, IDS[0])
    twice = _repair(case, once, IDS[20])
    assert twice.base_field_fingerprint == once.fingerprint
    assert twice.main_reservation == once.main_reservation == field.main_reservation
    assert twice.withdrawn_player_ids == (IDS[0], IDS[20])
    with pytest.raises(ValueError, match="WITHDRAWAL_REQUIRES_REVIEW"):
        _repair(case, twice, IDS[30])
