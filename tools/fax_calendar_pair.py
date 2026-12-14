"""On an isolated runner, compare both pre-start Calendars with the #2084 source."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

from beta_engine.application.fax_reference_entry_schedule import plan_regular_entries
from beta_engine.application.pre_alpha_fax_reference_finals import FaxReferenceFinalsPlan
from beta_engine.application.pre_alpha_fax_reference_opening import with_opening_plan
from beta_engine.application.world_package_registry_service import WorldPackageRegistryService
from beta_engine.application.world_package_run_adapter import WorldPackageRunAdapter
from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.fax_reference_points import FAX_2000_QUALIFICATION_V1
from tests.application.test_pre_alpha_fax_acceptance_calendar_source import _source
from tests.support.fax_reference import copy_reference_source, fax_opening_plan
from tools.gen2_fax_finals_race import reference_plan


def configure(root, season):
    fixture = copy_reference_source(
        repository_root=Path.cwd(), destination=root / "world-packages/official_fax_world",
    )
    registry = WorldPackageRegistryService(world_packages_root=fixture.root.parent)
    world = WorldPackageRunAdapter(registry).build_document(fixture.world_id)
    source = _source(root)
    points = source.calendar_validation_service.category_points_service
    tables = {r.category: r.ranking_points_table for r in points.initialize(season).categories}
    for category, awards in FAX_2000_QUALIFICATION_V1.items():
        assert not tables[category].keys() & awards.keys()
        points.update(season, category, {**tables[category], **awards})
    return source, world


def build(source, world, season, plan):
    calendar = source.build_calendar(season, finals_plan=plan)
    assert len(calendar.events) == 80 and not calendar.validation_errors
    document = with_opening_plan(
        world, source.build_document(season, finals_plan=plan), fax_opening_plan(),
    )
    assert document.source_fingerprint == with_opening_plan(
        world, source.build_document(season, finals_plan=plan), fax_opening_plan(),
    ).source_fingerprint
    return calendar, document


def compare(root):
    plan = FaxReferenceFinalsPlan.model_validate(reference_plan())
    source, world = configure(root, plan.season)
    original, baseline = build(source, world, plan.season, None)
    candidate, proposed = build(source, world, plan.season, plan)
    old = {e.source_entity_id: e for e in baseline.entities}
    new = {e.source_entity_id: e for e in proposed.entities}
    tail = old["FAX-ACCEPT-WT-080"]
    # Compared to the authenticated Saved input in 49238767615/151479921264.
    print("V5_REBUILT_080", tail.fingerprint, flush=True)
    assert tail.fingerprint == "6fd7dbefd8716c6d0f853d146bf3a385dee2606037d5fc26562d89e5a399f126"
    assert old.keys() - new.keys() == {tail.source_entity_id}
    assert new.keys() - old.keys() == {plan.finals_event_id}
    plan.validate_calendar(candidate.events)
    clock = RunCalendar.fax_default()
    dates = plan_regular_entries(original.events, clock)
    assert dates == plan_regular_entries(candidate.events, clock) and len(dates) == 75
    assert original.metadata.build_fingerprint != candidate.metadata.build_fingerprint
    assert baseline.source_fingerprint != proposed.source_fingerprint
    for i in range(1, 80):
        key = f"FAX-ACCEPT-WT-{i:03d}"
        left, right = old[key], new[key]
        assert left.fingerprint != right.fingerprint
        assert left.payload["calendar_fingerprint"] == original.metadata.build_fingerprint
        assert right.payload["calendar_fingerprint"] == candidate.metadata.build_fingerprint
        assert dict(left.payload, calendar_fingerprint=right.payload["calendar_fingerprint"]) == right.payload
    return {
        "before_run_only": True, "saved": False, "actual_public_notice": False,
        "original": baseline.source_fingerprint, "with_finals": proposed.source_fingerprint,
        "earlier_event_hashes_changed": 79, "regular_schedules_retained": len(dates),
        "old_position_80": tail.source_entity_id, "new_position_80": plan.finals_event_id,
        "new_event": new[plan.finals_event_id].fingerprint,
        "planned_notice": plan.planned_announcement().week, "play": plan.play_week,
    }


if __name__ == "__main__":
    with TemporaryDirectory() as work:
        print("V5_CALENDAR_PAIR", json.dumps(compare(Path(work))), flush=True)
