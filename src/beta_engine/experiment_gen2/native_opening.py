"""An encoding input shared by native custom and reviewed FAX creation.

This value has no persistence behavior and must not load Entry execution,
the Admin service, a stock session, or a store when imported by a reader.
"""

from dataclasses import dataclass

from beta_engine.application.calendar_initial_world import CalendarInitialWorldState
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.calendar_initial_health import (
    CalendarInitialHealthState,
)
from beta_engine.domain.players.calendar_lifecycle import CalendarPlayerLifecycleState
from beta_engine.domain.tournaments.calendar_global_slots import (
    GlobalCompetitionCheckpoint,
    GlobalTourState,
)


@dataclass(frozen=True)
class Opening:
    head_id: str
    clock: RunCalendar
    payload: dict
    world: CalendarInitialWorldState
    lifecycle: dict[int, CalendarPlayerLifecycleState]
    health: CalendarInitialHealthState
    cp: GlobalCompetitionCheckpoint
    state: GlobalTourState
    evidence = None
    source = None
