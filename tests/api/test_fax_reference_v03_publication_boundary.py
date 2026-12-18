"""Blocked FAX binding and real native common-announcement evidence.

The live witness deliberately uses three small disposable configured Editions,
not the unmaterialized FAX season. No player/private career data or match
results are supplied. The actual FAX plan remains non-public and blocked.
"""
import json
from pathlib import Path
from urllib.parse import quote

import pytest

from beta_engine.application.calendar_announcement_batch import CalendarAnnouncementBatch
from beta_engine.application.calendar_package_run_adapter import CALENDAR_EVENT_ENTITY_KIND
from beta_engine.application.fax_reference_v03_calendar_preview import (
    FAX_V03_BOUND_PREVIEW_PACKAGE_ID,
    FAX_V03_PREVIEW_PACKAGE_ID,
)
from beta_engine.application.fax_reference_v03_entry_plan import build_fax_v03_preseason_plan
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.infrastructure.db.calendar_tour import saved_tour
from tests.api.test_calendar_population_sporting_checkpoint import restore
from tests.api.test_calendar_tour_flow import (
    command, create_edition, execute, inspect, save_tour, setup,
)
from tests.api.test_fax_reference_v03_calendar_preview import inputs
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke
SOURCE = Path(__file__).resolve().parents[1] / "support" / "fax_reference_season_v03.json"


@pytest.mark.pr_critical
def test_bound_preview_owns_typed_dates_but_never_installs_entry_or_publication(inputs):
    source, design, world = inputs
    clock = RunCalendar.fax_default(start_year=1999, season_count=2)
    raw = source.build_document(design=design, world=world)
    plan = build_fax_v03_preseason_plan(design=design, calendar=clock, target_season_index=1)
    document = source.build_document(
        design=design, world=world, run_calendar=clock, target_season_index=1,
    )
    assert raw.package_id == FAX_V03_PREVIEW_PACKAGE_ID
    assert document.package_id == FAX_V03_BOUND_PREVIEW_PACKAGE_ID
    assert document.source_fingerprint != raw.source_fingerprint
    assert document.provenance["publication_plan_preview"] == plan.publication_preview()
    assert len(document.provenance["publication_plan_preview"]["planned_edition_ids"]) == 76
    assert "public_event" not in document.provenance
    assert document.source_fingerprint == source.build_document(
        design=design, world=world, run_calendar=clock, target_season_index=1,
    ).source_fingerprint
    assert CanonicalPackageDocument.model_validate_json(
        document.model_dump_json()
    ).source_fingerprint == document.source_fingerprint
    assert len(document.entities) == 76 and not any(entity.valid for entity in document.entities)
    plans = {item.event_id: item for item in plan.ordinary}
    for entity in document.entities:
        if entity.entity_kind == CALENDAR_EVENT_ENTITY_KIND:
            overrides = entity.payload["event_level_overrides"]
            assert overrides["fax_v03_preseason_preview"] == plans[entity.source_entity_id].preview_payload()
            assert "entry_timing" not in overrides
            assert "announcement_week" not in overrides
    with pytest.raises(ValueError, match="both"):
        source.build_document(design=design, world=world, run_calendar=clock)
    with pytest.raises(ValueError, match="preceding"):
        source.build_document(
            design=design, world=world, run_calendar=clock, target_season_index=0,
        )
    with pytest.raises(ValueError, match="target season"):
        source.build_document(
            design=design, world=world, run_calendar=RunCalendar.fax_default(start_year=2000),
            target_season_index=1,
        )


@pytest.mark.pr_critical
def test_even_clock_bound_preview_cannot_confirm_any_entity(inputs, tmp_path):
    source, design, world = inputs
    document = source.build_document(
        design=design, world=world,
        run_calendar=RunCalendar.fax_default(start_year=1999, season_count=2),
        target_season_index=1,
    ).model_dump(mode="json")
    url = f"sqlite:///{tmp_path / 'fax-v03-bound-preview.db'}"
    with ApiServer(database_url=url) as server:
        status, run = _request("POST", f"{server.base_url}/run-containers", {"display_name": "FAX v0.3 bound preview"})
        assert status in (200, 201)
        run_id = quote(run["run_id"], safe="")
        branch_id = quote(run["viewer_branch_id"], safe="")
        route = f"{server.base_url}/admin/runs/{run_id}/branches/{branch_id}/packages"
        assert _request("GET", route)[1]["state"] is None
        status, preview = _request("POST", route + "/preview", {"document": document})
        assert status == 200 and len(preview["invalid"]) == 76
        confirm = {
            "document": document,
            "expected_head_revision_id": preview["saved_head_revision_id"],
            "expected_draft_version": 0,
            "expected_state_fingerprint": None,
            "expected_preview_fingerprint": preview["preview_fingerprint"],
            "conflict_resolutions": {},
        }
        assert _request("POST", route + "/confirm", {**confirm, "command_id": "full"})[0] == 409
        assert _request("POST", route + "/confirm", {
            **confirm, "command_id": "partial",
            "selected_entities": [f"{FAX_V03_BOUND_PREVIEW_PACKAGE_ID}/FAX-V03-B01"],
        })[0] == 409
        assert _request("GET", route)[1]["state"] is None
    with ApiServer(database_url=url) as reopened:
        route = f"{reopened.base_url}/admin/runs/{run_id}/branches/{branch_id}/packages"
        assert _request("GET", route)[1]["state"] is None


def authenticated_state(repo, revision_id):
    assert repo.verify_branch_saved_revision_hash(revision_id=revision_id)
    revision = repo.get_branch_saved_revision(revision_id=revision_id)
    state = saved_tour(revision.payload, run_id="run", branch_id="branch")
    assert state is not None
    return state


def test_real_saved_common_publication_is_atomic_historical_and_restore_safe(tmp_path):
    db = f"sqlite:///{tmp_path / 'real-native-batch.db'}"
    clock = RunCalendar.fax_default(start_year=1999, season_count=2)
    announcement = RunWeekPosition(calendar=clock, season_index=0, week=3)
    batch = CalendarAnnouncementBatch(announcement, ("batch-alpha", "batch-beta"))
    design = json.loads(SOURCE.read_text(encoding="utf-8"))
    fax = build_fax_v03_preseason_plan(design=design, calendar=clock, target_season_index=1)
    route = "/viewer/runs/run/calendar-tour"
    with ApiServer(database_url=db) as server:
        repo, _ = setup(server, clock, count=8)
        # Same announcement, different sporting weeks: the publication
        # witness is independent of the legacy v1 simultaneous-slot guard.
        for offset, eid in enumerate((*batch.edition_ids, "other-tour"), start=2):
            create_edition(server, eid, size=4, offset=offset)
        planned_head = inspect(server)["saved_head_revision_id"]
        before = authenticated_state(repo, planned_head)
        assert before.week.week == 2
        assert batch.public_ids(before, as_of=before.week) == ()
        assert fax.publication_batch.public_ids(before, as_of=before.week) == ()
        assert all(
            fax.visible_entry_window(before, event_id=eid, as_of=before.week) == "not_public"
            for eid in fax.announced_event_ids
        )
        with pytest.raises(ValueError, match="Future"):
            batch.public_ids(before, as_of=announcement)
        assert _request("GET", server.base_url + route)[1]["editions"] == []

        execute(server, command(inspect(server), "transition", name="publish-common-batch"))
        pending = inspect(server)
        assert pending["state"]["week"]["week"] == 3 and not pending["saved"]
        # Working Draft publication is not Saved/public Viewer evidence.
        assert _request("GET", server.base_url + route)[1]["editions"] == []
        assert batch.public_ids(authenticated_state(repo, planned_head), as_of=before.week) == ()
        published_head = save_tour(server)["revision_id"]
        signed = authenticated_state(repo, published_head)
        assert batch.public_ids(signed, as_of=announcement) == batch.edition_ids
        assert batch.public_ids(signed, as_of=before.week) == ()
        assert fax.publication_batch.public_ids(signed, as_of=signed.week) == ()
        public = _request("GET", server.base_url + route)[1]
        assert {e["edition_id"] for e in public["editions"]} == {*batch.edition_ids, "other-tour"}
        assert set(signed.transitions[-1].public_event["announced_edition_ids"]) == {*batch.edition_ids, "other-tour"}
        historic = _request("GET", server.base_url + route + "?week_ordinal=1")[1]
        assert historic["editions"] == []

        # Negative verifier cases start from a real signed transition, but
        # deliberately altered inputs are not authenticated Saved state.
        with pytest.raises(ValueError, match="Partial"):
            CalendarAnnouncementBatch(announcement, (*batch.edition_ids, "missing")).public_ids(
                signed, as_of=announcement,
            )
        wrong = RunWeekPosition(calendar=clock, season_index=0, week=4)
        with pytest.raises(ValueError, match="wrong-week"):
            CalendarAnnouncementBatch(wrong, batch.edition_ids).public_ids(signed, as_of=announcement)
        last = signed.transitions[-1]
        for field, value, match in (
            ("announced_edition_ids", ["batch-alpha"], "Partial"),
            ("announced_edition_ids", ["batch-alpha", "batch-beta", "batch-beta"], "Partial"),
            ("ranking_fingerprint", "0" * 64, "differs"),
            ("source_command_id", "foreign", "differs"),
        ):
            altered = last.model_copy(update={"public_event": {**last.public_event, field: value}})
            false_state = signed.model_copy(update={"transitions": (*signed.transitions[:-1], altered)})
            with pytest.raises(ValueError, match=match):
                batch.public_ids(false_state, as_of=announcement)
        absent = signed.model_copy(update={"transitions": signed.transitions[:-1]})
        with pytest.raises(ValueError, match="actual Saved"):
            batch.public_ids(absent, as_of=announcement)
        duplicate = signed.model_copy(update={"transitions": (*signed.transitions, last)})
        with pytest.raises(ValueError, match="Duplicate"):
            batch.public_ids(duplicate, as_of=announcement)

    with ApiServer(database_url=db) as server:
        repo = server.app.state.runtime.repository
        assert batch.public_ids(authenticated_state(repo, published_head), as_of=announcement) == batch.edition_ids
        assert _request("GET", server.base_url + route)[1] == public
        restored = restore(server, planned_head)
        state = authenticated_state(repo, restored["revision_id"])
        assert state.week == before.week
        assert batch.public_ids(state, as_of=state.week) == ()
        assert _request("GET", server.base_url + route)[1]["editions"] == []
        assert batch.public_ids(authenticated_state(repo, published_head), as_of=announcement) == batch.edition_ids
        execute(server, command(inspect(server), "transition", name="republish-after-restore"))
        replay_head = save_tour(server)["revision_id"]
        replayed = authenticated_state(repo, replay_head)
        assert batch.public_ids(replayed, as_of=announcement) == batch.edition_ids
        assert repo.verify_branch_saved_revision_hash(revision_id=published_head)
