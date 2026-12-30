"""L5 Saved and root Replay of a frozen Main repair with an original BYE."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.configured_qmain import GeneralConfiguredQMainGeometry
from beta_engine.experiment_gen2.native_entry_portfolio import REVIEWED_WC_KIND
from tests.api.test_gen2_l5_post_draw_repair_e2e import _RepairOptions, _repair_payload
from tests.api.test_gen2_native_portfolio_general_geometry import general_document
from tests.support.gen2_native_qmain import complete_match_hashes, players_in
from tests.support.wc_reserve_authority_support import (
    NativeCareerConfig, advance_to_draw_week, create_native_career, snapshot_sqlite_state,
)


def _edition(view):
    row, = view["state"]["editions"]
    return row


def _document(version):
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    shape = GeneralConfiguredQMainGeometry(main_entrants=7, qualification_entrants=4, qualifier_spots=2)
    doc = general_document(clock, shape, multi_week=False)
    if version == "v8":
        return doc
    raw = doc.model_dump(mode="json")
    row, = raw["entities"]
    row.update(entity_kind=REVIEWED_WC_KIND, entity_schema_version=6)
    # Eligible in this generated W61 world (seed 802, 32 players).
    nominee = "P-2030-GER-0005"
    row["payload"].update(
        schema_version=REVIEWED_WC_KIND,
        reviewed_initial_main_wild_cards={
            "schema_version": "reviewed_initial_main_wild_cards.v1",
            "nominees": [nominee], "reserve_order": [], "explicitly_available": [nominee],
            "operator_label": "Synthetic reviewer", "audit_reason": "No reserves for frozen Main WC",
        },
    )
    return CanonicalPackageDocument.model_validate(raw)


def _assert_frozen_repair(version, before, saved, result, withdrawn, losers):
    original = before["canonical_binding"]["draw_input"]
    repaired = _edition(saved)["canonical_binding"]["draw_input"]
    assert repaired["schema_version"] == "tournament_draw_input_authority." + version
    assert repaired["capacity"] == original["capacity"]
    after = _edition(saved)["draw"]
    assert after == result["draw"]
    assert before["draw"]["qualification_sections"] == after["qualification_sections"]
    initial = before["draw"]["main"]
    final = after["main"]
    assert initial["nodes"] == final["nodes"]
    assert initial["qualifier_placeholder_slots"] == final["qualifier_placeholder_slots"]
    assert "released_qualifier_placeholder_ids" not in repaired
    assert initial["bracket_size"] == final["bracket_size"] == 8
    assert len(initial["bye_slot_indexes"]) == 1
    (old, replacement), = [(a, b) for a, b in zip(initial["slots"], final["slots"], strict=True) if a != b]
    assert old["player_id"] == withdrawn
    assert replacement["slot_index"] == old["slot_index"]
    if version == "v8":
        assert result["entry"]["repair_kinds"] == ["frozen_ordinary_fallback"]
        assert repaired["late_bye_count"] == 1
        assert replacement["entrant_kind"] == "bye"
        assert final["bye_slot_indexes"] == sorted(initial["bye_slot_indexes"] + [old["slot_index"]])
    else:
        assert result["entry"]["repair_kinds"] == ["lucky_loser_vacancy", "lucky_loser_fill"]
        assert repaired["released_wild_card_slot_ordinals"] == [1]
        assert replacement["entry_status"] == "lucky_loser"
        # Frozen ranking 7 precedes 9 for the two defeated Q finalists.
        assert losers == {"P-2030-HUN-0004", "P-2030-POL-0005"}
        assert replacement["player_id"] == "P-2030-HUN-0004"
        assert repaired["lucky_loser_player_ids"] == [replacement["player_id"]]
        assert "late_bye_count" not in repaired
        assert final["bye_slot_indexes"] == initial["bye_slot_indexes"]


@pytest.mark.smoke
@pytest.mark.parametrize("version", ["v8", "v9"])
def test_saved_original_bye_restart_and_replay(tmp_path, version):
    career = create_native_career(tmp_path, _document(version), "initial-bye", config=NativeCareerConfig(players=32))
    with career.serve() as tour:
        advance_to_draw_week(tour)
        due = tour.view()["pending_auto_entry"]
        receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        assert receipt["entry"]["outcome"] == "drawn"
        tour.save()
        tour.step("transition", "open-play")
        tour.save()
        qualification = tour.step("next-slot", "play-q")
        assert len(set(qualification["match_ids"])) == 2
        played = tour.save()
    q_ids = qualification["match_ids"]
    original_logs = complete_match_hashes(career, played["saved_head_revision_id"], q_ids)
    with career.serve() as tour:
        before = _edition(played)
        original = before["canonical_binding"]["draw_input"]
        assert original["capacity"]["bye_slots"] == 1
        # Both Q winners feed the first Main round. The original BYE belongs to a seed.
        q_field = set(original["qualification_player_ids"])
        losers = q_field - players_in(played["next_slot"]["matches"])
        assert len(q_field) == 4 and len(losers) == 2
        if version == "v8":
            withdrawn = original["direct_main_player_ids"][-1]
            unavailable = tuple(sorted(losers))
        else:
            withdrawn, = original["wild_card_player_ids"]
            unavailable = ()
        options = _RepairOptions(q_window=None, unavailable=unavailable)
        payload = _repair_payload(receipt["entry"]["edition_id"], withdrawn, options)
        result = tour.step("resolve-live-entry", "main-withdrawal", data=payload)
        assert result["entry"]["outcome"] == "repaired"
        saved = tour.save()
        _assert_frozen_repair(version, before, saved, result, withdrawn, losers)
    snapshot = snapshot_sqlite_state(career)
    with career.serve() as tour:
        reopened = tour.view()
        assert reopened["saved_head_revision_id"] == saved["saved_head_revision_id"]
        assert reopened["tour_fingerprint"] == saved["tour_fingerprint"]
        assert reopened["checkpoint_fingerprint"] == saved["checkpoint_fingerprint"]
        assert _edition(reopened) == _edition(saved)
        assert reopened["next_slot"] == saved["next_slot"]
        refused = tour.review("resolve-live-entry", "duplicate-withdrawal", data=payload, expected=409)
        assert "not active in the current Main Draw" in str(refused)
    assert snapshot_sqlite_state(career) == snapshot
    audit = career.audit()
    assert audit["steps"] == audit["revisions"] == len(snapshot.revisions) - 1
    assert audit["head"] == saved["saved_head_revision_id"]
    assert complete_match_hashes(career, audit["head"], q_ids) == original_logs
    assert snapshot_sqlite_state(career) == snapshot
