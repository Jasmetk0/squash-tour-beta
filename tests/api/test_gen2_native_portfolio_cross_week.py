"""Automatic Entry with real cross-week Qualification and ordinary play."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import (
    CROSS_KIND, CrossWeekPortfolioEdition, _check_pair, reviewed_package,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.support.gen2_http import full_view, run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


def cross_document(clock, *, overlap=False):
    raw = reviewed_package(clock).model_dump(mode="json")

    def at(week):
        return {"calendar": clock.to_metadata(), "season_index": 0, "week": week}

    row = raw["entities"][1]
    row.update(entity_kind=CROSS_KIND, entity_schema_version=3)
    row["payload"].update(
        schema_version=CROSS_KIND, qualification_week=at(9), week=at(10),
        qualification_slots=[1, 2] if overlap else [5, 6], main_slots=[1, 2],
    )
    for item in raw["entities"]:
        item["payload"]["tuning"].update(
            baseline_bias=2, main_quality_target=0.0, qualification_quality_target=0.0,
        )
    return CanonicalPackageDocument.model_validate(raw)


def test_cross_week_portfolio_checks_first_play_and_actual_overlapping_week():
    clock = RunCalendar.from_metadata(NativeScenario().calendar)
    doc = cross_document(clock)
    a, b = _read_edition_document(doc.entities, clock, doc.explicit_scope).editions
    assert isinstance(b, CrossWeekPortfolioEdition)
    assert b.first_play.week == 9 and b.week.week == 10
    assert b.draw_week.week == 8
    assert _check_pair(a, {"same-player"}, b, {"same-player"}) is None
    conflict = cross_document(clock, overlap=True)
    a2, b2 = _read_edition_document(conflict.entities, clock, conflict.explicit_scope).editions
    # The terminal play weeks differ, but the B Qualification collides with A.
    with pytest.raises(ValueError, match="share potential match slots"):
        _check_pair(a2, {"same-player"}, b2, {"same-player"})
    raw = doc.model_dump(mode="json")
    raw["entities"][1]["payload"]["draw_week"] = raw["entities"][1]["payload"]["qualification_week"]
    bad = CanonicalPackageDocument.model_validate(raw)
    with pytest.raises(ValueError, match="reviewed notice, entry, commitment, draw and play"):
        _read_edition_document(bad.entities, clock, bad.explicit_scope)


@pytest.mark.pr_critical
def test_actual_cross_week_automatic_portfolio_plays_qualification_and_main(tmp_path):
    scenario = NativeScenario(population=48)
    clock = RunCalendar.from_metadata(scenario.calendar)
    doc = cross_document(clock)
    src, db = tmp_path / "source.json", tmp_path / "cross.sqlite"
    src.write_text(doc.model_dump_json(), encoding="utf-8")
    args = ("create", db, "--edition-package", src, "--name", scenario.name,
            "--world", "official_fax_world", "--players", "48", "--seed", "802",
            "--year", "2030", "--weeks", "52", "--offset", "1", "--seasons", "2")
    preview = run_cli(*args)
    career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    src.unlink()
    a, b = [item.source_entity_id for item in doc.entities]
    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        for slot in range(1, 5):
            assert tour.view()["next_slot"]["number"] == slot
            tour.step("next-slot", f"ordinary-slot-{slot}")
            tour.save()
        tour.step("confirm-result", "confirm-ordinary", edition_id=a)
        tour.save()
        blocked = tour.review("transition", "cannot-skip-qualification", expected=409)
        assert "cross_week_qualification_incomplete" in str(blocked)
        for slot in (5, 6):
            assert tour.view()["next_slot"]["number"] == slot
            tour.step("next-slot", f"cross-qualification-{slot}")
            tour.save()
        tour.step("transition", "publish-ordinary-open-cross-main")
        main_week = full_view(tour.url, overview=tour.save())
        evidence_a = main_week["edition_evidence"][a]
        assert len(evidence_a["matches"]) == 6 and len(evidence_a["results"]) == 7
        assert all(m["rally_count"] for m in evidence_a["matches"])
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == main_week["saved_head_revision_id"]
        for slot in (1, 2):
            assert tour.view()["next_slot"]["number"] == slot
            tour.step("next-slot", f"cross-main-{slot}")
            tour.save()
        tour.step("confirm-result", "confirm-cross", edition_id=b)
        tour.save()
        tour.step("transition", "publish-cross")
        published = full_view(tour.url, overview=tour.save())
    evidence_b = published["edition_evidence"][b]
    assert len(evidence_b["matches"]) == 6 and len(evidence_b["results"]) == 7
    assert all(m["rally_count"] for m in evidence_b["matches"])
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
    assert career.audit()["head"] == published["saved_head_revision_id"]
