"""Verify the Saved ATP side of the private W52 reference check for 2000 and 2001.

The other eight Main windows stay on the operator's machine. No method in this
module loads a source file, installs an Edition or grants sporting approval.
"""
from beta_engine.application.atp_historical_calendar_adapter import CALENDAR_SETUP_ID
from beta_engine.application.atp_historical_calendar_source import CALENDAR_ID
from beta_engine.application.atp_reference_package_adapter import CATEGORY_ID, SERIES_ID
from beta_engine.application.atp_sporting_package_adapter import SPORTING_PACKAGE_ID
from beta_engine.domain.run_packages import PackageType, canonical_hash

SETUP = "05f76b81ba739669adb44a4ef0916bd85938e2497ebd3a7a8f165e35ba7b97e6"
CALENDAR = "fe56af88fc4481678fe883c0ab4e7fa876a3ab28ae0507b1e28014cc221ac112"
ATP_WINDOWS = "90859cdcea768120cc2eb3f0994ffc2b2d22b704f4554e45c884cbf6b9965e64"
ATP_DATES = "0b02c6cfd1dbb2c93c7c2bb10757b539c510751b1d2d1f3517cc336d8b63ef90"
# Reviewed source versions of this diagnostic only. Previous Saved calendars
# remain readable through the standard annual projection.
CHILDREN = (
    (CATEGORY_ID, PackageType.CATEGORY, 1, 11, "679b83170ddd82b99a59c3862ccf4af50a7147eefc0586506c70f9ae98a73e6f"),
    (SERIES_ID, PackageType.SERIES, 1, 164, "1cd8641f6da102df0a0e212a4cdf44b94052f46cc2c65a2adaa77b89322e27da"),
    (CALENDAR_ID, PackageType.CALENDAR, 1, 2444, CALENDAR),
    (SPORTING_PACKAGE_ID, PackageType.CATEGORY, 6, 23, "7a1f826b294356ef67f95023128c3f9c2a0b0c7ef1f14e9dd99b609e4eff0004"),
)


def projection_digest(rows):
    """Canonical identity of every event and its own W52 window, regardless of input order."""
    windows = [{key: row[key] for key in ("id", "year", "category", "weeks")} for row in rows]
    return canonical_hash(sorted(windows, key=lambda row: row["id"]))


def verify_atp_windows(rows):
    if projection_digest(rows) != ATP_WINDOWS:
        raise ValueError("Saved ATP dates do not reproduce the pinned W52 projection")


def verify_atp_dates(intervals):
    if canonical_hash(sorted(intervals, key=lambda row: row["id"])) != ATP_DATES:
        raise ValueError("The original ATP dates or W52 review flags have changed")


def _saved_setup(state):
    versions = {(v.package_id, v.source_version): v for v in state.package_versions}
    setup = versions.get((CALENDAR_SETUP_ID, 7))
    frozen = tuple(f"{name}@{version}:{digest}" for name, _, version, _, digest in CHILDREN)
    if (not setup or setup.package_type != PackageType.SETUP or setup.source_fingerprint != SETUP
            or setup.frozen_child_versions != frozen):
        raise ValueError("This W52 comparison needs the pinned ATP Calendar Setup v7")
    selected = set()
    for package_id, kind, version, count, fingerprint in CHILDREN:
        child = versions.get((package_id, version))
        items = [e for e in state.entities if e.source_package_id == package_id]
        if (not child or child.package_type != kind or child.source_fingerprint != fingerprint
                or len(items) != count or len(child.applied_entity_ids) != count
                or {e.source_entity_id for e in items} != set(child.applied_entity_ids)
                or any(e.provenance != "package" or e.source_package_version != version
                       or e.source_package_fingerprint != fingerprint
                       or e.content_fingerprint != e.source_baseline_fingerprint for e in items)):
            raise ValueError(f"Missing, changed or partial W52 source {package_id}")
        selected.update(f"{package_id}/{e.source_entity_id}" for e in items)
    if len(setup.applied_entity_ids) != len(selected) or set(setup.applied_entity_ids) != selected:
        raise ValueError("Incomplete W52 Setup selection")


def saved_w52_reference(*, state, calendar, mapping, report):
    if (calendar.start_year, calendar.weeks_per_year, calendar.season_start_year_week) != (2000, 52, 1) or (
        calendar.season_count < 3
    ):
        raise ValueError("The W52 milestone starts in 2000/W01 and needs room for S3 W1")
    if (report["selected_atp_years"] != [2000, 2001] or report.get("outside_horizon") != []
            or report.get("source_tour_bindings", {}).get("verified_occurrences") != 2407):
        raise ValueError("Select both complete ATP seasons with verified Tour bindings")
    _saved_setup(state)
    if (mapping.get("source_origin") != "immutable_saved_run_package_state.v1"
            or mapping.get("source_only_no_sporting_authority") is not True
            or mapping.get("saved_source_state_fingerprint") != state.fingerprint
            or mapping.get("saved_calendar_package_fingerprint") != CALENDAR
            or report.get("source_mapping_fingerprint") != canonical_hash(mapping)):
        raise ValueError("The W52 mapping must come from the same immutable Saved ATP source")
    bindings = report["source_tour_bindings"]["selected_occurrences"]
    if len(bindings) != 130 or set(bindings) != {event["source_identity"] for event in report["events"]}:
        raise ValueError("The W52 comparison needs exactly the selected ATP Tour bindings")
    rows = [{
        "id": event["source_identity"], "year": event["atp_season_year"],
        "category": bindings[event["source_identity"]]["category_id"],
        "weeks": [week["season_week"] for week in event["run_weeks"]],
    } for event in report["events"]]
    verify_atp_windows(rows)
    verify_atp_dates({
        "id": event["source_identity"], "start": event["source_start_date"],
        "end": event["source_end_date"], "flags": event["review_flags"],
    } for event in report["events"])
    profiles = {e.source_entity_id for e in state.entities if e.source_package_id == SPORTING_PACKAGE_ID}
    if profiles.intersection(bindings):
        raise ValueError("Changed W52 sporting coverage needs a new review")
    return {
        "schema_version": "atp_w52_reference.v1",
        "setup_fingerprint": SETUP,
        "saved_source_state_fingerprint": mapping["saved_source_state_fingerprint"],
        "saved_calendar_package_fingerprint": mapping["saved_calendar_package_fingerprint"],
        "atp_windows_sha256": ATP_WINDOWS,
        "atp_profiles_in_scope": 0, "historical_edition_credit": 0,
        "rights_verified": False, "sporting_approval_verified": False,
    }
