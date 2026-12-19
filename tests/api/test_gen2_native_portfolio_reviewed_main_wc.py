"""General Main WC/RWC uses canonical allocation, actual play, and exact Saved replay."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.configured_qmain import (
    GeneralConfiguredQMainGeometry, REVIEWED_MAIN_WC_OVERRIDE,
)
from beta_engine.domain.tournaments.fax_reference_bracket_topology import build_configured_qmain_topology
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import REVIEWED_WC_KIND
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_native_initial_wild_cards import (
    ORDINARY_WC, RELEASED_NOMINEE, FIRST_RESERVE, SECOND_RESERVE,
)
from tests.api.test_gen2_native_portfolio_general_geometry import general_document
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer


def reviewed_document(clock, shape, *, multi_week):
    raw = general_document(clock, shape, multi_week=multi_week).model_dump(mode="json")
    row, = raw["entities"]
    row.update(entity_kind=REVIEWED_WC_KIND, entity_schema_version=6)
    row["payload"].update(
        schema_version=REVIEWED_WC_KIND,
        reviewed_initial_main_wild_cards={
            "schema_version": "reviewed_initial_main_wild_cards.v1",
            "nominees": [ORDINARY_WC, RELEASED_NOMINEE],
            "reserve_order": [FIRST_RESERVE, SECOND_RESERVE],
            "explicitly_available": [ORDINARY_WC, FIRST_RESERVE, SECOND_RESERVE],
            "explicitly_unavailable": [RELEASED_NOMINEE],
            "operator_label": "Generated test reviewer",
            "audit_reason": "Two explicit WC allocations; one unavailable nomination",
        },
    )
    return CanonicalPackageDocument.model_validate(raw)


@pytest.mark.parametrize("key", [(24, 16, 4), (28, 18, 6), (64, 32, 8)])
def test_reviewed_main_wc_geometry_keeps_real_capacity_and_rejects_tampering(key):
    shape = GeneralConfiguredQMainGeometry(
        main_entrants=key[0], qualification_entrants=key[1], qualifier_spots=key[2])
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    doc = reviewed_document(clock, shape, multi_week=True)
    spec, = _read_edition_document(doc.entities, clock, doc.explicit_scope).editions
    event = spec.source_event()
    topology = build_configured_qmain_topology(event)
    assert event.wild_cards == topology.main.wild_card_slots == 2
    assert topology.main.direct_main_slots == shape.main_entrants - shape.qualifier_spots - 2
    assert topology.main.unplaced_byes == shape.main_byes
    assert topology.actual_match_count_if_fully_played == shape.population - 1
    assert event.points_table_complete
    for overrides in (
        {k: v for k, v in event.event_level_overrides.items() if k != REVIEWED_MAIN_WC_OVERRIDE},
        {**event.event_level_overrides, REVIEWED_MAIN_WC_OVERRIDE: 1},
        {**event.event_level_overrides, REVIEWED_MAIN_WC_OVERRIDE: True},
    ):
        with pytest.raises(ValueError):
            build_configured_qmain_topology(event.model_copy(update={"event_level_overrides": overrides}))


@pytest.mark.pr_critical
def test_actual_two_main_wc_slots_and_reserve_release_in_large_dated_edition(tmp_path):
    shape = GeneralConfiguredQMainGeometry(main_entrants=24, qualification_entrants=16, qualifier_spots=4)
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    doc = reviewed_document(clock, shape, multi_week=True)
    spec, = _read_edition_document(doc.entities, clock, doc.explicit_scope).editions
    source, db = tmp_path / "source.json", tmp_path / "reviewed.sqlite"
    source.write_text(doc.model_dump_json(), encoding="utf-8")
    args = ("create", db, "--edition-package", source, "--name", "W61 review",
            "--world", "official_fax_world", "--players", "96", "--seed", "802",
            "--year", "2030", "--weeks", "61", "--offset", "37", "--seasons", "2")
    preview = run_cli(*args)
    career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    source.unlink()
    with career.serve() as tour:
        for week in range(1, 8):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        due = tour.view()["pending_auto_entry"]
        assert due["stage"] == "draw"
        receipt = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        authority = receipt["initial_wild_card_authority"]
        slots = authority["slots"]
        assert len(slots) == 2
        assert slots[1]["source"] == "reserve_wc"
        assert slots[1]["active_player_id"] in (FIRST_RESERVE, SECOND_RESERVE)
        field = receipt["approved_field"]
        assert len(field["direct_main_player_ids"]) == 18
        assert len(authority["adjusted_qualification_player_ids"]) == 16
        actual = {slot["active_player_id"] for slot in slots}
        assert len(actual) == 2 and None not in actual
        assert RELEASED_NOMINEE not in actual
        assert not actual & set(authority["adjusted_qualification_player_ids"])
        assert not actual & set(field["direct_main_player_ids"])
        assert {slot["player_id"] for slot in receipt["draw"]["main"]["slots"]
                if slot.get("entry_status") == "wild_card"} == actual
        tour.save()
        tour.step("transition", "open-play")
        opened = tour.save()
    schedule = spec.schedule()
    for week in range(9, spec.week.week + 1):
        with career.serve() as tour:
            assert tour.view()["saved_head_revision_id"] == opened["saved_head_revision_id"]
            for pos in (*schedule.qualification, *schedule.main):
                if pos.week.week == week:
                    tour.step("next-slot", f"play-w{week}-s{pos.slot}")
                    tour.save()
            if week == spec.week.week:
                tour.step("confirm-result", "confirm-reviewed", edition_id=spec.edition_id)
                tour.save()
            tour.step("transition", f"open-w{week+1}")
            opened = tour.save()
    evidence = opened["edition_evidence"][spec.edition_id]
    assert len(evidence["matches"]) == 35
    assert len(evidence["results"]) == 36
    results = {row["player_id"]: row for row in evidence["results"]}
    for pid in actual:
        assert results[pid]["main_points"] > 0
        assert results[pid]["qualification_points"] == 0
    assert RELEASED_NOMINEE not in results
    with career.serve() as tour:
        assert tour.view()["edition_evidence"][spec.edition_id] == evidence
    assert career.audit()["head"] == opened["saved_head_revision_id"]
