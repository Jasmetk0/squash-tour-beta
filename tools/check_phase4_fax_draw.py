"""Cross-branch component checks using #2084 test data only. No signed v5 result."""

import json
from types import SimpleNamespace

import pytest

from beta_engine.application.calendar_package_run_adapter import CalendarPackageRunAdapter
from beta_engine.application.native_canonical_draw_adoption import adopt_saved_draw, edition_from_saved_plan
from beta_engine.application.saved_fax_knockout_feeders import read_saved_fax_draw
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import AppliedPackageVersion, RunPackageEntity, RunPackageState, canonical_hash
from beta_engine.domain.tournaments.canonical_knockout_feeders import freeze_knockout_feeder_plan
from beta_engine.domain.tournaments.native_canonical_knockout import (
    NativeCanonicalDrawBinding, NativeCanonicalRoundSchedule,
)
from beta_engine.domain.tournaments.prestart_entry import canonical_announcement_week
from tests.application import test_pre_alpha_fax_finals_race as fixture
from tests.application.test_pre_alpha_fax_finals_race import finals_db, finals_draw
from tests.support.check_fax_finals_candidates import _freeze_and_play


@pytest.fixture(autouse=True)
def packages(tmp_path, monkeypatch):
    """Provide a real Calendar projection to the synthetic Race fixture."""
    plan = fixture.FaxReferenceFinalsPlan.model_validate(fixture.fax_finals_plan())
    doc = fixture._source(tmp_path).build_document(plan.season, finals_plan=plan)
    source = doc.source_fingerprint
    state = RunPackageState(
        run_id="run", branch_id="branch",
        entities=tuple(RunPackageEntity(
            run_local_id=index, source_package_id=doc.package_id, source_package_version=doc.source_version,
            source_package_fingerprint=source, source_entity_id=e.source_entity_id, entity_kind=e.entity_kind,
            entity_schema_version=e.entity_schema_version, scope=e.scope, payload=e.payload,
            source_baseline_fingerprint=e.fingerprint, references=e.references,
        ) for index, e in enumerate(doc.entities, 1)),
        package_versions=(AppliedPackageVersion(
            package_type=doc.package_type, package_id=doc.package_id, source_version=doc.source_version,
            source_fingerprint=source, provenance=doc.provenance, document_explicit_scope=doc.explicit_scope,
            applied_entity_ids=tuple(e.source_entity_id for e in doc.entities),
        ),),
    )
    projection = CalendarPackageRunAdapter.project_calendar(state, package_id=doc.package_id)

    def calendar(**inputs):
        assert inputs["calendar"] == projection.calendar
        return projection

    monkeypatch.setattr(fixture, "RunCalendarProjection", calendar)
    return state


def envelope(component, packages):
    # Synthetic package and checkpoint envelope. The slot component itself
    # is captured from the restored SQLite provider.
    root = {"schema_version": "fax_sporting_root.v1", "package_fingerprint": packages.fingerprint}
    return {"content": {
        **component["content"],
        "run_package_state": {"state": packages.model_dump(mode="json"), "fingerprint": packages.fingerprint},
        "calendar_player_sporting_checkpoint": {
            "state": {"schema_version": "calendar_sporting_checkpoint.v13", "competition_root": root},
        },
    }}


def reject_unverified_adoption(plan, week, schedule, expected):
    state = SimpleNamespace(run_id="run", branch_id="branch", schema_version="calendar_tour_authority.v5",
                            opening_finals_race=object(), week=week, slot_cursor=0)
    ctx = (plan.calendar, None, None, None, SimpleNamespace(week=week), None, None)
    command = SimpleNamespace(edition_id=None, expected_saved_head=plan.source_saved_revision_id, data={
        "season": "2000/2001", "event_id": plan.source.source_event.event_id,
        "source_plan_fingerprint": plan.fingerprint, "schedule": schedule.model_dump(mode="json"),
    })
    with pytest.raises(ValueError, match=expected):
        adopt_saved_draw(None, ctx, state, command, replay_plan=plan)


def test_restored_selection_through_v5_source_reader(tmp_path, packages, finals_draw, finals_db):
    version, projection, draw_input, draw, roster = finals_draw
    scope = dict(run_id="run", branch_id="branch", season=projection.season, event_id=draw_input.event_id)
    captured = fixture._capture(finals_db)
    restored = fixture._restore_in_empty_database(tmp_path, captured)
    assert restored == captured
    payload = envelope(restored, packages)
    source = read_saved_fax_draw(payload, **scope)
    assert source.draw_input == draw_input and source.draw == draw
    assert source.live_qualification is None and not source.draw.qualification_brackets
    invalid = envelope(restored, packages)
    invalid["content"]["calendar_player_sporting_checkpoint"]["state"]["competition_root"]["package_fingerprint"] = "0"*64
    with pytest.raises(ValueError, match="competition root"):
        read_saved_fax_draw(invalid, **scope)
    version_record, = packages.package_versions
    changed = packages.model_copy(update={
        "package_versions": (version_record.model_copy(update={"provenance": {}}),),
    })
    with pytest.raises(ValueError, match="Calendar plan"):
        read_saved_fax_draw(envelope(restored, changed), **scope)
    with pytest.raises(ValueError, match="Manual Save"):
        read_saved_fax_draw(envelope({"content": {}}, packages), **scope)

    clock = RunCalendar.fax_default()
    plan = freeze_knockout_feeder_plan(source=source, source_saved_revision_id="diagnostic-component",
                                       source_saved_content_hash=canonical_hash(payload), calendar=clock)
    schedule = NativeCanonicalRoundSchedule(
        schema_version="native_canonical_round_schedule.v2", qualification=(), main=(2, 4, 6),
    )
    binding = NativeCanonicalDrawBinding.from_plan(plan, schedule)
    assert binding.plan(draw) == plan
    week = RunWeekPosition(calendar=clock, season_index=0, week=61)
    notice = canonical_announcement_week(binding)
    assert notice.week == 60
    reject_unverified_adoption(plan, RunWeekPosition(calendar=clock, season_index=0, week=59),
                               schedule, "Race cutoff publication")
    reject_unverified_adoption(plan, week, schedule, "future announcement")
    # Component-only test of the common Edition builder and slot logic.
    authority = edition_from_saved_plan(plan, binding, week, notice, "component")
    assert authority.edition.start_slot == 2
    slots, terminal = _freeze_and_play(authority, roster)
    assert [len(slot.accepted) for slot in slots] == [4, 2, 1]
    assert len(terminal.ranking_awards) == 8
    points = sum(a.ranking_points_awarded for a in terminal.ranking_awards)
    assert points == 5600
    print("V5_RESTORED_MAIN_ONLY", json.dumps({
        "synthetic": True, "version": version, "withdrawn": list(draw_input.withdrawn_player_ids),
        "source": source.fingerprint, "terminal": terminal.fingerprint, "points": points,
        "matches": len(terminal.matches), "public_notice_proved": False, "adopted": False,
    }))
