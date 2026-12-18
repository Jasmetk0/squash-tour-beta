"""Read the Saved InitialWorld component without touching ORM storage."""

from __future__ import annotations

import json
from contextlib import contextmanager
from contextvars import ContextVar
from typing import TYPE_CHECKING

from beta_engine.application.initial_world import (
    InitialWorldState,
    parse_initial_world_json,
)

if TYPE_CHECKING:
    from beta_engine.application.calendar_initial_world import CalendarInitialWorldState


INITIAL_WORLD_COMPONENT_KEY = "initial_world"

# Parsed Saved InitialWorld components of ONE Week/Season Transition preparation,
# keyed by the exact JSON text that was parsed (see ``saved_initial_world_parse_scope``).
_PREPARATION_PARSES: ContextVar[dict | None] = ContextVar(
    "saved_initial_world_preparation_parses", default=None
)


@contextmanager
def saved_initial_world_parse_scope():
    """Parse each identical Saved InitialWorld text at most once in this scope.

    A native transition loads its Saved lifecycle and Health inputs, and each of
    those loaders independently loads the same InitialWorld component again. A
    Master v87 world recomputes its whole opening Turn Pro evidence on every
    parse, so one preparation used to repeat that three times. Inside the scope
    the frozen model parsed from exactly the same text is reused; a parse that
    raised is never remembered, and every identity, fingerprint, Run clock and
    lifecycle check below still runs for every call. Nothing is kept after the
    scope, crosses an operation or is persisted. Outside the scope every call
    parses freshly, exactly as before.
    """
    token = _PREPARATION_PARSES.set({}) if _PREPARATION_PARSES.get() is None else None
    try:
        yield
    finally:
        if token is not None:
            _PREPARATION_PARSES.reset(token)


def _parse_saved_initial_world_text(text: str, parse):
    parses = _PREPARATION_PARSES.get()
    if parses is None:
        return parse(text)
    state = parses.get(text)
    if state is None:
        state = parse(text)
        parses[text] = state
    return state


def load_saved_initial_world(
    payload: dict, *, run_id: str, branch_id: str, parse=parse_initial_world_json
) -> InitialWorldState | CalendarInitialWorldState | None:
    component = payload.get("content", {}).get(INITIAL_WORLD_COMPONENT_KEY)
    if component is None:
        return None
    if not isinstance(component, dict) or set(component) != {"fingerprint", "state"}:
        raise ValueError("Invalid Saved Revision initial-world component")
    state = _parse_saved_initial_world_text(json.dumps(component["state"]), parse)
    if (state.run_id, state.branch_id, state.fingerprint) != (
        run_id,
        branch_id,
        component["fingerprint"],
    ):
        raise ValueError("Saved initial-world identity or fingerprint mismatch")
    if state.schema_version == "initial_world_state.v2":
        run_snapshot = payload.get("run", {})
        snapshot_calendar = run_snapshot.get("run_calendar")
        population_origin = state.run_calendar.to_metadata()
        if snapshot_calendar != population_origin:
            # Run-wide horizon extension does not regenerate the original
            # population. Only a hash-signed Saved Revision with the explicit
            # *original population clock* may preserve the old component.
            # W/offset/start never change; shortening is never permitted.
            from beta_engine.domain.calendar.run_calendar import RunCalendar
            origin = run_snapshot.get("run_calendar_content_origin")
            if origin != population_origin:
                raise ValueError("Saved calendar InitialWorld disagrees with the revision's Run clock")
            current = RunCalendar.from_metadata(snapshot_calendar)
            basis = RunCalendar.from_metadata(origin)
            if (
                current.weeks_per_year != basis.weeks_per_year
                or current.season_start_year_week != basis.season_start_year_week
                or current.start_year != basis.start_year
                or current.season_count <= basis.season_count
            ):
                raise ValueError("Saved InitialWorld extension provenance has incompatible clocks")
        if payload.get("content", {}).get("player_lifecycle") is None:
            raise ValueError("Saved calendar InitialWorld has no lifecycle component")
    return state
