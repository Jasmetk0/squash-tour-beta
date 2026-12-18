"""Explicit initial health baseline; later health events need calendar-owned dates."""

from typing import Literal

from pydantic import Field, model_validator

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.health import PlayerHealthProfile
from beta_engine.domain.rankings.official import FrozenInput
from beta_engine.domain.run_packages import canonical_hash


class CalendarInitialHealthRequest(FrozenInput):
    command_id: str = Field(min_length=1, max_length=128)
    expected_saved_head: str = Field(min_length=1)
    expected_draft_version: int = Field(ge=0)
    expected_population_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    initialization_policy: Literal["fresh_without_history.v1"] = (
        "fresh_without_history.v1"
    )
    audit_label: str = Field(min_length=1, max_length=160)
    audit_reason: str = Field(min_length=1, max_length=1000)

    def fingerprint(self, run_id, branch_id):
        return canonical_hash(
            {
                "run_id": run_id,
                "branch_id": branch_id,
                "request": self.model_dump(mode="json"),
            }
        )


class CalendarInitialHealthState(FrozenInput):
    schema_version: Literal["calendar_initial_health_state.v1"] = (
        "calendar_initial_health_state.v1"
    )
    run_id: str = Field(min_length=1)
    branch_id: str = Field(min_length=1)
    week: RunWeekPosition
    players: tuple[PlayerHealthProfile, ...] = Field(min_length=1)
    source_initial_world_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    predecessor_fingerprint: None = None
    initialization_policy: Literal["fresh_without_history.v1"] = (
        "fresh_without_history.v1"
    )
    command_id: str = Field(min_length=1, max_length=128)
    request_fingerprint: str = Field(pattern=r"^[0-9a-f]{64}$")
    audit_label: str = Field(min_length=1, max_length=160)
    audit_reason: str = Field(min_length=1, max_length=1000)

    @model_validator(mode="after")
    def validate_baseline(self):
        if self.week.ordinal != 0:
            raise ValueError("Initial health requires opening Week 1")
        ids = tuple(p.player_id for p in self.players)
        if ids != tuple(sorted(set(ids))):
            raise ValueError("Initial health requires canonical distinct players")
        if any(p.records or p.permanent_consequences for p in self.players):
            raise ValueError(
                "Fresh initial health cannot contain invented history or legacy event dates"
            )
        return self

    @property
    def fingerprint(self):
        return canonical_hash(self.model_dump(mode="json"))


def build_fresh_calendar_health(world, life, request):
    """Build the same fresh, history-free Health for either persistence adapter."""
    return CalendarInitialHealthState(
        run_id=world.run_id,
        branch_id=world.branch_id,
        week=life.week,
        players=tuple(
            PlayerHealthProfile(player_id=p.player_id) for p in life.players
        ),
        source_initial_world_fingerprint=world.fingerprint,
        command_id=request.command_id,
        request_fingerprint=request.fingerprint(world.run_id, world.branch_id),
        audit_label=request.audit_label,
        audit_reason=request.audit_reason,
    )
