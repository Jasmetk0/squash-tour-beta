"""Existing standard and padded Q/Main shapes in one automatic native portfolio."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import PADDED_KIND, PaddedPortfolioEdition, reviewed_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


def mixed_document(clock):
    raw = reviewed_package(clock).model_dump(mode="json")
    row = raw["entities"][1]
    row.update(entity_kind=PADDED_KIND, entity_schema_version=2)
    row["payload"].update(
        schema_version=PADDED_KIND,
        geometry={"main_entrants": 13, "qualification_entrants": 12, "qualifier_spots": 4},
        qualification_slots=[5, 6], main_slots=[7, 8, 9, 10],
        point_table={
            "champion": 100, "finalist": 60, "semifinal": 30, "quarterfinal": 15, "round_of_16": 8,
            "qualification_winner": 7, "qualification_final": 2, "qualification_semifinal": 1,
        },
    )
    for item in raw["entities"]:
        item["payload"]["tuning"].update(
            baseline_bias=2, main_quality_target=0.0, qualification_quality_target=0.0,
        )
    return CanonicalPackageDocument.model_validate(raw)


def test_padded_portfolio_member_requires_exact_version_and_existing_geometry():
    clock = RunCalendar.from_metadata(NativeScenario().calendar)
    doc = mixed_document(clock)
    source = _read_edition_document(doc.entities, clock, doc.explicit_scope)
    standard, padded = source.editions
    assert not isinstance(standard, PaddedPortfolioEdition)
    assert isinstance(padded, PaddedPortfolioEdition)
    assert source.population == 21
    assert padded.shape.main_byes == 3 and padded.shape.qualification_section_capacity == 4
    raw = doc.model_dump(mode="json")
    raw["entities"][1]["entity_schema_version"] = 1
    bad = CanonicalPackageDocument.model_validate(raw)
    with pytest.raises(ValueError, match="exact versioned"):
        _read_edition_document(bad.entities, clock, bad.explicit_scope)
    raw = doc.model_dump(mode="json")
    raw["entities"][1]["payload"]["geometry"]["main_entrants"] = 14
    bad = CanonicalPackageDocument.model_validate(raw)
    with pytest.raises(ValueError, match="Unsupported configured Q/Main geometry"):
        _read_edition_document(bad.entities, clock, bad.explicit_scope)


@pytest.mark.pr_critical
def test_actual_mixed_automatic_portfolio_preserves_padded_draw_and_real_results(tmp_path):
    scenario = NativeScenario(population=72)
    clock = RunCalendar.from_metadata(scenario.calendar)
    doc = mixed_document(clock)
    source, db = tmp_path / "source.json", tmp_path / "mixed.sqlite"
    source.write_text(doc.model_dump_json(), encoding="utf-8")
    args = ("create", db, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", "72", "--seed", "802",
            "--year", "2030", "--weeks", "52", "--offset", "1", "--seasons", "2")
    preview = run_cli(*args)
    career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    source.unlink()
    a, b = [item.source_entity_id for item in doc.entities]
    with career.serve() as tour:
        for week in range(1, 8):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        due = tour.view()["pending_auto_entry"]
        assert due["stage"] == "draw" and due["edition_id"] == b
        reviewed = tour.review("resolve-live-entry", due["command_id"], data=due["data"])
        receipt = tour.execute(reviewed)
        assert receipt["entry"]["outcome"] == "drawn"
        assert len(receipt["approved_field"]["direct_main_player_ids"]) == 9
        assert len(receipt["approved_field"]["qualification_player_ids"]) == 12
        draw = receipt["draw"]
        assert draw["algorithm_version"] == "padded_qualification_sections.v3"
        assert draw["main"]["bracket_size"] == 16 and len(draw["main"]["bye_slot_indexes"]) == 3
        assert len(draw["qualification_sections"]) == 4
        assert all(q["bracket_size"] == 4 and len(q["bye_slot_indexes"]) == 1
                   for q in draw["qualification_sections"])
        saved_draw = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == saved_draw["saved_head_revision_id"]
        tour.step("transition", "open-mixed-play")
        tour.save()
        for slot in range(1, 11):
            assert tour.view()["next_slot"]["number"] == slot
            tour.step("next-slot", f"match-slot-{slot}")
            tour.save()
        for eid in (a, b):
            tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
            tour.save()
        tour.step("transition", "publish-mixed-results")
        published = tour.save()
    for eid, expected_matches, expected_results in ((a, 6, 7), (b, 20, 21)):
        evidence = published["edition_evidence"][eid]
        assert len(evidence["matches"]) == expected_matches
        assert all(row["rally_count"] for row in evidence["matches"])
        assert len(evidence["results"]) == expected_results
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
    assert career.audit()["head"] == published["saved_head_revision_id"]
