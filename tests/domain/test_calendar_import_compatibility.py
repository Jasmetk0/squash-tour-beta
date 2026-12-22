"""Pure domain tests for Calendar import compatibility validation (Master §6.11)."""

from __future__ import annotations

import copy
import sys

import pytest

from beta_engine.domain.calendar.calendar_import_compatibility import (
    CALENDAR_EVENT_ENTITY_KIND,
    calendar_event_incompatibilities,
    saved_calendar_incompatibilities,
    validate_calendar_document_for_run_calendar,
    validate_calendar_entity_for_run_calendar,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.new_run_package_snapshot import snapshot_new_run_packages
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageEntity,
    PackageType,
)

pytestmark = pytest.mark.pr_critical


def _event_entity(entity_id: str, payload: dict) -> PackageEntity:
    return PackageEntity(
        source_entity_id=entity_id,
        entity_kind=CALENDAR_EVENT_ENTITY_KIND,
        entity_schema_version=1,
        scope="season_calendar",
        payload=payload,
    )


def _metadata_entity(total_season_weeks: int = 61, offset: int = 1) -> PackageEntity:
    return PackageEntity(
        source_entity_id="calendar.metadata",
        entity_kind="calendar.metadata.v1",
        entity_schema_version=1,
        scope="season_calendar",
        payload={
            "season": "2000/2001",
            "metadata": {
                "season": "2000/2001",
                "season_start_calendar_year": 2000,
                "season_start_year_week": offset,
                "total_season_weeks": total_season_weeks,
            },
            "validation_warnings": [],
            "validation_errors": [],
        },
    )


def _calendar_doc(package_id: str, entities: tuple[PackageEntity, ...]) -> CanonicalPackageDocument:
    return CanonicalPackageDocument(
        package_type=PackageType.CALENDAR,
        package_id=package_id,
        source_version=1,
        explicit_scope=("season_calendar",),
        entities=entities,
    )


def test_module_has_no_sqlalchemy_dependency():
    from pathlib import Path

    assert "beta_engine.domain.calendar.calendar_import_compatibility" in sys.modules
    module = sys.modules["beta_engine.domain.calendar.calendar_import_compatibility"]
    source = Path(module.__file__).read_text(encoding="utf-8")
    assert "sqlalchemy" not in source.lower()


@pytest.mark.parametrize(
    "calendar",
    [
        RunCalendar(30, 1, 2000, 2),
        RunCalendar(52, 1, 2000, 2),
        RunCalendar(52, 37, 2000, 2),
        RunCalendar(61, 1, 2000, 2),
        RunCalendar(61, 37, 2000, 2),
        RunCalendar(80, 1, 2000, 2),
        RunCalendar(80, 37, 2000, 2),
    ],
)
def test_exact_boundaries_1_and_w_are_accepted_and_0_and_w_plus_1_rejected(calendar):
    w = calendar.weeks_per_year
    for valid_week in (1, w):
        pos = calendar.season_to_calendar(0, valid_week)
        payload = {
            "event_id": f"e-{valid_week}",
            "season_week": valid_week,
            "start_season_week": valid_week,
            "end_season_week": valid_week,
            "year_week": pos.year_week,
            "duration_in_season_weeks": 1,
        }
        original = copy.deepcopy(payload)
        assert calendar_event_incompatibilities(payload, calendar) == ()
        assert payload == original

    for bad_week in (0, -1, w + 1):
        payload = {
            "event_id": f"bad-{bad_week}",
            "season_week": bad_week,
            "start_season_week": bad_week,
            "end_season_week": bad_week,
            "year_week": bad_week,
        }
        original = copy.deepcopy(payload)
        assert calendar_event_incompatibilities(payload, calendar) == (
            "end_season_week_out_of_range",
            "season_week_out_of_range",
            "start_season_week_out_of_range",
            "year_week_out_of_range",
        )
        # Never silently clamps, wraps, or mutates payload.
        assert payload == original


def test_legacy_week_checked_only_when_season_week_absent_or_none():
    w52 = RunCalendar(52, 1, 2000, 2)
    assert calendar_event_incompatibilities({"week": 52}, w52) == ()
    assert calendar_event_incompatibilities({"week": 53}, w52) == ("season_week_out_of_range",)
    assert calendar_event_incompatibilities({"season_week": None, "week": 58}, w52) == (
        "season_week_out_of_range",
    )
    assert calendar_event_incompatibilities({"season_week": 10, "week": 58}, w52) == ()
    assert calendar_event_incompatibilities({"season_week": None}, w52) == (
        "invalid_calendar_event_payload",
    )


def test_duration_overflow_is_detected_without_mutating():
    w52 = RunCalendar(52, 1, 2000, 2)
    w61 = RunCalendar(61, 37, 2000, 2)
    w80 = RunCalendar(80, 1, 2000, 2)

    fits_w52 = {"season_week": 51, "start_season_week": 51, "end_season_week": 52, "duration_in_season_weeks": 2}
    assert calendar_event_incompatibilities(fits_w52, w52) == ()

    overflow_w52 = {"season_week": 51, "start_season_week": 51, "duration_in_season_weeks": 3}
    assert calendar_event_incompatibilities(overflow_w52, w52) == ("duration_overflows_run_calendar",)
    assert calendar_event_incompatibilities(overflow_w52, w61) == ()

    implicit_start_overflow = {"season_week": 52, "duration_in_season_weeks": 2}
    assert calendar_event_incompatibilities(implicit_start_overflow, w52) == (
        "duration_overflows_run_calendar",
    )
    assert calendar_event_incompatibilities(implicit_start_overflow, w80) == ()

    assert calendar_event_incompatibilities({"start_season_week": 61, "duration_in_season_weeks": 1}, w61) == ()
    assert calendar_event_incompatibilities({"start_season_week": 61, "duration_in_season_weeks": 2}, w61) == (
        "duration_overflows_run_calendar",
    )


def test_fax_offset_37_year_weeks_remain_valid_on_w61_and_reject_out_of_range_on_w52():
    fax_w61 = RunCalendar(61, 37, 2000, 2)
    earth_w52 = RunCalendar(52, 1, 2000, 2)

    # SW1 on offset 37 maps to YW37; SW25 maps to YW61; SW26 maps to YW1; SW61 maps to YW36.
    sw1 = fax_w61.season_to_calendar(0, 1)
    sw25 = fax_w61.season_to_calendar(0, 25)
    sw26 = fax_w61.season_to_calendar(0, 26)
    sw61 = fax_w61.season_to_calendar(0, 61)
    assert (sw1.year_week, sw25.year_week, sw26.year_week, sw61.year_week) == (37, 61, 1, 36)

    for pos in (sw1, sw25, sw26, sw61):
        event = {"season_week": pos.season_week, "year_week": pos.year_week}
        assert calendar_event_incompatibilities(event, fax_w61) == ()

    # SW25 has season_week=25 (<=52) but year_week=61 (>52), so W52 rejects it.
    assert calendar_event_incompatibilities(
        {"season_week": sw25.season_week, "year_week": sw25.year_week}, earth_w52
    ) == ("year_week_out_of_range",)


@pytest.mark.parametrize(
    "bad_value",
    [True, False, 1.0, 10.5, "10", [], {}],
)
def test_bools_and_non_ints_are_rejected_for_week_and_duration_fields(bad_value):
    w52 = RunCalendar(52, 1, 2000, 2)
    assert calendar_event_incompatibilities({"season_week": bad_value}, w52) == (
        "season_week_out_of_range",
    )
    assert calendar_event_incompatibilities({"week": bad_value}, w52) == (
        "season_week_out_of_range",
    )
    assert calendar_event_incompatibilities({"start_season_week": bad_value}, w52) == (
        "start_season_week_out_of_range",
    )
    assert calendar_event_incompatibilities({"end_season_week": bad_value}, w52) == (
        "end_season_week_out_of_range",
    )
    assert calendar_event_incompatibilities({"year_week": bad_value}, w52) == (
        "year_week_out_of_range",
    )
    assert calendar_event_incompatibilities(
        {"season_week": 10, "duration_in_season_weeks": bad_value}, w52
    ) == ("invalid_calendar_event_payload",)


def test_non_mapping_payload_and_invalid_duration_and_inverted_range():
    w52 = RunCalendar(52, 1, 2000, 2)
    assert calendar_event_incompatibilities("not-a-dict", w52) == (  # type: ignore[arg-type]
        "invalid_calendar_event_payload",
    )
    assert calendar_event_incompatibilities(
        {"season_week": 10, "duration_in_season_weeks": 0}, w52
    ) == ("invalid_calendar_event_payload",)
    assert calendar_event_incompatibilities(
        {"season_week": 10, "duration_in_season_weeks": -2}, w52
    ) == ("invalid_calendar_event_payload",)
    assert calendar_event_incompatibilities(
        {"season_week": 10, "start_season_week": 20, "end_season_week": 15}, w52
    ) == ("invalid_week_range",)
    assert calendar_event_incompatibilities(
        {"season_week": 10, "start_season_week": 60, "end_season_week": 58}, w52
    ) == (
        "end_season_week_out_of_range",
        "invalid_week_range",
        "start_season_week_out_of_range",
    )


def test_metadata_and_non_calendar_entities_are_not_invalidated():
    w52 = RunCalendar(52, 1, 2000, 2)
    metadata = _metadata_entity(total_season_weeks=61, offset=37)
    assert validate_calendar_entity_for_run_calendar(metadata, w52) == ()

    world_entity = PackageEntity(
        source_entity_id="country-cze",
        entity_kind="world.country.v1",
        scope="world",
        payload={"season_week": 999},
    )
    assert validate_calendar_entity_for_run_calendar(world_entity, w52) == ()


def test_validate_calendar_document_handles_calendar_and_setup_documents():
    w52 = RunCalendar(52, 1, 2000, 2)
    w61 = RunCalendar(61, 37, 2000, 2)
    w80 = RunCalendar(80, 1, 2000, 2)
    w30 = RunCalendar(30, 1, 2000, 2)

    cal_doc = _calendar_doc(
        "calendar-2000-2001",
        (
            _metadata_entity(total_season_weeks=61),
            _event_entity("probe-w10", {"event_id": "probe-w10", "season_week": 10}),
            _event_entity("probe-w40", {"event_id": "probe-w40", "season_week": 40}),
            _event_entity("probe-w58", {"event_id": "probe-w58", "season_week": 58, "year_week": 58}),
            _event_entity("probe-w61", {"event_id": "probe-w61", "season_week": 61}),
        ),
    )

    assert validate_calendar_document_for_run_calendar(cal_doc, w52) == {
        "calendar-2000-2001/probe-w58": ("season_week_out_of_range", "year_week_out_of_range"),
        "calendar-2000-2001/probe-w61": ("season_week_out_of_range",),
    }
    assert validate_calendar_document_for_run_calendar(cal_doc, w61) == {}
    assert validate_calendar_document_for_run_calendar(cal_doc, w80) == {}
    assert validate_calendar_document_for_run_calendar(cal_doc, w30) == {
        "calendar-2000-2001/probe-w40": ("season_week_out_of_range",),
        "calendar-2000-2001/probe-w58": ("season_week_out_of_range", "year_week_out_of_range"),
        "calendar-2000-2001/probe-w61": ("season_week_out_of_range",),
    }

    world_doc = CanonicalPackageDocument(
        package_type=PackageType.WORLD,
        package_id="world-1",
        source_version=1,
        explicit_scope=("world",),
        entities=(
            PackageEntity(
                source_entity_id="c1",
                entity_kind="world.country.v1",
                scope="world",
                payload={"name": "CZE"},
            ),
        ),
    )
    setup_doc = CanonicalPackageDocument(
        package_type=PackageType.SETUP,
        package_id="setup-1",
        source_version=1,
        explicit_scope=("world", "season_calendar"),
        children=(world_doc, cal_doc),
    )
    assert validate_calendar_document_for_run_calendar(setup_doc, w52) == {
        "calendar-2000-2001/probe-w58": ("season_week_out_of_range", "year_week_out_of_range"),
        "calendar-2000-2001/probe-w61": ("season_week_out_of_range",),
    }
    assert validate_calendar_document_for_run_calendar(setup_doc, w80) == {}


def test_saved_state_reports_only_owned_events_outside_the_run_clock():
    document = CanonicalPackageDocument(
        package_type=PackageType.CALENDAR, package_id="calendar-2000-2001", source_version=1,
        provenance={"adapter": "test"}, explicit_scope=("season_calendar",),
        entities=tuple(
            PackageEntity(
                source_entity_id=f"probe-w{week}", entity_kind="calendar.event.v1",
                entity_schema_version=1, scope="season_calendar", payload={"season_week": week},
            )
            for week in (10, 58)
        ),
    )
    state = snapshot_new_run_packages((document,), "run", "branch")
    before = state.fingerprint
    assert saved_calendar_incompatibilities(None, RunCalendar(52, 1, 2000, 2)) == {}
    assert saved_calendar_incompatibilities(state, RunCalendar(61, 37, 2000, 2)) == {}
    assert saved_calendar_incompatibilities(state, RunCalendar(52, 1, 2000, 2)) == {
        "calendar-2000-2001/probe-w58": ("season_week_out_of_range",),
    }
    assert state.fingerprint == before
