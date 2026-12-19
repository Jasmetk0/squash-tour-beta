"""Actual W61 four-week explicit schedule using the automatic native portfolio."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.domain.tournaments.configured_qmain import (
    EXPLICIT_SCHEDULE_KEY, EXPLICIT_SCHEDULE_VERSION, cross_week_source_schedule,
)
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import (
    EXPLICIT_KIND, ExplicitSchedulePortfolioEdition,
)
from tests.api.test_gen2_native_portfolio_cross_week import cross_document
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer


def explicit_document(clock):
    raw = cross_document(clock).model_dump(mode="json")

    def at(week):
        return {"calendar": clock.to_metadata(), "season_index": 0, "week": week}

    def pos(week, slot):
        return {"week": at(week), "slot": slot}

    row = raw["entities"][1]
    row.update(entity_kind=EXPLICIT_KIND, entity_schema_version=4)
    row["payload"].pop("qualification_week")
    row["payload"].update(
        schema_version=EXPLICIT_KIND,
        week=at(12),
        qualification_slots=[5],
        main_slots=[1, 1, 1],
        geometry={"main_entrants": 8, "qualification_entrants": 4,
                  "qualifier_spots": 2, "main_seed_count": 2},
        point_table={"champion": 100, "finalist": 60, "semifinal": 30,
                     "quarterfinal": 15, "qualification_winner": 7,
                     "qualification_final": 2},
        round_schedule={
            "schema_version": "knockout_run_round_schedule.v1",
            "calendar": clock.to_metadata(),
            "qualification": [pos(9, 5)],
            "main": [pos(10, 1), pos(11, 1), pos(12, 1)],
        },
    )
    return CanonicalPackageDocument.model_validate(raw)


def test_explicit_schedule_owns_dates_geometry_and_version():
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    doc = explicit_document(clock)
    a, b = _read_edition_document(doc.entities, clock, doc.explicit_scope).editions
    assert isinstance(b, ExplicitSchedulePortfolioEdition)
    assert b.first_play.week == 9 and b.week.week == 12
    event = b.source_event()
    assert event.duration_in_season_weeks == 4
    assert (event.start_season_week, event.end_season_week) == (9, 12)
    assert event.event_level_overrides[EXPLICIT_SCHEDULE_KEY] == EXPLICIT_SCHEDULE_VERSION
    assert cross_week_source_schedule(event) == b.schedule()

    # An old source cannot silently acquire the expanded admission.
    old = event.model_copy(update={"event_level_overrides": {
        k: v for k, v in event.event_level_overrides.items() if k != EXPLICIT_SCHEDULE_KEY
    }})
    with pytest.raises(ValueError, match="W52 pilot"):
        cross_week_source_schedule(old)
    with pytest.raises(ValueError, match="frozen Edition dates"):
        cross_week_source_schedule(event.model_copy(update={"duration_in_season_weeks": 2}))
    for field, value in (("main_slots", [1, 2, 1]), ("week", b.first_play.model_dump(mode="json"))):
        bad = doc.model_dump(mode="json")
        bad["entities"][1]["payload"][field] = value
        edited = CanonicalPackageDocument.model_validate(bad)
        with pytest.raises(ValueError, match="exact slots"):
            _read_edition_document(edited.entities, clock, edited.explicit_scope)


@pytest.mark.pr_critical
def test_actual_w61_four_week_edition_preserves_rounds_ranking_and_history(tmp_path):
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    doc = explicit_document(clock)
    src, db = tmp_path / "source.json", tmp_path / "four-week.sqlite"
    src.write_text(doc.model_dump_json(), encoding="utf-8")
    args = ("create", db, "--edition-package", src, "--name", "W61 explicit rounds",
            "--world", "official_fax_world", "--players", "48", "--seed", "802",
            "--year", "2030", "--weeks", "61", "--offset", "37", "--seasons", "2")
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
        tour.review("transition", "cannot-skip-q", expected=409)
        assert tour.view()["next_slot"]["number"] == 5
        tour.step("next-slot", "cross-qualification")
        tour.save()
        tour.step("transition", "open-main-w10")
        opened = tour.save()
        assert len(opened["edition_evidence"][a]["matches"]) == 6
    for week in (10, 11, 12):
        with career.serve() as tour:
            assert tour.view()["saved_head_revision_id"] == opened["saved_head_revision_id"]
            assert tour.view()["next_slot"]["number"] == 1
            if week < 12:
                refusal = tour.review("transition", f"cannot-skip-main-{week}", expected=409)
                assert "cross_week_qualification_incomplete" in str(refusal)
            tour.step("next-slot", f"cross-main-{week}")
            tour.save()
            if week == 12:
                tour.step("confirm-result", "confirm-cross", edition_id=b)
                tour.save()
            tour.step("transition", f"open-w{week+1}")
            opened = tour.save()
    evidence = opened["edition_evidence"][b]
    assert len(evidence["matches"]) == 9 and len(evidence["results"]) == 10
    assert all(row["rally_count"] for row in evidence["matches"])
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == opened["saved_head_revision_id"]
        assert cold["edition_evidence"][b] == evidence
    assert career.audit()["head"] == opened["saved_head_revision_id"]
