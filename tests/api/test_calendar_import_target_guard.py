"""Source and generic Calendar import on disposable HTTP/SQLite Runs."""

from __future__ import annotations

from copy import deepcopy

import pytest

from beta_engine.application.season_calendar_service import SeasonCalendarRegistry
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackagePreview
from beta_engine.domain.tournaments.models import (
    SeasonCalendar,
    SeasonCalendarEvent,
    SeasonCalendarMetadata,
)
from tests.api.test_saved_revision_history_api import ApiServer, _request


pytestmark = pytest.mark.pr_critical
PACKAGE = "calendar-2000-2001"
EARLY = PACKAGE + "/cup-10"
LATE = PACKAGE + "/cup-58"
METADATA = PACKAGE + "/calendar.metadata"
CLOCK = RunCalendar(52, 1, 2000, 2)


def _source():
    events = [
        SeasonCalendarEvent(
            event_id=f"cup-{number}", template_id="independent-cup",
            season="2000/2001", season_week=number, calendar_year=2000, year_week=number,
            host_country="CZE", region="Europe", main_draw_size=2, ranking_status="unranked",
        )
        for number in (10, 58)
    ]
    metadata = SeasonCalendarMetadata(
        season="2000/2001", season_start_calendar_year=2000, season_start_year_week=1,
        total_season_weeks=61, event_count=2, dry_run=False,
    )
    calendar = SeasonCalendar(season="2000/2001", events=events, metadata=metadata)
    return SeasonCalendarRegistry(calendars_by_season={"2000/2001": calendar})


@pytest.fixture
def target(tmp_path):
    source = tmp_path / "source.json"
    frozen = _source().model_dump_json()
    source.write_text(frozen, encoding="utf-8")
    db = f"sqlite:///{tmp_path / 'calendar-dates.db'}"
    server = ApiServer(database_url=db)
    server.app.state.season_calendar_registry_path = source
    with server:
        clock = CLOCK.to_metadata()
        clock.pop("schema_version")
        status, run = _request("POST", server.base_url + "/run-containers", {
            "display_name": "Review Calendar dates", "calendar": clock,
        })
        assert status == 201, run
        branch = f"/{run['run_id']}/branches/{run['viewer_branch_id']}"
        path = "/admin/runs" + branch + "/packages"
        yield db, path, server.base_url + path, server.base_url + "/run-containers" + branch
    assert source.read_text(encoding="utf-8") == frozen


def _preview(base, request=None):
    status, data = _request("POST", base + "/preview", request)
    assert status == 200, data
    preview = PackagePreview.model_validate({k: v for k, v in data.items() if k != "preview_fingerprint"})
    assert preview.preview_fingerprint == data["preview_fingerprint"]
    return data


def _confirm(base, preview, *, command="apply", **choices):
    return _request("POST", base + "/confirm", {
        "command_id": command,
        "expected_head_revision_id": preview["saved_head_revision_id"],
        "expected_draft_version": preview["draft_version"],
        "expected_state_fingerprint": preview["current_state_fingerprint"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        **choices,
    })


def _source_path(base):
    return base + "/source-calendar/2000-2001"


def test_invalid_date_blocks_only_selected_scope_and_partial_can_be_completed(target):
    _, _, packages, branch = target
    base = _source_path(packages)
    before = _request("GET", branch + "/working-draft")
    preview = _preview(base)
    assert preview["invalid"] == [LATE]
    assert set(preview["additions"]) == {METADATA, EARLY}
    conflict = preview["calendar_dates"][LATE]
    assert (conflict["original_week"], conflict["target_weeks_per_year"]) == (58, 52)
    assert conflict["blocker"] and conflict["target_year_week"] is None
    assert _confirm(base, preview)[0] == 409
    assert _request("GET", branch + "/working-draft") == before
    assert _request("GET", packages)[1]["state"] is None
    status, partial = _confirm(base, preview, selected_entities=[METADATA, EARLY])
    assert status == 200, partial
    assert {row["source_entity_id"] for row in partial["state"]["entities"]} == {"cup-10", "calendar.metadata"}
    edit = {"calendar_weeks": {LATE: 51}}
    follow = _preview(base, edit)
    assert follow["invalid"] == [] and follow["conflicts"] == []
    status, applied = _confirm(base, follow, command="complete", selected_entities=[LATE], **edit)
    assert status == 200, applied
    assert len(applied["state"]["entities"]) == 3


def test_explicit_correction_is_pinned_retriable_and_survives_reopen(target):
    db, path, packages, branch = target
    base = _source_path(packages)
    edit = {"calendar_weeks": {LATE: 52}}
    preview = _preview(base, edit)
    original = CanonicalPackageDocument.model_validate(preview["document"])
    assert preview["document"] == _preview(base)["document"]
    review = preview["calendar_dates"][LATE]
    assert review["explicit"] and review["blocker"] is None
    assert (review["original_week"], review["target_week"], review["target_year_week"]) == (58, 52, 52)
    assert _confirm(base, preview, calendar_weeks={LATE: 51})[0] == 409
    assert _confirm(base, preview, selected_entities=[EARLY], **edit)[0] == 409
    status, result = _confirm(base, preview, **edit)
    assert status == 200, result
    assert _confirm(base, preview, **edit)[1]["already_applied"]
    assert _confirm(base, preview, calendar_weeks={LATE: 51})[0] == 409
    event = next(e for e in result["state"]["entities"] if e["source_entity_id"] == "cup-58")
    assert event["source_package_fingerprint"] == original.source_fingerprint
    assert event["provenance"] == "manual"
    assert set(_preview(base, edit)["unchanged"]) == {METADATA, EARLY, LATE}
    status, saved = _request("POST", branch + "/working-draft/save", {
        "expected_draft_version": result["draft_version"],
    })
    assert status == 201, saved
    with ApiServer(database_url=db) as reopened:
        status, projection = _request("GET", reopened.base_url + path + "/calendar/" + PACKAGE)
        assert status == 200, projection
        events = {e["event_id"]: e for e in projection["calendar"]["events"]}
        assert events["cup-10"]["season_week"] == 10
        assert {events["cup-58"][key] for key in (
            "week", "season_week", "year_week", "start_season_week", "end_season_week",
        )} == {52}


def test_unknown_noninteger_and_out_of_bounds_choices_do_not_apply(target):
    base = _source_path(target[2])
    for key in (METADATA, PACKAGE + "/missing"):
        assert _request("POST", base + "/preview", {"calendar_weeks": {key: 10}})[0] == 409
    for value in (True, 1.5, "52"):
        assert _request("POST", base + "/preview", {"calendar_weeks": {LATE: value}})[0] == 422
    for week in (0, 53):
        choices = {"calendar_weeks": {LATE: week}}
        preview = _preview(base, choices)
        assert preview["invalid"] == [LATE]
        assert _confirm(base, preview, **choices)[0] == 409


def test_setup_cannot_bypass_date_review_and_must_preserve_duration(target):
    packages = target[2]
    leaf = _preview(_source_path(packages))["document"]
    payload = next(e["payload"] for e in leaf["entities"] if e["source_entity_id"] == "cup-58")
    payload.update(duration_in_season_weeks=2, end_season_week=59)
    doc = {"package_type": "Setup", "package_id": "test-setup", "source_version": 1,
           "explicit_scope": ["calendar"], "children": [leaf]}
    for weeks in ({}, {LATE: 52}):
        body = {"document": doc, "calendar_weeks": weeks}
        preview = _preview(packages, body)
        assert preview["invalid"] == [LATE]
        assert _confirm(packages, preview, **body)[0] == 409
    body = {"document": doc, "calendar_weeks": {LATE: 51}}
    preview = _preview(packages, body)
    assert preview["calendar_dates"][LATE]["target_end_week"] == 52
    status, result = _confirm(packages, preview, **body)
    assert status == 200, result


def test_main_and_qualification_must_close_before_moved_play(target):
    packages = target[2]
    doc = deepcopy(_preview(_source_path(packages))["document"])
    event = next(e["payload"] for e in doc["entities"] if e["source_entity_id"] == "cup-58")
    event.update(qualification_draw_size=4, qualifier_spots=1)
    body = {"document": doc, "calendar_weeks": {LATE: 52}}
    assert _preview(packages, body)["invalid"] == [LATE]
    timing = {"main_open": {"calendar": CLOCK.to_metadata(), "season_index": 0, "week": 50}}
    event["event_level_overrides"]["entry_timing"] = timing
    late = _preview(packages, body)
    assert late["invalid"] == [LATE]
    assert _confirm(packages, late, **body)[0] == 409
    timing["main_open"]["week"] = 49
    valid = _preview(packages, body)
    assert valid["invalid"] == []
    dates = valid["calendar_dates"][LATE]["dependencies"]
    assert (dates["main_close"]["week"], dates["qualification_close"]["week"]) == (50, 51)
    assert _confirm(packages, valid, **body)[0] == 200


def test_source_offset_is_not_lost_when_the_event_only_records_season_week(target):
    packages = target[2]
    doc = _preview(_source_path(packages))["document"]
    for row in doc["entities"]:
        if row["source_entity_id"] == "calendar.metadata":
            row["payload"]["metadata"]["season_start_year_week"] = 37
        else:
            row["payload"].update(calendar_year=None, year_week=None)
    preview = _preview(packages, {"document": doc})
    assert set(preview["invalid"]) == {EARLY, LATE}
    original = preview["calendar_dates"][EARLY]
    assert (original["original_year_week"], original["target_year_week"]) == (46, 10)
    body = {"document": doc, "calendar_weeks": {EARLY: 10}}
    follow = _preview(packages, body)
    assert follow["invalid"] == [LATE]
    status, result = _confirm(packages, follow, selected_entities=[METADATA, EARLY], **body)
    assert status == 200, result
    copied = next(row for row in result["state"]["entities"] if row["source_entity_id"] == "cup-10")
    assert copied["payload"]["year_week"] == 10


def test_a_dependent_item_cannot_be_accepted_while_its_date_target_is_invalid(target):
    packages = target[2]
    doc = _preview(_source_path(packages))["document"]
    early = next(row for row in doc["entities"] if row["source_entity_id"] == "cup-10")
    early["references"] = [{
        "source_package_id": PACKAGE, "source_entity_id": "cup-58",
        "expected_entity_kind": "calendar.event.v1",
    }]
    preview = _preview(packages, {"document": doc})
    assert EARLY + "->" + LATE + ":incompatible_reference" in preview["conflicts"]
    status, _ = _confirm(packages, preview, document=doc, selected_entities=[METADATA, EARLY])
    assert status == 409
    assert _request("GET", packages)[1]["state"] is None


@pytest.mark.parametrize("change", [{"season_week": 70, "start_season_week": 70, "end_season_week": 70},
                                    {"host_country": "CZ"}, {"event_id": "renamed"}, {"week": 9}])
def test_one_unreadable_event_blocks_only_itself(target, change):
    packages = target[2]
    doc = _preview(_source_path(packages))["document"]
    next(e["payload"] for e in doc["entities"] if e["source_entity_id"] == "cup-58").update(change)
    for weeks in ({}, {LATE: 51}):
        body = {"document": doc, "calendar_weeks": weeks}
        preview = _preview(packages, body)
        assert preview["invalid"] == [LATE] and EARLY in preview["additions"]
        assert preview["conflicts"] == [LATE + ":incompatible_run_calendar"]
        assert preview["calendar_dates"][LATE]["blocker"]
        assert _confirm(packages, preview, **body)[0] == 409
    preview = _preview(packages, {"document": doc})
    status, result = _confirm(packages, preview, document=doc, selected_entities=[METADATA, EARLY])
    assert status == 200, result


@pytest.mark.parametrize("change", [{}, {"season": "2050/2051", "calendar_year": 2050}])
def test_event_in_another_package_type_gets_the_same_review(target, change):
    packages = target[2]
    leaf = _preview(_source_path(packages))["document"]
    event = next(e for e in leaf["entities"] if e["source_entity_id"] == "cup-10")
    event["payload"].update(change or {"year_week": 46})
    doc = {"package_type": "Category", "package_id": "side-package", "source_version": 1,
           "explicit_scope": leaf["explicit_scope"], "entities": [event]}
    preview = _preview(packages, {"document": doc})
    assert preview["invalid"] == ["side-package/cup-10"]
    assert _confirm(packages, preview, document=doc)[0] == 409
