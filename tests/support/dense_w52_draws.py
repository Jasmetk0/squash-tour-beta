"""Check Draw receipts against the saved source for the private W52 campaigns."""
import json

from beta_engine.domain.tournaments.draw_authority import TournamentDrawAuthority
from beta_engine.domain.tournaments.draw_input_authority import TournamentDrawInputAuthority
from tests.api.test_gen2_ordinary_template_full_fields import _allocation
from tests.support.ordinary_campaign_stage import _verify_major_inputs


def _check_players(slots, players, seeds, wild_cards):
    """Check individual identities, including global seed numbers across Q sections."""
    entrants = [slot for slot in slots if slot.entrant_kind == "player"]
    assert sorted(slot.player_id for slot in entrants) == sorted(players), "field membership"
    seeded = sorted((slot.seed_number, slot.player_id) for slot in entrants if slot.seed_number is not None)
    assert seeded == list(enumerate(seeds, 1)), "seed identity"
    cards = sorted(slot.player_id for slot in entrants if slot.entry_status == "wild_card")
    assert cards == sorted(wild_cards), "wild card identity"
    assert all(slot.entry_status in (None, "wild_card") for slot in entrants)


def _check_identity(raw, payload):
    """Compare the original receipt to the Saved commitment, before any later replacements."""
    frozen = TournamentDrawInputAuthority.model_validate_json(json.dumps(raw))
    draw = TournamentDrawAuthority.model_validate_json(json.dumps(payload))
    assert (draw.run_id, draw.branch_id, draw.event_id) == (frozen.run_id, frozen.branch_id, frozen.event_id)
    assert draw.draw_input_fingerprint == frozen.fingerprint, "draw commitment"
    main = draw.main.slots
    assert not any(slot.entrant_kind == "lucky_loser_placeholder" for slot in main)
    places = [slot.placeholder_id for slot in main if slot.entrant_kind == "qualifier_placeholder"]
    assert sorted(places) == sorted(frozen.qualifier_placeholder_ids), "qualifier identity"
    assert len(draw.main.bye_slot_indexes) == frozen.capacity.bye_slots
    _check_players(main, frozen.direct_main_player_ids + frozen.wild_card_player_ids,
                   frozen.main_seed_player_ids, frozen.wild_card_player_ids)
    qualifying = [slot for group in draw.qualification_brackets for slot in group.slots]
    assert all(slot.entrant_kind in ("player", "bye") for slot in qualifying)
    _check_players(qualifying, frozen.qualification_player_ids, frozen.qualification_seed_player_ids,
                   frozen.qualification_wild_card_player_ids)


def _check_brackets(draw, seeds, byes, sections, width):
    main = draw["main"]
    assert len(main["slots"]) == seeds * 4
    assert len(main["bye_slot_indexes"]) == byes
    assert sum(s.get("seed_number") is not None for s in main["slots"]) == seeds
    groups = draw["qualification_sections"]
    assert len(groups) == sections
    for part in groups:
        assert len(part["slots"]) == width and not part["bye_slot_indexes"]
        assert sum(s.get("seed_number") is not None for s in part["slots"]) == 2


def _check_masters(raw, receipt):
    direct = set(raw["direct_main_player_ids"])
    qualifying = set(raw["qualification_player_ids"])
    assert len(direct) == 49 and len(qualifying) == 28 and direct.isdisjoint(qualifying)
    assert not raw.get("wild_card_player_ids") and not raw.get("qualification_wild_card_player_ids")
    assert len(raw["main_seed_player_ids"]) == 16 and len(raw["qualification_seed_player_ids"]) == 14
    _check_brackets(receipt["draw"], seeds=16, byes=8, sections=7, width=4)


def _check_major(raw, receipt):
    main = _allocation(receipt["initial_wild_card_authority"], 8)
    qualification = _allocation(receipt["initial_qualification_wild_card_authority"], 8)
    assert main.isdisjoint(qualification)
    assert main == set(raw["wild_card_player_ids"])
    assert qualification == set(raw["qualification_wild_card_player_ids"])
    _check_brackets(receipt["draw"], seeds=32, byes=0, sections=16, width=8)


def check_draws(saved):
    assert saved["draw_receipts"].keys() == saved["draw_rankings"].keys()
    for eid, ranking in saved["draw_rankings"].items():
        receipt = saved["draw_receipts"][eid]
        binding = receipt["binding"]
        raw = binding["draw_input"]
        # A phased Draw binds a composite ranking. The receipt's Main
        # publication alone is only the full reference for the major.
        assert raw["event_id"] == eid
        assert receipt["adopted_source_plan_fingerprint"] == binding["source_plan_fingerprint"]
        _check_identity(raw, receipt["draw"])
        if eid.endswith("-masters"):
            _check_masters(raw, receipt)
            print("Verified M56/Q28 and eight Main BYEs", eid, flush=True)
        if eid.endswith("-major"):
            _verify_major_inputs(raw, eid, ranking)
            _check_major(raw, receipt)
            print("Verified M128/Q128 and reserve WC in both phases", eid, flush=True)
