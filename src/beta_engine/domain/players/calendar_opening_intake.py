"""Adopt scheduled 15th birthdays after the initial pool, before play at ordinal zero."""

from typing import Literal

from pydantic import model_validator

from beta_engine.domain.players.calendar_lifecycle import (
    CalendarPlayerLifecycleIdentity,
    CalendarPlayerLifecycleState,
)
from beta_engine.domain.players.calendar_prospect_birth import (
    CalendarProspectBirthEvent,
    _birth_event,
)


def _prospect(birth):
    return CalendarPlayerLifecycleIdentity(
        player_id=birth.player_id,
        birth_year=birth.birth_year,
        birth_year_week=birth.birth_year_week,
        age=15,
        source_generation_fingerprint=birth.source_generation_fingerprint,
    )


def _scope(state):
    return {
        "run_id": state.run_id,
        "branch_id": state.branch_id,
        "week": state.week,
        "policy": state.policy,
        "sport_rng": state.sport_rng,
        "source_initial_world_fingerprint": state.source_initial_world_fingerprint,
    }


class CalendarOpeningIntakeState(CalendarPlayerLifecycleState):
    """Parentless W1. Only the event has a predecessor, the unmodified v2 pool."""

    schema_version: Literal["player_lifecycle_calendar_state.v5"] = "player_lifecycle_calendar_state.v5"
    birth_event: CalendarProspectBirthEvent

    def initial_pool(self):
        arrivals = {birth.player_id for birth in self.birth_event.births}
        return CalendarPlayerLifecycleState(
            **_scope(self), players=tuple(p for p in self.players if p.player_id not in arrivals),
        )

    @model_validator(mode="after")
    def check_opening(self):
        event = self.birth_event
        if (
            self.sport_rng is None or not event.births
            or (event.run_id, event.branch_id) != (self.run_id, self.branch_id)
            or event.target_week != self.week
            or event.predecessor_fingerprint != self.initial_pool().fingerprint
        ):
            raise ValueError("Opening intake does not match the initial pool")
        people = {player.player_id: player for player in self.players}
        if any(people.get(b.player_id) != _prospect(b) for b in event.births):
            raise ValueError("Opening arrival must be an unentered prospect with signed identity")
        return self


def admit_opening(pool, source, world_package_id):
    """Bind W1 to its signed source without advancing the clock or inventing a prior week."""
    if (
        type(pool) is not CalendarPlayerLifecycleState or pool.week.ordinal != 0
        or pool.sport_rng is None or source is None or source.run_id != pool.run_id
    ):
        raise ValueError("Opening intake requires the original v3 pool and its Run source")
    event = _birth_event(pool, pool.week, source.for_week(0), world_package_id)
    if not event.births:
        return pool
    players = (*pool.players, *(_prospect(b) for b in event.births))
    return CalendarOpeningIntakeState(
        **_scope(pool), players=tuple(sorted(players, key=lambda p: p.player_id)), birth_event=event,
    )
