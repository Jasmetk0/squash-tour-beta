"""Real Calendar Package mapping and fail-closed Run Package API contract."""

from pathlib import Path
import json
from urllib.parse import quote

import pytest

from test_simulation_api import ApiServer, _request
from beta_engine.application.calendar_package_run_adapter import (
    CALENDAR_EVENT_ENTITY_KIND,
    CALENDAR_METADATA_ENTITY_ID,
    CalendarPackageRunAdapter,
)
from beta_engine.application.fax_reference_v03_calendar_preview import (
    FAX_V03_DESIGN_FINGERPRINT,
    FAX_V03_PREVIEW_PACKAGE_ID,
    FaxReferenceV03CalendarPreview,
)
from beta_engine.application.season_calendar_service import SeasonCalendarService
from beta_engine.application.tournament_templates_service import TournamentTemplatesConfigService
from beta_engine.application.world_package_registry_service import WorldPackageRegistryService
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.calendar.season_weeks import season_week_to_calendar_position
from beta_engine.domain.run_packages import CanonicalPackageDocument, canonical_hash
from beta_engine.domain.tournaments.models import SeasonCalendarEvent
from beta_engine.world_packages import OFFICIAL_FAX_WORLD_ID


@pytest.fixture
def inputs():
    root = Path(__file__).resolve().parents[2]
    design = json.loads((root / "tests/support/fax_reference_season_v03.json").read_text())
    world = WorldPackageRunAdapter(
        WorldPackageRegistryService(world_packages_root=root / "config/world_packages")
    ).build_document(OFFICIAL_FAX_WORLD_ID)
    source = FaxReferenceV03CalendarPreview(
        SeasonCalendarService(template_service=TournamentTemplatesConfigService())
    )
    return source, design, world


def test_fax_v03_projects_real_calendar_entities_and_preserves_blockers(inputs):
    source, design, world = inputs
    document = source.build_document(design=design, world=world)
    assert canonical_hash(design) == FAX_V03_DESIGN_FINGERPRINT
    assert document.package_id == FAX_V03_PREVIEW_PACKAGE_ID
    assert document.package_id != CalendarPackageRunAdapter.package_id_for_season("2000/2001")
    assert document.provenance["preview_only"] is True
    assert document.provenance["world_source_fingerprint"] == world.source_fingerprint
    assert document.provenance["calendar_plan"] == design["calendar"]
    assert document.provenance["ranking_plan"] == design["ranking"]
    assert document.provenance["unprojected_finals_plan"] == design["finals"]
    assert document.source_fingerprint == source.build_document(
        design=design, world=world
    ).source_fingerprint
    assert CanonicalPackageDocument.model_validate(
        document.model_dump(mode="json")
    ).source_fingerprint == document.source_fingerprint

    assert len(document.entities) == 76  # 75 ordinary events + metadata, not Finals.
    assert not any(entity.valid for entity in document.entities)
    metadata = next(e.payload for e in document.entities if e.source_entity_id == CALENDAR_METADATA_ENTITY_ID)
    assert metadata["metadata"]["event_count"] == 75
    assert metadata["metadata"]["source_template_count"] == 0
    assert metadata["metadata"]["dry_run"] is True
    assert {issue["code"] for issue in metadata["validation_errors"]} == {
        "fax_v03_preseason", "fax_v03_finals", "fax_v03_native_slots",
        "fax_v03_template_policy", "fax_v03_geography",
    }
    events = {
        e.source_entity_id: SeasonCalendarEvent.model_validate(e.payload)
        for e in document.entities if e.entity_kind == CALENDAR_EVENT_ENTITY_KIND
    }
    assert len(events) == 75
    assert "FAX-V03-WTF" not in events
    assert {event.host_country for event in events.values()} == {"GER"}
    for row in design["editions"]:
        event = events[f"FAX-V03-{row['id']}"]
        assert event.event_level_overrides["fax_v03_design_preview"] == row
        assert event.points_table_complete
        assert not event.ranking_configuration_legacy
        assert event.ranking_points_table == {
            **design["main_ranking_points"][row["main_points_profile"]],
            **design["qualification_ranking_points"][row["qualification_points_profile"]],
        }
        assert event.main_draw_size == row["main_draw_size"]
        assert event.qualification_draw_size == row["qualification_draw_size"]
        assert event.qualifier_spots == row["qualifier_spots"]
        assert event.wild_cards == row["main_wild_cards"]
        assert event.byes == row["main_byes"]
        assert event.seeds_count == row["main_seeds"]
        first = (min(row["qualification_round_days"] + row["main_round_days"]) - 1) // 7 + 1
        last = (max(row["main_round_days"]) - 1) // 7 + 1
        assert (event.start_season_week, event.end_season_week) == (first, last)
        assert event.duration_in_season_weeks == last - first + 1
        position = season_week_to_calendar_position(season=event.season, season_week=first, season_start_year_week=37)
        assert (event.calendar_year, event.year_week) == (position.calendar_year, position.year_week)
        assert event.calendar_fingerprint == metadata["metadata"]["build_fingerprint"]
        assert event.template_snapshot == {}
        assert event.source_template_fingerprint is None


def test_fax_v03_rejects_unreviewed_design_and_wrong_world(inputs):
    source, design, world = inputs
    with pytest.raises(ValueError, match="official FAX World"):
        source.build_document(design=design, world=world.model_copy(update={"package_id": "other"}))
    without_host = world.model_copy(update={
        "entities": tuple(e for e in world.entities if e.source_entity_id != "GER")
    })
    with pytest.raises(ValueError, match="valid GER"):
        source.build_document(design=design, world=without_host)
    design["editions"][0]["main_wild_cards"] += 1
    with pytest.raises(ValueError, match="Unreviewed"):
        source.build_document(design=design, world=world)


@pytest.mark.pr_critical
def test_fax_v03_cannot_confirm_full_or_partial_preview(inputs, tmp_path):
    source, design, world = inputs
    document = source.build_document(design=design, world=world).model_dump(mode="json")
    url = f"sqlite:///{tmp_path / 'fax-v03-preview.db'}"
    with ApiServer(database_url=url) as server:
        status, run = _request("POST", f"{server.base_url}/run-containers", {"display_name": "FAX v0.3 preview"})
        assert status in (200, 201)
        run_id = quote(run["run_id"], safe="")
        branch_id = quote(run["viewer_branch_id"], safe="")
        base = f"{server.base_url}/admin/runs/{run_id}/branches/{branch_id}/packages"
        assert _request("GET", base)[1]["state"] is None
        status, preview = _request("POST", base + "/preview", {"document": document})
        assert status == 200
        assert set(preview["invalid"]) == {
            f"{FAX_V03_PREVIEW_PACKAGE_ID}/{e['source_entity_id']}" for e in document["entities"]
        }
        confirm = {
            "document": document,
            "expected_head_revision_id": preview["saved_head_revision_id"],
            "expected_draft_version": 0,
            "expected_state_fingerprint": None,
            "expected_preview_fingerprint": preview["preview_fingerprint"],
            "conflict_resolutions": {},
        }
        assert _request("POST", base + "/confirm", {**confirm, "command_id": "full"})[0] == 409
        assert _request("POST", base + "/confirm", {
            **confirm, "command_id": "one",
            "selected_entities": [f"{FAX_V03_PREVIEW_PACKAGE_ID}/FAX-V03-B01"],
        })[0] == 409
        assert _request("GET", base)[1]["state"] is None
        status, repeat = _request("POST", base + "/preview", {"document": document})
        assert status == 200 and repeat["preview_fingerprint"] == preview["preview_fingerprint"]
    with ApiServer(database_url=url) as reopened:
        base = f"{reopened.base_url}/admin/runs/{run_id}/branches/{branch_id}/packages"
        assert _request("GET", base)[1]["state"] is None
