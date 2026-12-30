"""An original Main BYE occupies exactly one place across a frozen replacement."""
import pytest
from pydantic import ValidationError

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


@pytest.mark.parametrize("entrants,physical", [(3, 4), (4, 4), (5, 8), (7, 8), (8, 8)])
@pytest.mark.parametrize("alternate", [None, "reserve"])
def test_q_winner_replacement_then_wc_release_preserves_each_seat(entrants, physical, alternate):
    capacity = TournamentEntryFieldCapacity.for_main_entrant_count(
        main_entrant_count=entrants, qualification_draw_size=2, qualifier_spots=1, wild_card_slots=1,
    )
    assert (capacity.main_draw_size, capacity.bye_slots) == (physical, physical - entrants)
    seeds = ("a",) if physical == 4 else ("a", "b")
    first = _initial(0, q_wc=False).model_copy(update={
        "capacity": capacity, "direct_main_player_ids": tuple("abcdef"[:entrants - 2]),
        "main_seed_count": len(seeds), "main_seed_player_ids": seeds,
    })
    original = TournamentDrawInputAuthority.model_validate_json(first.model_dump_json())

    def release_q(previous, replacement, source):
        return TournamentDrawInputAuthorityBuilder.build_frozen_ordinary_fallback(
            previous=previous, command_id="release-q", withdrawn_player_id="qa",
            vacated_qualifier_placeholder_id="Q1", vacated_main_seed_number=None,
            replacement_source_authority_fingerprint=source * 64, replacement_player_id=replacement,
            create_bye=replacement is None,
        )

    q = release_q(original, alternate, "1")
    assert q.schema_version == "tournament_draw_input_authority.v8"
    assert q.direct_main_player_ids == original.direct_main_player_ids + ((alternate,) if alternate else ())
    assert q.wild_card_player_ids == ("wc",)
    with pytest.raises(ValueError, match="already released"):
        release_q(q, None, "2")
    with pytest.raises(ValueError, match="already active"):
        release_q(original, "qb", "3")

    wc = _fallback(q, "wc")
    assert wc.schema_version == "tournament_draw_input_authority.v9"
    assert wc.released_wild_card_slot_ordinals == (1,)
    assert not wc.wild_card_player_ids
    with pytest.raises(ValueError, match="one active"):
        _fallback(wc, "wc")
    for step, late in ((q, int(alternate is None)), (wc, 1 + int(alternate is None))):
        assert step.capacity == capacity
        assert step.released_qualifier_placeholder_ids == step.qualifier_placeholder_ids == ("Q1",)
        assert step.qualification_player_ids == original.qualification_player_ids
        assert step.late_bye_count == late
        assert len(step.direct_main_player_ids + step.wild_card_player_ids) == entrants - late
        assert TournamentDrawInputAuthority.model_validate_json(step.model_dump_json()).fingerprint == step.fingerprint
        duplicate = step.model_copy(update={"released_qualifier_placeholder_ids": ("Q1", "Q1")})
        with pytest.raises(ValidationError, match="must be unique"):
            TournamentDrawInputAuthority.model_validate_json(duplicate.model_dump_json())


@pytest.mark.parametrize("withdrawn", ["c", "wc"])
def test_filling_the_released_position_keeps_the_existing_bye(withdrawn):
    after = _fallback(_initial(1, q_wc=False), withdrawn, alternate="reserve")
    assert after.capacity.bye_slots == 1 and after.late_bye_count == 0
    assert after.direct_main_player_ids.count("reserve") == 1
    assert withdrawn not in after.direct_main_player_ids + after.wild_card_player_ids
    assert TournamentDrawInputAuthority.model_validate_json(after.model_dump_json()) == after
