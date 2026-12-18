"""Typed, non-authoritative FAX v0.3 preseason plan.

This is planning only: no announcement, application, ranking snapshot, or Saved
history is written. The caller must supply a Run clock with a preceding season.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from beta_engine.application.fax_reference_v03_calendar_preview import (
    FAX_V03_DESIGN_FINGERPRINT,
)
from beta_engine.domain.calendar.run_calendar import (
    CALENDAR_SCHEMA_VERSION,
    RunCalendar,
)
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.domain.tournaments.edition_entry_timing import (
    EditionEntryTiming,
    resolve_entry_timing,
)


@dataclass(frozen=True, slots=True)
class FaxV03OrdinaryEntryPlan:
    event_id: str
    timing: EditionEntryTiming
    main_close: RunWeekPosition
    qualification_open: RunWeekPosition
    qualification_close: RunWeekPosition
    stabilization_start: RunWeekPosition
    stabilization_end: RunWeekPosition
    draw: RunWeekPosition
    first_play: RunWeekPosition
    ranking_completed_week: RunWeekPosition
    ranking_publication_week: RunWeekPosition


@dataclass(frozen=True, slots=True)
class FaxV03PreseasonPlan:
    design_fingerprint: str
    announcement: RunWeekPosition
    announced_event_ids: tuple[str, ...]
    ordinary: tuple[FaxV03OrdinaryEntryPlan, ...]
    finals_event_id: str
    finals_race_cutoff: RunWeekPosition


def build_fax_v03_preseason_plan(
    *, design: dict[str, Any], calendar: RunCalendar, target_season_index: int
) -> FaxV03PreseasonPlan:
    """Map reviewed relative coordinates to actual in-horizon Run positions.

    A previous season is mandatory even for first-career tests. A clock alone
    does not establish that the planned public event or ranking was executed.
    No prehistory is manufactured and no existing Run calendar is extended.
    """
    if canonical_hash(design) != FAX_V03_DESIGN_FINGERPRINT:
        raise ValueError("Unreviewed FAX v0.3 design fingerprint")
    if (
        calendar.schema_version != CALENDAR_SCHEMA_VERSION
        or calendar.weeks_per_year != design["calendar"]["weeks_per_season"]
        or calendar.season_start_year_week != design["calendar"]["season_start_year_week"]
    ):
        raise ValueError("FAX v0.3 requires an explicit W61/O37 Run calendar")
    target_start = calendar.ordinal(target_season_index, 1)
    if target_season_index == 0:
        raise ValueError("FAX v0.3 requires a real preceding Run season for announcement")

    def at(relative_week: int) -> RunWeekPosition:
        position = calendar.position_at_ordinal(target_start + relative_week - 1)
        return RunWeekPosition(
            calendar=calendar, season_index=position.season_index,
            week=position.season_week,
        )

    announcement = at(design["calendar"]["announcement_relative_week"])
    ordinary = []
    for row in design["editions"]:
        event_id = f"FAX-V03-{row['id']}"
        entry = row["entry_weeks"]
        main_open = at(entry["main_open"])
        first_play = at((row["qualification_round_days"][0] - 1) // 7 + 1)
        timing = EditionEntryTiming(
            main_open=main_open,
            main_duration_weeks=entry["main_close"] - entry["main_open"] + 1,
            qualification_duration_weeks=entry["qualification_close"] - entry["qualification_open"] + 1,
        )
        resolved = resolve_entry_timing(timing, first_play)
        for key in ("main_close", "qualification_open", "qualification_close"):
            if resolved[key] != at(entry[key]):
                raise ValueError(f"{event_id}: entry windows disagree with reviewed plan")
        completed = resolved["default_ranking_completed_week"]
        publication = resolved["ranking_publication_week"]
        stabilization_start = at(entry["stabilization_start"])
        stabilization_end = at(entry["stabilization_end"])
        draw = at(entry["draw"])
        if (
            announcement.ordinal >= main_open.ordinal
            or completed is None or publication is None
            or resolved["qualification_close"].ordinal + 1 != stabilization_start.ordinal
            or stabilization_start.ordinal > stabilization_end.ordinal
            or stabilization_end.ordinal + 1 != draw.ordinal
            or draw.ordinal + 1 != first_play.ordinal
        ):
            raise ValueError(f"{event_id}: invalid preseason chronology")
        ordinary.append(FaxV03OrdinaryEntryPlan(
            event_id=event_id, timing=timing,
            main_close=resolved["main_close"],
            qualification_open=resolved["qualification_open"],
            qualification_close=resolved["qualification_close"],
            stabilization_start=stabilization_start,
            stabilization_end=stabilization_end,
            draw=draw, first_play=first_play,
            ranking_completed_week=completed,
            ranking_publication_week=publication,
        ))
    finals = design["finals"]
    finals_id = f"FAX-V03-{finals['id']}"
    return FaxV03PreseasonPlan(
        design_fingerprint=FAX_V03_DESIGN_FINGERPRINT,
        announcement=announcement,
        announced_event_ids=tuple(item.event_id for item in ordinary) + (finals_id,),
        ordinary=tuple(ordinary), finals_event_id=finals_id,
        finals_race_cutoff=at(finals["race"]["cutoff_season_week"]),
    )
