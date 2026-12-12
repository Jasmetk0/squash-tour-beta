"""Synthetic, explicitly reviewed Entry windows on two independent Run clocks."""

import json
from dataclasses import dataclass

from beta_engine.application.calendar_package_run_adapter import (
    CALENDAR_EVENT_ENTITY_KIND, CALENDAR_METADATA_ENTITY_ID, CALENDAR_METADATA_ENTITY_KIND,
    CALENDAR_SCOPE, CalendarPackageRunAdapter,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import (
    CanonicalPackageDocument, PackageEntity, PackageType, canonical_hash,
)
from beta_engine.domain.tournaments.edition_entry_timing import (
    EditionEntryTiming, resolve_entry_timing,
)
from beta_engine.domain.tournaments.models import CalendarEvent
from tests.support.synthetic_squash_calendar import Dates, target_clock
from tests.support.synthetic_squash_packages import HOST
from tests.support.synthetic_squash_season import PACKAGES, saved_packages
from tests.support.synthetic_squash_selection import Review, _correction
from tests.support.synthetic_squash_transfer import DESTINATION
from tests.support.synthetic_squash_updates import EARLY, SPRING

PLAN_ID = f"{EARLY.package}/{EARLY.key}"


class EntrySource(FrozenInput):
    calendar: CanonicalPackageDocument
    timing: EditionEntryTiming

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


@dataclass(frozen=True)
class Decision:
    dates: Dates
    timing: EditionEntryTiming
    with_qualification: bool = False


def position(clock, week, season=0):
    return RunWeekPosition(calendar=clock, season_index=season, week=week)


def resolve_plan(calendar, timing):
    plan, = calendar.entities
    data = plan.payload
    clock = RunCalendar.from_metadata(data["clock"])
    play = position(clock, data["week"], data["season_index"])
    notice = position(clock, data["announcement_week"], data["season_index"])
    resolved = resolve_entry_timing(timing, play)
    if notice.ordinal >= resolved["main_open"].ordinal:
        raise ValueError("Announce at least one full week before Main opens")
    return {"announcement": notice, **resolved, "play": play}


def _report(calendar, timing):
    resolved = resolve_plan(calendar, timing)
    return {key: value.model_dump(mode="json") if isinstance(value, RunWeekPosition) else value
            for key, value in resolved.items()}


def _identity(plan, source):
    return {
        "synthetic": True,
        "source_digest": source.fingerprint,
        "plan_digest": plan.source_fingerprint,
        "source_windows": source.timing.model_dump(mode="json"),
    }


def _calendar_event(plan, decision, points):
    clock = RunCalendar.from_metadata(plan.entities[0].payload["clock"])
    dates = decision.dates
    start = clock.season_to_calendar(dates.season_index, dates.week)
    return CalendarEvent(
        event_id=EARLY.key, template_id=SPRING.key, event_name="Synthetic Spring",
        season=clock.label(dates.season_index), season_week=dates.week,
        calendar_year=start.calendar_year, year_week=start.year_week,
        host_country=HOST.source_entity_id, region="REG", main_draw_size=4,
        qualification_draw_size=2 if decision.with_qualification else 0,
        qualifier_spots=1 if decision.with_qualification else 0,
        ranking_points_table=points, ranking_configuration_legacy=False,
        event_level_overrides={
            "entry_timing": decision.timing.model_dump(mode="json"),
            "synthetic_plan_digest": plan.source_fingerprint,
        },
    )


def _event_document(event, provenance):
    return CanonicalPackageDocument(
        package_type=PackageType.CALENDAR, source_version=1,
        package_id=CalendarPackageRunAdapter.package_id_for_season(str(event.season)),
        explicit_scope=(CALENDAR_SCOPE,), provenance=provenance,
        entities=(
            PackageEntity(
                source_entity_id=CALENDAR_METADATA_ENTITY_ID, entity_kind=CALENDAR_METADATA_ENTITY_KIND,
                scope=CALENDAR_SCOPE, payload={"season": event.season, "metadata": None},
            ),
            PackageEntity(
                source_entity_id=event.event_id, entity_kind=CALENDAR_EVENT_ENTITY_KIND,
                scope=CALENDAR_SCOPE, payload=event.model_dump(mode="json"),
                references=(EARLY.reference,),
            ),
        ),
    )


def _joint_preview(server, setup, selection):
    preview = DESTINATION.review(server, setup)
    previous = selection.preview
    for key in ("current_state_fingerprint", "saved_head_revision_id", "draft_version"):
        if preview[key] != previous[key]:
            raise ValueError("Run changed while preparing Entry dates")
    if any(preview[k] for k in ("invalid", "conflicts", "unresolved", "updates", "unchanged")):
        raise ValueError("Expected new, fully resolved timing and plan records")
    return preview


def review_windows(server, source, decision):
    # Reuse the same host, class, points, Series and clock checks as the W4 pilot.
    plan, _, selection = _correction(server, source.calendar, decision.dates)
    before = _report(source.calendar, source.timing)
    after = _report(plan, decision.timing)
    points = selection.impact["plans"][PLAN_ID]["proposal"]
    identity = _identity(plan, source)
    event = _calendar_event(plan, decision, points)
    setup = CanonicalPackageDocument(
        package_type=PackageType.SETUP, package_id="synthetic_timed_spring", source_version=1,
        explicit_scope=("plan", CALENDAR_SCOPE), provenance=identity,
        children=(plan, _event_document(event, identity)),
    )
    preview = _joint_preview(server, setup, selection)
    return Review(preview, {
        "source": before, "target": after, "selection": selection.fingerprint,
        "input": source.fingerprint,
    })


def confirm_windows(server, source, decision, expected):
    fresh = review_windows(server, source, decision)
    if fresh.fingerprint != expected:
        raise ValueError("Entry window review is stale")
    # No selected_entities override. Both leaves travel in one Setup transaction.
    head = DESTINATION.save(server, fresh.preview)
    return head, saved_packages(server, head)


def _check_anchor(event, plan):
    payload = plan.payload
    clock = RunCalendar.from_metadata(payload["clock"])
    start = clock.season_to_calendar(payload["season_index"], payload["week"])
    actual = (event.event_id, event.start_season_week, event.calendar_year, event.year_week)
    expected = (plan.source_entity_id, start.season_week, start.calendar_year, start.year_week)
    if actual != expected or str(event.season) != clock.label(start.season_index):
        raise ValueError("Edition and reviewed calendar disagree")


def read_windows(state):
    plan, = (e for e in state.entities if e.source_package_id == EARLY.package)
    clock = RunCalendar.from_metadata(plan.payload["clock"])
    package = CalendarPackageRunAdapter.package_id_for_season(clock.label(plan.payload["season_index"]))
    projection = CalendarPackageRunAdapter.project_calendar(state, package_id=package)
    event, = projection.calendar.events
    _check_anchor(event, plan)
    if event.event_level_overrides["synthetic_plan_digest"] != plan.source_package_fingerprint:
        raise ValueError("Calendar no longer refers to the reviewed plan")
    if plan.content_fingerprint != plan.source_baseline_fingerprint:
        raise ValueError("Plan changed after timing review")
    timing = EditionEntryTiming.model_validate_json(
        json.dumps(event.event_level_overrides["entry_timing"])
    )
    return event, timing


def entry_url(server):
    package = CalendarPackageRunAdapter.package_id_for_season(target_clock(server).label(0))
    return server.base_url + PACKAGES + f"/calendar/{package}/editions/{EARLY.key}/entry-timing"
