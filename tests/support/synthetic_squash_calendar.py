"""Synthetic plan dates. No implicit translation between different Run calendars."""

from dataclasses import asdict, dataclass

from beta_engine.application.run_calendar_read_authority import resolve_saved_run_calendar
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import PackageType
from tests.support.synthetic_squash_packages import PLAN


@dataclass(frozen=True)
class Dates:
    season_index: int
    announcement_week: int
    week: int

    def positions(self, clock):
        announcement = clock.season_to_calendar(self.season_index, self.announcement_week)
        start = clock.season_to_calendar(self.season_index, self.week)
        if self.announcement_week >= self.week:
            raise ValueError("Announcement must precede the tournament")
        return {
            "clock": clock.to_metadata(),
            "announcement": asdict(announcement),
            "start": asdict(start),
        }


def target_clock(server):
    repo = server.app.state.runtime.repository
    with repo._session_factory() as session:
        return resolve_saved_run_calendar(session, run_id="run", branch_id="branch")


def _check_shape(plan):
    if plan.entity_kind != PLAN.reference.expected_entity_kind or plan.entity_schema_version != 1:
        raise ValueError("Unsupported calendar entity")
    required = {"season_index", "announcement_week", "week", "clock", "start_slot"}
    if set(plan.payload) != required:
        raise ValueError("Unreviewed scheduling fields")
    if type(plan.payload["start_slot"]) is not int or plan.payload["start_slot"] != 1:
        raise ValueError("Only the synthetic first slot is supported")


def _timing(plan):
    _check_shape(plan)
    clock = RunCalendar.from_metadata(plan.payload["clock"])
    dates = Dates(plan.payload["season_index"], plan.payload["announcement_week"], plan.payload["week"])
    return dates.positions(clock)


def _diff(plan, target):
    original = _timing(plan)
    metadata = target.to_metadata()
    changed = sorted(key for key, value in metadata.items() if value != original["clock"][key])
    outside = []
    for field in ("announcement", "start"):
        position = original[field]
        if position["season_week"] > target.weeks_per_year or position["season_index"] >= target.season_count:
            outside.append(field)
    return {
        "source": original, "target_clock": metadata,
        "clock_changes": changed, "outside_target": outside,
        "dependencies": [ref.model_dump(mode="json") for ref in plan.references],
    }


def _calendar_entries(leaf):
    if leaf.package_type != PackageType.CALENDAR:
        return {}
    return {f"{leaf.package_id}/{plan.source_entity_id}": plan for plan in leaf.entities}


def _selected_plans(source, accepted):
    entries = {}
    for leaf in source.leaf_documents():
        entries.update(_calendar_entries(leaf))
    return {key: entries[key] for key in accepted if key in entries}


def calendar_impact(server, source, accepted):
    plans = _selected_plans(source, accepted)
    if not plans:
        return {}
    target = target_clock(server)
    return {key: _diff(plan, target) for key, plan in plans.items()}


def require_compatible(dates):
    for key, diff in dates.items():
        if diff["clock_changes"]:
            raise ValueError(f"{key} requires explicit rescheduling or exclusion")


def _single_plan(document, destination):
    if document.package_type != PackageType.CALENDAR or len(document.entities) != 1:
        raise ValueError("Select exactly one synthetic calendar entry")
    plan, = document.entities
    if not plan.valid or document.package_id == destination.package:
        raise ValueError("Expected an independent valid source")
    if plan.scope != destination.scope or plan.source_entity_id == destination.key:
        raise ValueError("Expected a new plan identity in the same scope")
    return plan


def reschedule(server, document, dates, destination):
    """Create one independent version. Preserve the source and all external references."""
    original = _single_plan(document, destination)
    target = target_clock(server)
    comparison = _diff(original, target)
    decision = dates.positions(target)
    provenance = {
        "synthetic": True,
        "source_package": document.package_id, "source_version": document.source_version,
        "source_entity": original.source_entity_id, "source_fingerprint": document.source_fingerprint,
        "source_dates": comparison["source"], "selected_dates": decision,
    }
    payload = {**original.payload, **asdict(dates), "clock": target.to_metadata()}
    copy = destination.document(payload, *original.references)
    return copy.model_copy(update={"provenance": provenance})
