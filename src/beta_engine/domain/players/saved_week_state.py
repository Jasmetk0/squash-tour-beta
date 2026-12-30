"""Pure schema dispatch for Saved Health and lifecycle week payloads."""

import json

from beta_engine.domain.players.calendar_health import CalendarHealthState
from beta_engine.domain.players.calendar_initial_health import (
    CalendarInitialHealthState,
)
from beta_engine.domain.players.calendar_lifecycle import (
    CalendarPlayerLifecycleState,
    CalendarTourLifecycleState,
)
from beta_engine.domain.players.calendar_native_health_transition import (
    CalendarNativeHealthTransitionState,
)
from beta_engine.domain.players.health import PlayerHealthWeekState
from beta_engine.domain.players.lifecycle import PlayerLifecycleWeekState


def _parse_health_json(raw):
    value = json.loads(raw)
    if (
        isinstance(value, dict)
        and value.get("schema_version") == "calendar_initial_health_state.v1"
    ):
        return CalendarInitialHealthState.model_validate_json(raw)
    if (
        isinstance(value, dict)
        and value.get("schema_version") == "player_health_calendar_state.v2"
    ):
        return CalendarHealthState.model_validate_json(raw)
    if (
        isinstance(value, dict)
        and value.get("schema_version") == "player_health_calendar_state.v3"
    ):
        return CalendarNativeHealthTransitionState.model_validate_json(raw)
    return PlayerHealthWeekState.model_validate_json(raw)

def _parse_lifecycle_json(raw):
    value = json.loads(raw)
    if isinstance(value, dict) and value.get("schema_version") == "player_lifecycle_calendar_state.v2":
        return CalendarPlayerLifecycleState.model_validate_json(raw)
    if isinstance(value, dict) and value.get("schema_version") == "player_lifecycle_calendar_state.v3":
        return CalendarTourLifecycleState.model_validate_json(raw)
    if isinstance(value, dict) and value.get("schema_version") == "player_lifecycle_calendar_state.v4":
        from beta_engine.domain.players.calendar_prospect_birth import (
            CalendarTourLifecycleIntakeState,
        )
        return CalendarTourLifecycleIntakeState.model_validate_json(raw)
    if isinstance(value, dict) and value.get("schema_version") == "player_lifecycle_calendar_state.v5":
        from beta_engine.domain.players.calendar_opening_intake import (
            CalendarOpeningIntakeState,
        )

        return CalendarOpeningIntakeState.model_validate_json(raw)
    return PlayerLifecycleWeekState.model_validate_json(raw)
