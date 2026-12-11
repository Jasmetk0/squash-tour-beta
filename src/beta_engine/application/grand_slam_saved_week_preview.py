"""Read-only W52 projection of an independently saved Grand Slam calendar."""

from dataclasses import asdict

from beta_engine.application.atp_earth_week_mapping import map_one
from beta_engine.domain.calendar.run_calendar import CALENDAR_SCHEMA_VERSION, RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument, PackageType, RunPackageState


GRAND_SLAM_CALENDAR_ID = "calendar-grand-slams"
GRAND_SLAM_OCCURRENCE_KIND = "tennis.grand_slam.occurrence.reference.v1"
GRAND_SLAM_SERIES = frozenset({
    "grand_slam_australian_open",
    "grand_slam_roland_garros",
    "grand_slam_wimbledon",
    "grand_slam_us_open",
})


def _require_w52(calendar: RunCalendar) -> None:
    if calendar.schema_version != CALENDAR_SCHEMA_VERSION or calendar.weeks_per_year != 52:
        raise ValueError("Grand Slam preview requires an explicit Earth W52 Run Calendar")


def _project_window(calendar: RunCalendar, occurrence_id: str, payload: dict) -> dict:
    series_id = payload.get("series_id")
    if not isinstance(series_id, str) or series_id not in GRAND_SLAM_SERIES:
        raise ValueError(f"Unknown Grand Slam series: {occurrence_id}")
    projected = map_one(
        season_year=payload.get("reference_year"),
        series_id=series_id,
        start_date=payload.get("start_date"),
        end_date=payload.get("end_date"),
        year_source_status="archive_main_window",
    )
    if projected["source_identity"] != occurrence_id:
        raise ValueError(f"Grand Slam occurrence identity disagrees: {occurrence_id}")
    run_weeks = []
    for week in projected["mapped_year_weeks"]:
        position = calendar.calendar_to_season(week["calendar_year"], week["year_week"])
        if position is None:
            raise ValueError(f"Grand Slam window outside Run horizon: {occurrence_id}")
        run_weeks.append(asdict(position))
    return {
        "source_identity": occurrence_id,
        "source_series_id": series_id,
        "source_archive_year": projected["atp_season_year"],
        "source_start_date": projected["original_start_date"],
        "source_end_date": projected["original_end_date"],
        "source_finish_iso_week": projected["source_finish_iso_week"],
        "mapping_rule": projected["mapping_rule"],
        "run_weeks": run_weeks,
    }


def preview_grand_slam_setup_weeks(
    *, calendar: RunCalendar, document: CanonicalPackageDocument
) -> list[dict]:
    """Verify the exact source's Main windows before staging a Setup."""
    _require_w52(calendar)
    if document.package_type != PackageType.SETUP or len(document.children) != 3 or {
        child.package_type for child in document.children
    } != {PackageType.CATEGORY, PackageType.SERIES, PackageType.CALENDAR}:
        raise ValueError("Grand Slam Setup requires Category, Series and Calendar")
    if any(
        not part.explicit_scope or any(
            not scope.startswith("tennis.grand_slam.") for scope in part.explicit_scope
        )
        for part in (document, *document.children)
    ) or any(
        not child.entities or any(
            not entity.scope.startswith("tennis.grand_slam.") or
            not entity.entity_kind.startswith("tennis.grand_slam.")
            for entity in child.entities
        ) for child in document.children
    ):
        raise ValueError("Grand Slam Setup contains an incompatible reference scope")
    source = next(child for child in document.children if child.package_type == PackageType.CALENDAR)
    if source.package_id != GRAND_SLAM_CALENDAR_ID or GRAND_SLAM_OCCURRENCE_KIND not in source.explicit_scope:
        raise ValueError("Grand Slam Setup has an incompatible Calendar Package")
    events = []
    for entity in source.entities:
        if (
            entity.entity_kind != GRAND_SLAM_OCCURRENCE_KIND or
            entity.scope != GRAND_SLAM_OCCURRENCE_KIND or entity.entity_schema_version != 1
        ):
            raise ValueError(f"Incompatible Grand Slam occurrence: {entity.source_entity_id}")
        events.append(_project_window(calendar, entity.source_entity_id, entity.payload))
    return sorted(events, key=lambda event: (event["source_start_date"], event["source_identity"]))


def preview_saved_grand_slam_weeks(
    *, calendar: RunCalendar, state: RunPackageState
) -> dict:
    """Map archived Main windows without creating or changing sporting Editions."""
    _require_w52(calendar)

    versions = [
        version
        for version in state.package_versions
        if version.package_id == GRAND_SLAM_CALENDAR_ID
    ]
    if not versions:
        raise ValueError("Grand Slam Calendar Package is not in the Saved Revision")
    version = max(versions, key=lambda version: version.source_version)
    if (
        version.package_type != PackageType.CALENDAR
        or GRAND_SLAM_OCCURRENCE_KIND not in version.document_explicit_scope
    ):
        raise ValueError("Saved Grand Slam Calendar Package has an incompatible type or scope")

    entities = [
        entity for entity in state.entities
        if entity.source_package_id == GRAND_SLAM_CALENDAR_ID
    ]
    if not entities or {entity.source_entity_id for entity in entities} != set(version.applied_entity_ids):
        raise ValueError("Saved Grand Slam Calendar does not match the selected source snapshot")

    events = []
    for entity in entities:
        if (
            entity.entity_kind != GRAND_SLAM_OCCURRENCE_KIND
            or entity.scope != GRAND_SLAM_OCCURRENCE_KIND
            or entity.entity_schema_version != 1
            or entity.source_package_version != version.source_version
            or entity.provenance != "package"
            or entity.source_baseline_fingerprint != entity.content_fingerprint
        ):
            raise ValueError(f"Incompatible Saved Grand Slam occurrence: {entity.source_entity_id}")
        events.append(_project_window(calendar, entity.source_entity_id, entity.payload))

    events.sort(key=lambda event: (event["source_start_date"], event["source_identity"]))
    return {
        "schema_version": "grand_slam_saved_run_week_preview.v1",
        "calendar": calendar.to_metadata(),
        "source_package": {
            "package_id": version.package_id,
            "source_version": version.source_version,
            "source_fingerprint": version.source_fingerprint,
        },
        "source_reference_only": True,
        "events": events,
    }
