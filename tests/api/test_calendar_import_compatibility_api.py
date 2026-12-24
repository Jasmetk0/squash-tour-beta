"""Real FastAPI HTTP + SQLite tests for Calendar import compatibility (Master §6.11)."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import quote

import pytest

from beta_engine.domain.run_packages import (
    CanonicalPackageDocument,
    PackageEntity,
    PackageType,
)
from beta_engine.domain.tournaments.models import (
    SeasonCalendarEvent,
    SeasonCalendarMetadata,
)
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.pr_critical

PACKAGE_ID = "calendar-2000-2001"


@dataclass(frozen=True)
class _RunSpec:
    display_name: str
    weeks_per_year: int
    season_start_year_week: int = 1
    start_year: int = 2000
    season_count: int = 2


def _make_run(server: ApiServer, spec: _RunSpec) -> tuple[str, str]:
    status, run = _request(
        "POST",
        f"{server.base_url}/run-containers",
        {
            "display_name": spec.display_name,
            "calendar": {
                "weeks_per_year": spec.weeks_per_year,
                "season_start_year_week": spec.season_start_year_week,
                "start_year": spec.start_year,
                "season_count": spec.season_count,
            },
        },
    )
    assert status == 201, run
    return str(run["run_id"]), str(run["viewer_branch_id"])


def _packages_url(server: ApiServer, run_id: str, branch_id: str) -> str:
    return (
        f"{server.base_url}/admin/runs/{quote(run_id, safe='')}"
        f"/branches/{quote(branch_id, safe='')}/packages"
    )


def _branch_url(server: ApiServer, run_id: str, branch_id: str) -> str:
    return (
        f"{server.base_url}/run-containers/{quote(run_id, safe='')}"
        f"/branches/{quote(branch_id, safe='')}"
    )


def _calendar_document(
    weeks: tuple[int, ...],
    *,
    total_season_weeks: int = 61,
    season_start_year_week: int = 1,
) -> CanonicalPackageDocument:
    events = [
        SeasonCalendarEvent(
            event_id=f"probe-w{week}",
            template_id="calendar-import-probe",
            event_name=f"Synthetic import W{week}",
            season="2000/2001",
            season_week=week,
            start_season_week=week,
            end_season_week=week,
            calendar_year=2000 + (season_start_year_week + week - 2) // total_season_weeks,
            # A real source keeps both coordinates of one date consistent.
            year_week=(season_start_year_week + week - 2) % total_season_weeks + 1,
            host_country="CZE",
            region="Europe",
            main_draw_size=2,
            ranking_status="unranked",
            ranking_configuration_legacy=False,
        )
        for week in weeks
    ]
    metadata = SeasonCalendarMetadata(
        season="2000/2001",
        season_start_calendar_year=2000,
        season_start_year_week=season_start_year_week,
        total_season_weeks=total_season_weeks,
        event_count=len(events),
        dry_run=False,
    )
    entities = [
        PackageEntity(
            source_entity_id="calendar.metadata",
            entity_kind="calendar.metadata.v1",
            entity_schema_version=1,
            scope="season_calendar",
            payload={
                "season": "2000/2001",
                "metadata": metadata.model_dump(mode="json"),
                "validation_warnings": [],
                "validation_errors": [],
            },
        ),
        *(
            PackageEntity(
                source_entity_id=event.event_id,
                entity_kind="calendar.event.v1",
                entity_schema_version=1,
                scope="season_calendar",
                payload=event.model_dump(mode="json"),
            )
            for event in sorted(events, key=lambda item: item.event_id)
        ),
    ]
    return CanonicalPackageDocument(
        package_type=PackageType.CALENDAR,
        package_id=PACKAGE_ID,
        source_version=1,
        provenance={"adapter": "test_calendar_import_compatibility_api.v1"},
        explicit_scope=("season_calendar",),
        entities=tuple(entities),
    )


def _confirm_payload(
    document: CanonicalPackageDocument,
    preview: dict,
    *,
    command_id: str,
    selected_entities: list[str] | None,
) -> dict:
    return {
        "document": document.model_dump(mode="json"),
        "command_id": command_id,
        "expected_head_revision_id": preview["saved_head_revision_id"],
        "expected_draft_version": preview["draft_version"],
        "expected_state_fingerprint": preview["current_state_fingerprint"],
        "expected_preview_fingerprint": preview["preview_fingerprint"],
        "conflict_resolutions": {},
        "selected_entities": selected_entities,
    }


def test_w61_into_w52_rejects_unresolved_without_mutation(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'w61-into-w52-reject.db'}"
    document = _calendar_document((10, 58), total_season_weeks=61, season_start_year_week=1)
    w52_spec = _RunSpec(display_name="W52 Target", weeks_per_year=52, season_start_year_week=1)

    with ApiServer(database_url=db_url) as server:
        run_id, branch_id = _make_run(server, w52_spec)
        packages = _packages_url(server, run_id, branch_id)
        branch = _branch_url(server, run_id, branch_id)

        before_draft = _request("GET", f"{branch}/working-draft")
        before_revisions = _request("GET", f"{branch}/saved-revisions")
        assert before_draft[0] == 200
        assert before_revisions[0] == 200

        status, preview = _request(
            "POST",
            f"{packages}/preview",
            {"document": document.model_dump(mode="json")},
        )
        assert status == 200, preview
        assert preview["invalid"] == [f"{PACKAGE_ID}/probe-w58"]
        assert preview["conflicts"] == [f"{PACKAGE_ID}/probe-w58:incompatible_run_calendar"]
        assert f"{PACKAGE_ID}/probe-w10" in preview["additions"]
        assert f"{PACKAGE_ID}/calendar.metadata" in preview["additions"]

        status, rejected = _request(
            "POST",
            f"{packages}/confirm",
            _confirm_payload(
                document,
                preview,
                command_id="reject-full-unresolved",
                selected_entities=None,
            ),
        )
        assert status == 409, rejected
        assert "incompatible with the Run calendar" in str(rejected.get("detail", ""))
        assert _request("GET", f"{branch}/working-draft") == before_draft
        assert _request("GET", f"{branch}/saved-revisions") == before_revisions
        assert _request("GET", packages)[1]["state"] is None

    with ApiServer(database_url=db_url) as reopened:
        packages = _packages_url(reopened, run_id, branch_id)
        branch = _branch_url(reopened, run_id, branch_id)
        assert _request("GET", f"{branch}/working-draft") == before_draft
        assert _request("GET", f"{branch}/saved-revisions") == before_revisions
        assert _request("GET", packages)[1]["state"] is None


def test_w61_into_w52_allows_explicit_exclusion_and_reopens(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'w61-into-w52-exclude.db'}"
    document = _calendar_document((10, 58), total_season_weeks=61, season_start_year_week=1)
    w52_spec = _RunSpec(display_name="W52 Target", weeks_per_year=52, season_start_year_week=1)

    with ApiServer(database_url=db_url) as server:
        run_id, branch_id = _make_run(server, w52_spec)
        packages = _packages_url(server, run_id, branch_id)
        branch = _branch_url(server, run_id, branch_id)

        status, preview = _request(
            "POST",
            f"{packages}/preview",
            {"document": document.model_dump(mode="json")},
        )
        assert status == 200, preview
        status, applied = _request(
            "POST",
            f"{packages}/confirm",
            _confirm_payload(
                document,
                preview,
                command_id="accept-exclude-w58",
                selected_entities=[
                    f"{PACKAGE_ID}/calendar.metadata",
                    f"{PACKAGE_ID}/probe-w10",
                ],
            ),
        )
        assert status == 200, applied

        status, saved = _request(
            "POST",
            f"{branch}/working-draft/save",
            {"expected_draft_version": applied["draft_version"]},
        )
        assert status == 201, saved

    with ApiServer(database_url=db_url) as reopened:
        packages = _packages_url(reopened, run_id, branch_id)
        status, projection = _request("GET", f"{packages}/calendar/{PACKAGE_ID}")
        assert status == 200, projection
        assert [event["event_id"] for event in projection["calendar"]["events"]] == [
            "probe-w10"
        ]


def test_w61_into_w61_offset_37_succeeds(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'w61-into-w61.db'}"
    document = _calendar_document((10, 58), total_season_weeks=61, season_start_year_week=37)
    w61_spec = _RunSpec(
        display_name="W61 FAX Target",
        weeks_per_year=61,
        season_start_year_week=37,
    )

    with ApiServer(database_url=db_url) as server:
        run_id, branch_id = _make_run(server, w61_spec)
        packages = _packages_url(server, run_id, branch_id)
        branch = _branch_url(server, run_id, branch_id)

        status, preview = _request(
            "POST",
            f"{packages}/preview",
            {"document": document.model_dump(mode="json")},
        )
        assert status == 200, preview
        assert preview["invalid"] == []
        assert preview["conflicts"] == []

        status, applied = _request(
            "POST",
            f"{packages}/confirm",
            _confirm_payload(
                document,
                preview,
                command_id="accept-w61-full",
                selected_entities=None,
            ),
        )
        assert status == 200, applied

        status, saved = _request(
            "POST",
            f"{branch}/working-draft/save",
            {"expected_draft_version": applied["draft_version"]},
        )
        assert status == 201, saved

        status, projection = _request("GET", f"{packages}/calendar/{PACKAGE_ID}")
        assert status == 200, projection
        assert [event["event_id"] for event in projection["calendar"]["events"]] == [
            "probe-w10",
            "probe-w58",
        ]


def test_w80_run_accepts_week_61_and_rejects_week_81(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'w80-bounds.db'}"
    base_doc = _calendar_document((61,), total_season_weeks=80, season_start_year_week=1)
    overflow_entity = PackageEntity(
        source_entity_id="probe-w81",
        entity_kind="calendar.event.v1",
        entity_schema_version=1,
        scope="season_calendar",
        payload={
            "event_id": "probe-w81",
            "season": "2000/2001",
            "season_week": 81,
            "start_season_week": 81,
            "end_season_week": 81,
            "year_week": 81,
            "template_id": "calendar-import-probe",
            "host_country": "CZE",
            "region": "Europe",
        },
    )
    overflow_doc = CanonicalPackageDocument(
        package_type=PackageType.CALENDAR,
        package_id=PACKAGE_ID,
        source_version=1,
        provenance={"adapter": "test_calendar_import_compatibility_api.v1"},
        explicit_scope=("season_calendar",),
        entities=(*base_doc.entities, overflow_entity),
    )

    with ApiServer(database_url=db_url) as server:
        w80_spec = _RunSpec(display_name="W80 Target", weeks_per_year=80, season_start_year_week=1)
        run_id, branch_id = _make_run(server, w80_spec)
        packages = _packages_url(server, run_id, branch_id)

        status, preview = _request(
            "POST",
            f"{packages}/preview",
            {"document": overflow_doc.model_dump(mode="json")},
        )
        assert status == 200, preview
        assert f"{PACKAGE_ID}/probe-w61" in preview["additions"]
        assert preview["invalid"] == [f"{PACKAGE_ID}/probe-w81"]
        assert preview["conflicts"] == [f"{PACKAGE_ID}/probe-w81:incompatible_run_calendar"]

        status, rejected = _request(
            "POST",
            f"{packages}/confirm",
            _confirm_payload(
                overflow_doc,
                preview,
                command_id="reject-w81",
                selected_entities=None,
            ),
        )
        assert status == 409, rejected

        status, accepted = _request(
            "POST",
            f"{packages}/confirm",
            _confirm_payload(
                overflow_doc,
                preview,
                command_id="accept-w61-only",
                selected_entities=[
                    f"{PACKAGE_ID}/calendar.metadata",
                    f"{PACKAGE_ID}/probe-w61",
                ],
            ),
        )
        assert status == 200, accepted


def test_w80_run_blocks_week_70_without_losing_week_10(tmp_path):
    """The shared event model ends at W61, so W70 is one blocked event, not a failed preview."""
    document = _calendar_document((10, 61), total_season_weeks=80)
    late = document.entities[-1]
    moved = late.model_copy(update={"payload": {
        **late.payload, "week": 70, "season_week": 70, "start_season_week": 70,
        "end_season_week": 70, "year_week": 70,
    }})
    document = document.model_copy(update={"entities": (*document.entities[:-1], moved)})
    with ApiServer(database_url=f"sqlite:///{tmp_path / 'w80-w70.db'}") as server:
        run_id, branch_id = _make_run(server, _RunSpec(display_name="W80 Target", weeks_per_year=80))
        status, preview = _request(
            "POST", f"{_packages_url(server, run_id, branch_id)}/preview",
            {"document": document.model_dump(mode="json")},
        )
    assert status == 200, preview
    label = f"{PACKAGE_ID}/probe-w61"
    assert preview["invalid"] == [label]
    assert f"{PACKAGE_ID}/probe-w10" in preview["additions"]
    review = preview["calendar_dates"][label]
    assert review["original_week"] == 70 and "season_week" in review["blocker"]
