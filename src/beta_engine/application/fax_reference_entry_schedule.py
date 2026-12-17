"""Reviewed regular Edition dates for a fresh FAX test copy, without installing evidence."""

from dataclasses import dataclass

from beta_engine.domain.calendar.prestart_week import PrestartWeek, entry_position
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.edition_entry_timing import PrestartEntryTiming
from beta_engine.domain.tournaments.models import SeasonCalendarEvent


Position = PrestartWeek | RunWeekPosition
REGULAR_IDS = tuple(f"FAX-ACCEPT-WT-{i:03d}" for i in range(5, 80))
_DRAW_SIZES = {"GOLD": (24, 16), "PLATINUM": (32, 24)}


@dataclass(frozen=True, slots=True)
class FaxEntryDates:
    """One Edition's schedule. A date is never an announcement, application or result."""

    event_id: str
    announcement: Position
    main_open: Position
    main_close: Position
    qualification: Position
    draw: RunWeekPosition
    play: RunWeekPosition

    @property
    def ranking_completed_week(self) -> Position:
        return entry_position(self.play.calendar, self.main_close.ordinal - 1)

    @property
    def ranking_publication_week(self) -> Position:
        # The existing publication opening the closing week, even for W1.
        return self.main_close

    @property
    def phase(self) -> str:
        if isinstance(self.qualification, PrestartWeek):
            return "historical_entry"
        if isinstance(self.announcement, PrestartWeek):
            return "crosses_opening"
        return "live_entry"

    def prestart_timing(self) -> PrestartEntryTiming:
        """Only 005–007 can complete Entry and definitive WCs before W1."""
        if self.phase != "historical_entry":
            raise ValueError("This Edition needs an in-Run decision or publication")
        return PrestartEntryTiming(
            schema_version="prestart_entry_timing.v1",
            announcement=self.announcement,
            main_open=self.main_open,
            draw=self.draw,
        )


def _matches_play_week(event, play):
    position = play.calendar_position
    return (
        event.start_season_week == play.week == event.end_season_week
        and event.season_week == play.week
        and (event.calendar_year, event.year_week) == (position.calendar_year, position.year_week)
    )


def _matches_draw_shape(event, number):
    category = "GOLD" if number % 2 else "PLATINUM"
    return (
        event.category == category
        and (event.main_draw_size, event.qualification_draw_size) == _DRAW_SIZES[category]
        and event.wild_cards == 2
        and event.qualifier_spots == 4
    )


def _check_fixture(event: SeasonCalendarEvent, number: int, play: RunWeekPosition) -> None:
    expected_overrides = {"pre_alpha_release_fixture": True, "acceptance_ordinal": number}
    if (
        event.season != "2000/2001"
        or event.tour_level != "WORLD_TOUR" or not event.is_world_tour
        or event.ranking_status != "ranked"
        or event.event_level_overrides != expected_overrides
        or not _matches_play_week(event, play)
        or not _matches_draw_shape(event, number)
    ):
        raise ValueError(f"Changed regular FAX test Edition {event.event_id}")


def ordinary_dates(eid: str, play: RunWeekPosition) -> FaxEntryDates:
    """Reviewed T-8 plan. Run ordinals also cover live cross-season windows."""
    clock, ordinal = play.calendar, play.ordinal
    return FaxEntryDates(
        event_id=eid, announcement=entry_position(clock, ordinal - 8),
        main_open=entry_position(clock, ordinal - 7),
        main_close=entry_position(clock, ordinal - 6),
        qualification=entry_position(clock, ordinal - 5),
        draw=entry_position(clock, ordinal - 1), play=play,
    )


def plan_regular_entries(
    events: list[SeasonCalendarEvent], clock: RunCalendar,
) -> tuple[FaxEntryDates, ...]:
    """Admin planning only. Do not send future dates to the Viewer or player AI.

    The reviewed test fixture spreads 80 positions over 61 weeks. The first
    four Editions and position 80 have separate owners, including the optional
    Finals replacement. Reject missing or duplicated ordinary sources.
    """
    if (clock.start_year, clock.season_start_year_week, clock.weeks_per_year) != (2000, 37, 61):
        raise ValueError("Expected the FAX test clock")
    regular = [e for e in events if e.event_id in REGULAR_IDS]
    by_id = {e.event_id: e for e in regular}
    if len(regular) != len(REGULAR_IDS) or set(by_id) != set(REGULAR_IDS):
        raise ValueError("Require one FAX test Edition for each ID 005–079")
    planned = []
    for number, eid in enumerate(REGULAR_IDS, 5):
        ordinal = (number - 1) * 61 // 80
        play = entry_position(clock, ordinal)
        _check_fixture(by_id[eid], number, play)
        planned.append(ordinary_dates(eid, play))
    return tuple(planned)


def operations_due(plans: tuple[FaxEntryDates, ...], position: Position) -> dict[str, tuple[str, ...]]:
    """Return all Editions in each simultaneous operation, in stable ID order.

    This returns the planned work for the current position. It grants no
    permission to enter, publish a result or use a future ranking.
    """
    if any(p.play.calendar != position.calendar for p in plans):
        raise ValueError("Foreign FAX schedule clock")
    due = {}
    for operation in ("announcement", "main_open", "main_close", "qualification", "draw", "play"):
        ids = tuple(sorted(p.event_id for p in plans if getattr(p, operation) == position))
        if ids:
            due[operation] = ids
    return due
