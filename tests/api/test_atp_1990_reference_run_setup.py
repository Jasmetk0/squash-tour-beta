"""Historical W52 Run setup through the existing ATP reference package APIs."""

from collections import Counter
from urllib.parse import quote

import pytest

from beta_engine.application.atp_historical_calendar_adapter import CALENDAR_SETUP_ID
from beta_engine.application.grand_slam_saved_week_preview import (
    GRAND_SLAM_CALENDAR_ID,
    GRAND_SLAM_OCCURRENCE_KIND,
)
from test_simulation_api import ApiServer, _request


pytestmark = pytest.mark.pr_critical


# Source-only Main windows from the #1903 archive inventory at 4174cc99.
# Dates are archive bounds. Qualification and nominal round timing are separate evidence.
GRAND_SLAM_MAIN_WINDOWS = (
    (1990, "grand_slam_australian_open", "1990-01-15", "1990-01-28", 3),
    (1990, "grand_slam_roland_garros", "1990-05-28", "1990-06-10", 22),
    (1990, "grand_slam_wimbledon", "1990-06-25", "1990-07-08", 26),
    (1990, "grand_slam_us_open", "1990-08-27", "1990-09-09", 35),
    (1991, "grand_slam_australian_open", "1991-01-14", "1991-01-27", 3),
    (1991, "grand_slam_roland_garros", "1991-05-27", "1991-06-09", 22),
    (1991, "grand_slam_wimbledon", "1991-06-24", "1991-07-07", 26),
    (1991, "grand_slam_us_open", "1991-08-26", "1991-09-08", 35),
)


def _grand_slam_reference_fixture():
    """Test-only source with independent category, series and calendar packages."""
    kinds = {
        "Category": "tennis.grand_slam.category.test_reference.v1",
        "Series": "tennis.grand_slam.series.test_reference.v1",
        "Calendar": GRAND_SLAM_OCCURRENCE_KIND,
    }
    ids = {kind: f"test_grand_slam_{kind.lower()}" for kind in kinds}
    ids["Calendar"] = GRAND_SLAM_CALENDAR_ID

    def entity(kind, key, payload, references=()):
        return {
            "source_entity_id": key, "entity_kind": kinds[kind],
            "scope": kinds[kind], "payload": payload, "references": list(references),
        }

    def reference(kind, key):
        return {
            "source_package_id": ids[kind], "source_entity_id": key,
            "expected_entity_kind": kinds[kind],
        }

    series_ids = [series_id for year, series_id, *_ in GRAND_SLAM_MAIN_WINDOWS if year == 1990]
    entities = {
        "Category": [entity("Category", "grand_slam", {"name": "Test Grand Slam"})],
        "Series": [
            entity("Series", series_id, {"category_id": "grand_slam"},
                   [reference("Category", "grand_slam")])
            for series_id in series_ids
        ],
        "Calendar": [
            entity("Calendar", f"atp_{year}_{series_id}", {
                "reference_year": year,
                "series_id": series_id,
                "start_date": start_date,
                "end_date": end_date,
            }, [reference("Series", series_id)])
            for year, series_id, start_date, end_date, _ in GRAND_SLAM_MAIN_WINDOWS
        ],
    }
    return {
        "package_type": "Setup",
        "package_id": "test_grand_slam_setup",
        "source_version": 1,
        "explicit_scope": list(kinds.values()),
        "children": [
            {
                "package_type": kind, "package_id": ids[kind], "source_version": 1,
                "explicit_scope": [kinds[kind]], "entities": entities[kind],
            }
            for kind in kinds
        ],
    }


def test_atp_1990_reference_setup_preserves_separate_tour_sources(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'atp-1990-reference-setup.db'}"
    calendar = {
        "weeks_per_year": 52,
        "season_start_year_week": 1,
        "start_year": 1990,
        "season_count": 3,
    }
    with ApiServer(database_url=database_url) as server:
        code, run = _request("POST", server.base_url + "/run-containers", {
            "display_name": "ATP Earth 1990–1992",
            "calendar": calendar,
        })
        assert code == 201, run
        run_id = quote(run["run_id"], safe="")
        branch_id = quote(run["viewer_branch_id"], safe="")
        target = f"/{run_id}/branches/{branch_id}"
        packages_path = "/admin/runs" + target + "/packages"
        draft_path = "/run-containers" + target + "/working-draft"
        grand_slam_preview_path = packages_path + "/saved-source-grand-slam-calendar/run-week-preview"
        packages_url = server.base_url + packages_path
        draft_url = server.base_url + draft_path
        code, initial_draft = _request("GET", draft_url)
        assert code == 200, initial_draft
        assert initial_draft["status"] == "clean"
        saved_head = initial_draft["base_saved_revision_id"]

        world_source = packages_url + "/source-world/atp_earth/selection-"
        code, world_options = _request("POST", world_source + "preview", {})
        assert code == 200, world_options
        selection = {"selected_entities": sorted(
            row["label"] for row in world_options["available"] if row["valid"]
        )}
        assert selection["selected_entities"]
        code, world_preview = _request("POST", world_source + "preview", selection)
        assert code == 200 and world_preview["can_confirm"], world_preview

        tour_source = packages_url + "/source-atp-reference-calendar/"
        grand_slam = _grand_slam_reference_fixture()
        tour_versions = None
        for source, command_id in (
            (world_source, "install-atp-earth"),
            (tour_source, "install-atp-reference-calendar"),
            (packages_url + "/", "install-grand-slam-fixture"),
        ):
            if source == world_source:
                preview = world_preview
                selection_args = {
                    **selection,
                    "expected_selection_fingerprint": preview["selection_fingerprint"],
                }
            elif source == tour_source:
                code, preview = _request("POST", source + "preview", {})
                assert code == 200, preview
                assert not preview["invalid"] and not preview["conflicts"]
                selection_args = {}
            else:
                selection_args = {"document": grand_slam}
                code, preview = _request("POST", source + "preview", selection_args)
                assert code == 200, preview
                assert not preview["invalid"] and not preview["conflicts"]
                assert not preview["unresolved"]
                assert len(preview["additions"]) == 13
            assert preview["saved_head_revision_id"] == saved_head
            code, staged = _request("POST", source + "confirm", {
                **selection_args,
                "command_id": command_id,
                "expected_head_revision_id": saved_head,
                "expected_draft_version": preview["draft_version"],
                "expected_state_fingerprint": preview["current_state_fingerprint"],
                "expected_preview_fingerprint": preview["preview_fingerprint"],
                "conflict_resolutions": {},
            })
            assert code == 200, staged
            code, draft = _request("GET", draft_url)
            assert code == 200, draft
            assert draft["base_saved_revision_id"] == saved_head
            if source == packages_url + "/":
                code, rejected = _request("GET", server.base_url + grand_slam_preview_path)
                assert code == 409, rejected
                assert rejected["detail"]["code"] == "grand_slam_saved_run_week_preview_conflict"
                assert rejected["detail"]["message"] == (
                    "Grand Slam Calendar Package is not in the Saved Revision"
                )
            code, saved = _request("POST", draft_url + "/save", {
                "expected_draft_version": staged["draft_version"],
            })
            assert code == 201, saved
            new_head = saved["saved_revision"]["revision_id"]
            assert new_head != saved_head
            assert saved["working_draft"]["status"] == "clean"
            saved_head = new_head
            if source == tour_source:
                code, tour_packages = _request("GET", packages_url)
                assert code == 200, tour_packages
                tour_versions = {
                    version["package_id"]: version
                    for version in tour_packages["state"]["package_versions"]
                }

        code, saved_packages = _request("GET", packages_url)
        assert code == 200, saved_packages
        packages = saved_packages["state"]
        versions = {version["package_id"]: version for version in packages["package_versions"]}
        assert tour_versions is not None
        assert set(tour_versions) >= {"atp_earth", CALENDAR_SETUP_ID}
        assert {key: versions[key] for key in tour_versions} == tour_versions
        grand_slam_ids = {child["package_id"] for child in grand_slam["children"]}
        assert set(versions) - set(tour_versions) == grand_slam_ids | {grand_slam["package_id"]}
        for child in grand_slam["children"]:
            installed = {
                row["source_entity_id"]: (row["payload"], row["references"])
                for row in packages["entities"]
                if row["source_package_id"] == child["package_id"]
            }
            assert installed == {
                row["source_entity_id"]: (
                    row["payload"],
                    [{"minimum_schema_version": 1, **ref} for ref in row["references"]],
                )
                for row in child["entities"]
            }

    with ApiServer(database_url=database_url) as reopened:
        packages_url = reopened.base_url + packages_path
        code, reopened_packages = _request("GET", packages_url)
        assert (code, reopened_packages) == (200, saved_packages)
        draft_url = reopened.base_url + draft_path
        code, draft = _request("GET", draft_url)
        assert code == 200, draft
        assert draft["status"] == "clean" and draft["base_saved_revision_id"] == saved_head

        code, mapping = _request(
            "GET",
            packages_url + "/saved-source-atp-reference-calendar/run-week-preview"
            "?year=1990&year=1991&validate_tour_bindings=true&report_outside_horizon=true",
        )
        assert code == 200, mapping
        assert mapping["calendar"] == {"schema_version": "run_calendar.v1", **calendar}
        assert mapping["saved_head_revision_id"] == saved_head
        assert mapping["uses_saved_run_package_snapshot"] is True
        assert mapping["saved_package_source_verified"] is True
        assert not mapping["outside_horizon"]

        events = {row["source_identity"]: row for row in mapping["events"]}
        bindings = mapping["source_tour_bindings"]["selected_occurrences"]
        assert len(mapping["events"]) == len(events) == 151
        assert events.keys() == bindings.keys()
        for year, world_series_count in ((1990, 53), (1991, 54)):
            actual_counts = Counter(
                bindings[key]["category_id"]
                for key, row in events.items()
                if row["atp_season_year"] == year
            )
            assert actual_counts == {
                "atp_world_series": world_series_count,
                "atp_championship_series": 12,
                "atp_championship_single_week": 9,
                "atp_finals": 1,
            }

        for series_id in ("brisbane", "wellington_1992"):
            event = events[f"atp_1991_{series_id}"]
            assert event["source_start_date"] == "1990-12-31"
            assert [(week["season_index"], week["season_week"])
                    for week in event["run_weeks"]] == [(1, 1)]

        code, grand_slam_preview = _request("GET", reopened.base_url + grand_slam_preview_path)
        assert code == 200, grand_slam_preview
        assert grand_slam_preview["saved_head_revision_id"] == saved_head
        assert grand_slam_preview["calendar"] == mapping["calendar"]
        version = versions[GRAND_SLAM_CALENDAR_ID]
        assert grand_slam_preview["source_package"] == {
            key: version[key] for key in ("package_id", "source_version", "source_fingerprint")
        }
        assert grand_slam_preview["source_reference_only"] is True
        events = {event["source_identity"]: event for event in grand_slam_preview["events"]}
        assert len(grand_slam_preview["events"]) == len(events) == 8
        for year, series_id, start_date, end_date, first_week in GRAND_SLAM_MAIN_WINDOWS:
            event = events[f"atp_{year}_{series_id}"]
            assert event["source_series_id"] == series_id
            assert event["source_archive_year"] == year
            assert (event["source_start_date"], event["source_end_date"]) == (start_date, end_date)
            assert event["mapping_rule"] == "two_source_iso_weeks"
            assert event["run_weeks"] == [
                {
                    "season_index": year - calendar["start_year"], "season_week": week,
                    "calendar_year": year, "year_week": week,
                }
                for week in (first_week, first_week + 1)
            ]
            assert event["source_finish_iso_week"] == {
                "calendar_year": year, "year_week": first_week + 1,
            }

        assert _request("GET", draft_url) == (200, draft)
