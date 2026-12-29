"""An original Main BYE occupies exactly one place across a frozen replacement."""
import pytest
from pydantic import ValidationError

from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthorityBuilder
from beta_engine.domain.tournaments.draw_input_authority import (
    TournamentDrawInputAuthority,
    TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity

pytestmark = pytest.mark.smoke


def _initial(original_byes, *, q_wc):
    capacity = TournamentEntryFieldCapacity(
        main_draw_size=8, qualification_draw_size=2, qualifier_spots=1, wild_card_slots=1,
        bye_slots=original_byes,
    )
    extra = dict(
        qualification_wild_card_authority_fingerprint="e" * 64,
        qualification_wild_card_player_ids=("qb",), qualification_wild_card_slot_count=1,
    ) if q_wc else {}
    return TournamentDrawInputAuthority(
        schema_version="tournament_draw_input_authority.v13" if q_wc else "tournament_draw_input_authority.v3",
        run_id="run", branch_id="branch", event_id="synthetic", committed_by_command_id="draw",
        draw_seed=1, field_sequence=1, capacity=capacity,
        tournament_ranking_authority_fingerprint="a" * 64, ranking_snapshot_fingerprint="b" * 64,
        entry_field_fingerprint="c" * 64, wild_card_authority_fingerprint="d" * 64,
        direct_main_player_ids=tuple("abcdef"[:6 - original_byes]), wild_card_player_ids=("wc",),
        qualification_player_ids=("qa", "qb"), qualifier_placeholder_ids=("Q1",), withdrawn_player_ids=(),
        main_seed_count=2, main_seed_player_ids=("a", "b"),
        qualification_seed_count=1, qualification_seed_player_ids=("qa",), **extra,
    )


def _fallback(original, withdrawn, *, alternate=None):
    return TournamentDrawInputAuthorityBuilder.build_frozen_ordinary_fallback(
        previous=original, command_id="fallback", withdrawn_player_id=withdrawn,
        replacement_source_authority_fingerprint="f" * 64, replacement_player_id=alternate,
        vacated_main_seed_number=None, create_bye=alternate is None,
    )


@pytest.mark.parametrize("original_byes", [0, 1])
@pytest.mark.parametrize("withdrawn,version", [("c", "v8"), ("wc", "v9")])
@pytest.mark.parametrize("q_wc", [False, True])
def test_one_withdrawal_creates_exactly_one_late_bye(original_byes, withdrawn, version, q_wc):
    first = _initial(original_byes, q_wc=q_wc)
    after = _fallback(first, withdrawn)
    assert after.schema_version == "tournament_draw_input_authority." + ("q_wc_repair.v1" if q_wc else version)
    assert after.capacity == first.capacity and after.late_bye_count == 1
    assert after.released_wild_card_slot_ordinals == ((1,) if withdrawn == "wc" else ())
    assert after.qualifier_placeholder_ids == first.qualifier_placeholder_ids
    assert TournamentDrawInputAuthority.model_validate_json(after.model_dump_json()) == after
    for wrong in (0, 2):
        changed = after.model_copy(update={"late_bye_count": wrong})
        with pytest.raises(ValidationError, match="preserve full Main physical occupancy"):
            TournamentDrawInputAuthority.model_validate_json(changed.model_dump_json())


@pytest.mark.parametrize("withdrawn", ["c", "wc"])
def test_an_original_bye_cannot_hide_a_missing_occupant(withdrawn):
    # Start with a valid full field and remove one direct entrant, replaced
    # by an initial BYE. Erasing the late BYE would leave only seven seats.
    after = _fallback(_initial(0, q_wc=False), withdrawn)
    changed = after.model_copy(update={
        "capacity": after.capacity.model_copy(update={"bye_slots": 1}),
        "direct_main_player_ids": after.direct_main_player_ids[:-1], "late_bye_count": 0,
    })
    with pytest.raises(ValidationError, match="preserve full Main physical occupancy"):
        TournamentDrawInputAuthority.model_validate_json(changed.model_dump_json())


@pytest.mark.parametrize("withdrawn", ["c", "wc"])
def test_filling_the_released_position_keeps_the_existing_bye(withdrawn):
    after = _fallback(_initial(1, q_wc=False), withdrawn, alternate="reserve")
    assert after.capacity.bye_slots == 1 and after.late_bye_count == 0
    assert after.direct_main_player_ids.count("reserve") == 1
    assert withdrawn not in after.direct_main_player_ids + after.wild_card_player_ids
    assert TournamentDrawInputAuthority.model_validate_json(after.model_dump_json()) == after


@pytest.mark.parametrize("original_byes", [0, 1])
def test_qualification_winner_vacancy_preserves_the_original_q_wc_place(original_byes):
    first = _initial(original_byes, q_wc=True)
    draw = TournamentDrawAuthorityBuilder.build(draw_input=first, command_id="draw")
    after = TournamentDrawInputAuthorityBuilder.build_lucky_loser_vacancy(
        previous=first, predecessor_draw=draw, command_id="vacancy", withdrawn_player_id="qa", placeholder_id="LL1",
        vacated_main_seed_number=None, vacated_qualifier_placeholder_id="Q1",
    )
    assert after.released_qualifier_placeholder_ids == ("Q1",)
    assert after.lucky_loser_placeholder_ids == ("LL1",)
    assert after.qualification_wild_card_player_ids == first.qualification_wild_card_player_ids == ("qb",)
    assert after.capacity == first.capacity and not after.late_bye_count
    assert TournamentDrawInputAuthority.model_validate_json(after.model_dump_json()) == after
    with pytest.raises(ValidationError, match="physical occupancy"):
        changed = after.model_copy(update={"released_qualifier_placeholder_ids": ()})
        TournamentDrawInputAuthority.model_validate_json(changed.model_dump_json())
    with pytest.raises(ValueError, match="predecessor Draw/Input binding mismatch"):
        TournamentDrawInputAuthorityBuilder.build_lucky_loser_vacancy(
            previous=after, predecessor_draw=draw, command_id="vacancy2", withdrawn_player_id="c",
            placeholder_id="LL2", vacated_main_seed_number=None,
        )
    with pytest.raises(ValueError, match="Released Q-placeholder identities must be unique"):
        TournamentDrawInputAuthorityBuilder.build_lucky_loser_vacancy(
            previous=after, command_id="vacancy2", withdrawn_player_id="qb",
            placeholder_id="LL2", vacated_main_seed_number=None, vacated_qualifier_placeholder_id="Q1",
        )
