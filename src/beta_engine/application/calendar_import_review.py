"""Review Season Calendar dates against the target Saved clock, before selection."""

from __future__ import annotations

import json

from pydantic import ValidationError

from beta_engine.application.calendar_package_run_adapter import (
    CALENDAR_EVENT_ENTITY_KIND,
    CALENDAR_METADATA_ENTITY_KIND,
)
from beta_engine.application.run_calendar_read_authority import resolve_saved_run_calendar
from beta_engine.domain.calendar.calendar_import_compatibility import (
    calendar_event_incompatibilities,
)
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import (
    CalendarDateReview,
    CanonicalPackageDocument,
    PackageEntity,
    PackageType,
)
from beta_engine.domain.tournaments.edition_entry_timing import (
    EditionEntryTiming,
    resolve_entry_timing,
)
from beta_engine.domain.tournaments.models import SeasonCalendarEvent, SeasonCalendarMetadata


def _check_dependencies(event: SeasonCalendarEvent, play: RunWeekPosition, moved: bool) -> dict:
    overrides = event.event_level_overrides
    if moved and "entry_timing_review" in overrides:
        raise ValueError("An existing Entry review cannot be moved to another date")
    if "entry_timing" not in overrides:
        if moved and (event.qualification_draw_size or event.qualifier_spots):
            raise ValueError("Moving Qualification requires explicit Entry timing")
        return {}
    try:
        timing = EditionEntryTiming.model_validate_json(json.dumps(overrides["entry_timing"]))
        windows = resolve_entry_timing(timing, play)
    except (TypeError, ValueError, OverflowError) as error:
        raise ValueError("Entry or Qualification timing is incompatible with play") from error
    return {
        name: position.model_dump(mode="json")
        for name, position in windows.items()
        if position is not None and name != "ranking_source"
    }


def _source_clock(leaf: CanonicalPackageDocument) -> RunCalendar | None:
    raw = [item.payload.get("metadata") for item in leaf.entities
           if item.entity_kind == CALENDAR_METADATA_ENTITY_KIND]
    if len(raw) > 1:
        raise ValueError("Ambiguous source Calendar metadata")
    if not raw or raw[0] is None:
        return None
    meta = SeasonCalendarMetadata.model_validate(raw[0])
    return RunCalendar(meta.total_season_weeks, meta.season_start_year_week,
                       meta.season_start_calendar_year, 1)


def _source_date(event, source):
    end = event.season_week + event.duration_in_season_weeks - 1
    if event.start_season_week != event.season_week or event.end_season_week != end:
        raise ValueError("Source event has an inconsistent start, end or duration")
    year = int(str(event.season).split("/", 1)[0])
    if source is None:
        return year, event.calendar_year, event.year_week
    original = source.season_to_calendar(year - source.start_year, event.season_week)
    source.season_to_calendar(0, end)
    if (event.calendar_year not in (None, original.calendar_year)
            or event.year_week not in (None, original.year_week)):
        raise ValueError("Source event and source Calendar metadata disagree")
    return year, original.calendar_year, original.year_week


def _check_destination(event, play, dates):
    position = play.calendar_position
    shifted = (
        dates["original_year"] not in (None, position.calendar_year)
        or dates["original_year_week"] not in (None, position.year_week)
    )
    if shifted and not dates["explicit"]:
        raise ValueError("Year or Year Week differs, explicitly review a new date")
    moved = shifted or play.week != event.season_week
    if moved and event.event_level_overrides.get("pre_alpha_release_fixture"):
        raise ValueError("Reference fixtures require their own source-bound date review")
    if moved and event.status != "planned":
        raise ValueError("Only a planned Edition can be moved")
    return _check_dependencies(event, play, moved)


def _review_event(
    event: SeasonCalendarEvent, clock: RunCalendar, week: int | None, source: RunCalendar | None,
) -> CalendarDateReview:
    start = event.season_week if week is None else week
    end = start + event.duration_in_season_weeks - 1
    dates = dict(
        original_week=event.season_week, original_end_week=event.end_season_week,
        original_year=event.calendar_year, original_year_week=event.year_week,
        target_weeks_per_year=clock.weeks_per_year, target_offset=clock.season_start_year_week,
        target_week=start, target_end_week=end, explicit=week is not None,
    )
    try:
        year, original_year, original_yw = _source_date(event, source)
        dates.update(original_year=original_year, original_year_week=original_yw)
        index = year - clock.start_year
        position = clock.season_to_calendar(index, start)
        clock.season_to_calendar(index, end)
        if end > 61 or not 1900 <= position.calendar_year <= 2100:
            raise ValueError("Date is outside the supported Season Calendar range")
        dates.update(target_year=position.calendar_year, target_year_week=position.year_week)
        play = RunWeekPosition(calendar=clock, season_index=index, week=start)
        dates["dependencies"] = _check_destination(event, play, dates)
    except ValueError as error:
        return CalendarDateReview(**dates, blocker=str(error))
    return CalendarDateReview(**dates)


def _parse_event(payload, clock):
    """Return no date review when only the target clock check can name the problem.

    A week outside the shared event model is still one blocked event, not a
    reason to refuse the preview of every independent item in the document.
    """
    try:
        return SeasonCalendarEvent.model_validate(payload)
    except ValidationError:
        if calendar_event_incompatibilities(payload, clock):
            return None
        raise


def _calendar_events(document, clock):
    for leaf in document.leaf_documents():
        if leaf.package_type != PackageType.CALENDAR:
            continue
        items = [item for item in leaf.entities
                 if item.entity_kind == CALENDAR_EVENT_ENTITY_KIND and item.valid]
        if not items:
            continue
        source = _source_clock(leaf)
        for item in items:
            event = _parse_event(item.payload, clock)
            if event is None:
                continue
            if event.event_id != item.source_entity_id or item.payload.get("week", event.week) != event.week:
                raise ValueError("Source Calendar event identity or week differs")
            yield f"{leaf.package_id}/{item.source_entity_id}", (event, source)


def review_calendar_dates(
    session, *, run_id: str, branch_id: str, document: CanonicalPackageDocument,
    calendar_weeks: dict[str, int] | None,
) -> dict[str, CalendarDateReview]:
    choices = calendar_weeks or {}
    clock = None
    if any(item.entity_kind == CALENDAR_EVENT_ENTITY_KIND and item.valid
           for leaf in document.leaf_documents() if leaf.package_type == PackageType.CALENDAR
           for item in leaf.entities):
        clock = resolve_saved_run_calendar(session, run_id=run_id, branch_id=branch_id)
    events = dict(_calendar_events(document, clock))
    if choices.keys() - events.keys() or any(type(w) is not int for w in choices.values()):
        raise ValueError("Date correction must name an imported Calendar event and integer week")
    return {
        label: _review_event(event, clock, choices.get(label), source)
        for label, (event, source) in events.items()
    }


def reviewed_entity(entity: PackageEntity, review: CalendarDateReview | None) -> PackageEntity:
    if review is None or not review.explicit:
        return entity
    if review.blocker:
        raise ValueError("Cannot apply a blocked Calendar event")
    payload = dict(
        entity.payload, season_week=review.target_week, start_season_week=review.target_week,
        end_season_week=review.target_end_week, calendar_year=review.target_year,
        year_week=review.target_year_week,
    )
    if "week" in payload:
        payload["week"] = review.target_week
    SeasonCalendarEvent.model_validate(payload)
    return entity.model_copy(update={"payload": payload})
