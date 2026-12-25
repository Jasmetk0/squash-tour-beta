"""Admission, nomination and seed order each have a separate authority."""
import pytest

from beta_engine.domain.tournaments.draw_input_authority import (
    QualificationSeedRule, TEMPLATE_DRAW, TournamentDrawInputAuthorityBuilder,
)
from beta_engine.domain.tournaments.entry_field import TournamentEntryFieldCapacity, TournamentEntryFieldResolver
from beta_engine.domain.tournaments.qualification_wild_card_authority import build_qualification_wild_cards
from beta_engine.domain.tournaments.wild_card_authority import TournamentWildCardAuthorityBuilder
from tests.domain.test_phase_rankings import cut, example

pytestmark = pytest.mark.pr_critical


def _case():
    source = example()
    policy = source.entry.policy.model_copy(update={"schema_version": "phase_rankings.v2", "revision": 2})
    entry = source.entry.model_copy(update={"policy": policy})
    pubs = source.model_copy(update={"entry": entry})
    apps, _ = cut(entry)
    capacity = TournamentEntryFieldCapacity(main_draw_size=4, qualification_draw_size=4,
                                            qualifier_spots=2, wild_card_slots=1)
    field = TournamentEntryFieldResolver.build_initial(authority=entry, applications=apps, capacity=capacity)
    main = TournamentWildCardAuthorityBuilder.build(
        field=field, command_id="commit", field_sequence=1,
        original_wild_card_player_ids=("A",), reserve_wild_card_player_ids=("G",),
    )
    q = build_qualification_wild_cards(
        field=field, main_wild_cards=main, field_sequence=1, command_id="commit", slot_count=1,
        original_player_ids=("F",), reserve_player_ids=("G", "C", "B"), unavailable_nominee_ids=("C",),
    )
    rule = QualificationSeedRule(policy="template-count.v2", edition_id=entry.event_id, template_id="four",
                                 revision=1, format_fingerprint="e"*64, seed_count=2, wild_cards=1)
    return dict(authority=pubs, field=field, command_id="commit", field_sequence=1, draw_seed=44,
                schema_version=TEMPLATE_DRAW, qualification_seed_rule=rule, main_seed_count=None,
                qualification_seed_count=None, wild_card_authority=main, qualification_wild_card_authority=q)


def test_two_reserves_then_reseed_only_the_admitted_field():
    args = _case()
    field, q = args["field"], args["qualification_wild_card_authority"]
    assert field.direct_main_player_ids == ("A",)
    assert args["wild_card_authority"].active_wild_card_player_ids == ("G",)
    assert q.active_player_ids == ("B",)
    assert q.slots[0].reserve_ordinal == 3 and q.slots[0].released_because_direct_acceptance
    assert q.qualification_player_ids == ("F", "E", "D", "B")
    result = TournamentDrawInputAuthorityBuilder.build(**args)
    assert result.wild_card_player_ids == ("G",)
    assert result.qualification_wild_card_player_ids == ("B",)
    assert result.qualification_player_ids == ("F", "B", "D", "E")
    assert result.qualification_seed_player_ids == ("F", "B")
    assert result == TournamentDrawInputAuthorityBuilder.build(**args)


def test_phase_nominations_reject_substitution_and_unfilled_slots():
    args = _case()
    main, q = args["wild_card_authority"], args["qualification_wild_card_authority"]
    invalid = (
        dict(command_id="later"),
        dict(qualification_wild_card_authority=q.model_copy(update={"resolved_by_command_id": "other"})),
        dict(wild_card_authority=main.model_copy(update={"resolved_by_command_id": "other"})),
        dict(qualification_wild_card_authority=q.model_copy(update={"qualification_player_ids": ("F","B","D","E")})),
        dict(qualification_wild_card_authority=None, wild_card_authority=None),
        dict(authority=example()),
    )
    for changes in invalid:
        with pytest.raises(ValueError):
            TournamentDrawInputAuthorityBuilder.build(**{**args, **changes})
    empty = build_qualification_wild_cards(
        field=args["field"], main_wild_cards=main, field_sequence=1, command_id="commit", slot_count=1,
        original_player_ids=("F",), reserve_player_ids=("G",),
    )
    with pytest.raises(ValueError, match="All reserved Qualification WC slots"):
        TournamentDrawInputAuthorityBuilder.build(**dict(args, qualification_wild_card_authority=empty))


def test_main_only_rebuilds_the_adjusted_pool_before_applying_seed_order():
    args = _case()
    args.update(qualification_wild_card_authority=None,
                qualification_seed_rule=args["qualification_seed_rule"].model_copy(update={"wild_cards": 0}))
    draw = TournamentDrawInputAuthorityBuilder.build(**args)
    assert draw.wild_card_player_ids == ("G",)
    assert draw.qualification_player_ids == ("F", "C", "D", "E")
    main = args["wild_card_authority"]
    args["wild_card_authority"] = main.model_copy(update={"adjusted_qualification_player_ids": ("F", "D", "C", "E")})
    with pytest.raises(ValueError):
        TournamentDrawInputAuthorityBuilder.build(**args)


def test_qualification_only_uses_the_pool_left_by_direct_main_admissions():
    args = _case()
    entry = args["authority"].entry
    apps, _ = cut(entry)
    capacity = TournamentEntryFieldCapacity(main_draw_size=4, qualification_draw_size=4, qualifier_spots=2)
    field = TournamentEntryFieldResolver.build_initial(authority=entry, applications=apps, capacity=capacity)
    assert field.direct_main_player_ids == ("A", "C")
    q = build_qualification_wild_cards(
        field=field, main_wild_cards=None, field_sequence=1, command_id="commit", slot_count=1,
        original_player_ids=("B",), reserve_player_ids=(),
    )
    args.update(field=field, wild_card_authority=None, qualification_wild_card_authority=q)
    draw = TournamentDrawInputAuthorityBuilder.build(**args)
    assert draw.qualification_wild_card_player_ids == ("B",)
    assert draw.qualification_player_ids == ("F", "B", "E", "G")


def test_ll_never_defaults_to_one_of_four_ambiguous_publications():
    pubs = _case()["authority"]
    with pytest.raises(ValueError, match="LL_EXPLICIT_RANKING_ROLE_REQUIRED"):
        pubs.lucky_loser_publication()
    for role, expected in (("main_entry", pubs.entry.main), ("qualification_entry", pubs.entry.qualification),
                           ("main_seed", pubs.main_seed), ("qualification_seed", pubs.qualification_seed)):
        policy = pubs.entry.policy.model_copy(update={"lucky_loser_reference": role})
        selected = pubs.model_copy(update={"entry": pubs.entry.model_copy(update={"policy": policy})})
        assert selected.lucky_loser_publication() == expected
        assert selected.fingerprint != pubs.fingerprint
        assert selected.ranking_snapshot_fingerprint == pubs.ranking_snapshot_fingerprint
