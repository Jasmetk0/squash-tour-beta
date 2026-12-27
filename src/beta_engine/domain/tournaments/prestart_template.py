"""Adapt pinned Entry offsets to the reviewed historical Calendar contract.

Calendar imports own the public notice and the publication. This adapter does
not admit players, synthesize a ranking or replace the live Entry scheduler.
"""
from beta_engine.domain.calendar.prestart_week import entry_position
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.edition_entry_timing import PrestartEntryTiming, resolve_entry_timing
from beta_engine.domain.tournaments.entry_timing_template import (
    EntryTimingEditionRef, EntryTimingTemplate, project_entry_timing_template,
)
from beta_engine.domain.tournaments.prestart_entry import confirmed_binding, edition_version


def project_prestart_timing(
    *, template: EntryTimingTemplate, edition: EntryTimingEditionRef,
    schedule_fingerprint: str, first_play: RunWeekPosition,
) -> PrestartEntryTiming:
    """Derive review input only. Negative ordinals never become simulation weeks."""
    plan = project_entry_timing_template(
        template=template, edition=edition, schedule_fingerprint=schedule_fingerprint, first_play=first_play,
    )
    if plan.blockers != ("PRESTART_BINDING_REQUIRED",):
        raise ValueError("PRESTART_SINGLE_ON_TIME_REFERENCE_REQUIRED")
    dates = plan.nominal_ordinals
    if dates.main_open >= 0 or dates.main_ranking_publication >= 0:
        raise ValueError("PRESTART_MIXED_NOTICE_OR_PUBLICATION_REQUIRES_POLICY")

    def at(ordinal):
        return entry_position(first_play.calendar, ordinal)

    timing = PrestartEntryTiming(
        schema_version="prestart_entry_timing.v1",
        announcement=at(dates.announcement),
        first_operation=at(dates.first_operation) if dates.first_operation != dates.main_open else None,
        main_open=at(dates.main_open),
        main_duration_weeks=template.main_duration_weeks,
        qualification_duration_weeks=template.qualification_duration_weeks,
        final_commitment=at(dates.final_commitment) if dates.final_commitment != dates.qualification_close else None,
        draw=at(dates.draw),
        ranking_publication_override=(
            at(dates.main_ranking_publication) if template.main_ranking_publication_before_play_weeks is not None
            else None
        ),
    )
    _validate_prestart_dates(timing, first_play, dates)
    return timing


def _validate_prestart_dates(timing, first_play, dates):
    resolved = resolve_entry_timing(timing, first_play)
    for key in ("main_close", "qualification_open", "qualification_close", "final_commitment",
                "default_ranking_completed_week"):
        if resolved[key].ordinal != getattr(dates, key):
            raise ValueError("PRESTART_TIMING_MISMATCH")
    if resolved["ranking_publication_week"].ordinal != dates.main_ranking_publication:
        raise ValueError("PRESTART_PUBLICATION_MISMATCH")


def calendar_template_play(state, edition, calendar):
    """Resolve the unique Calendar event shared by both opening modes."""
    matches = [entity for entity in state.entities
               if entity.entity_kind == "calendar.event.v1" and entity.source_entity_id == edition.edition_id]
    if len(matches) != 1:
        raise ValueError("PRESTART_UNIQUE_SAVED_EDITION_REQUIRED")
    entity, = matches
    event = entity.payload
    if event["event_id"] != edition.edition_id:
        raise ValueError("PRESTART_EVENT_ID_MISMATCH")
    play = RunWeekPosition(
        calendar=calendar, season_index=int(str(event["season"]).split("/")[0]) - calendar.start_year,
        week=event.get("start_season_week") or event["season_week"],
    )
    return entity, play


def confirmed_template_entry(*, state, template, edition, calendar):
    """Internal import check. Public reads must use the dated projection below."""
    entity, play = calendar_template_play(state, edition, calendar)
    timing = project_prestart_timing(
        template=template, edition=edition, schedule_fingerprint=edition_version(entity), first_play=play,
    )
    binding = confirmed_binding(state, entity, play)
    if binding.timing != timing:
        raise ValueError("PRESTART_TEMPLATE_HISTORY_MISMATCH")
    return play, binding


def public_template_entry_at(*, state, template, edition, calendar, current):
    """Read only facts already public at current, from one exact confirmed Calendar version."""
    play, binding = confirmed_template_entry(
        state=state, template=template, edition=edition, calendar=calendar,
    )
    return binding.public_at(current, play=play)
