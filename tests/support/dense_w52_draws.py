"""Check Draw receipts against the saved source for the private W52 campaigns."""
from tests.api.test_gen2_concurrent_template_seats import _editions
from tests.api.test_gen2_ordinary_template_full_fields import _allocation
from tests.support.ordinary_campaign_stage import _first_draw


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
    rows = _editions(saved)
    for eid, ranking in saved["draw_rankings"].items():
        receipt = saved["draw_receipts"][eid]
        binding = rows[eid]["canonical_binding"]
        raw = binding["draw_input"]
        # A phased Draw binds a composite ranking. The receipt's Main
        # publication alone is only the full reference for the major.
        assert raw["event_id"] == eid
        assert receipt["adopted_source_plan_fingerprint"] == binding["source_plan_fingerprint"]
        if eid.endswith("-masters"):
            _check_masters(raw, receipt)
            print("Verified M56/Q28 and eight Main BYEs", eid, flush=True)
        if eid.endswith("-major"):
            _first_draw(saved, eid, ranking)
            _check_major(raw, receipt)
            print("Verified M128/Q128 and reserve WC in both phases", eid, flush=True)
