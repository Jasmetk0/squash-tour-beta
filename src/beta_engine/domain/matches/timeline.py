"""Immutable authoritative match timeline and its verifiable hash chain."""

from __future__ import annotations

from enum import Enum
from itertools import pairwise
from typing import Annotated, Literal, Self

from beta_engine.core.sport_arithmetic import total as sum
from pydantic import BaseModel, Field, model_validator

from beta_engine.domain.matches.content_hash import (
    canonical_sha256,
    create_with_input_hash,
    create_with_validated_hash,
    hash_check_deferred,
    model_sha256,
)
from beta_engine.domain.matches.timing import RestartDecisionFactor, RestartIntent


class ReadinessComponent(str, Enum):
    SERVER = "SERVER"
    RECEIVER = "RECEIVER"
    OFFICIAL = "OFFICIAL"
    COURT = "COURT"


class MatchTimelineEventBase(BaseModel):
    match_id: str = Field(min_length=1)
    timeline_index: int = Field(ge=1)
    elapsed_seconds: float = Field(ge=0)
    previous_event_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    event_hash_algorithm: Literal["sha256"] = "sha256"
    event_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @classmethod
    def create(cls, **values: object) -> Self:
        return create_with_input_hash(cls, values, "event_hash", cls._event_hash)

    @classmethod
    def _create_from_engine(cls, **values: object) -> Self:
        return create_with_validated_hash(cls, values, "event_hash", cls._event_hash)

    @classmethod
    def _event_hash(cls, event: MatchTimelineEventBase) -> str:
        known = model_sha256(event, ("event_hash", "event_hash_algorithm"))
        if known is not None:
            return known
        return cls._content_hash(
            event.model_dump(mode="json", exclude={"event_hash", "event_hash_algorithm"})
        )

    @model_validator(mode="after")
    def validate_event_hash(self) -> MatchTimelineEventBase:
        if hash_check_deferred(self):
            return self  # The engine factory hashes this validated value.
        if self.event_hash != self._event_hash(self):
            raise ValueError("match timeline event hash mismatch")
        return self

    @staticmethod
    def _content_hash(payload: dict[str, object]) -> str:
        return canonical_sha256(payload)


class RallyTimelineEvent(MatchTimelineEventBase):
    schema_version: Literal["rally_timeline_event.v1"] = "rally_timeline_event.v1"
    event_type: Literal["RALLY"] = "RALLY"
    rally_index: int = Field(ge=1)
    set_number: int = Field(ge=1)
    rally_event_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    elapsed_seconds: float = Field(gt=0)


class BetweenRallyIntervalEvent(MatchTimelineEventBase):
    schema_version: Literal["between_rally_interval_event.v1"] = (
        "between_rally_interval_event.v1"
    )
    event_type: Literal["BETWEEN_RALLY_INTERVAL"] = "BETWEEN_RALLY_INTERVAL"
    after_rally_index: int = Field(ge=1)
    set_number: int = Field(ge=1)
    server_player_id: str = Field(min_length=1)
    receiver_player_id: str = Field(min_length=1)
    server_intent: RestartIntent
    receiver_intent: RestartIntent
    server_decision_factors: tuple[RestartDecisionFactor, ...]
    receiver_decision_factors: tuple[RestartDecisionFactor, ...]
    server_ready_seconds: float = Field(ge=0)
    receiver_ready_seconds: float = Field(ge=0)
    official_ready_seconds: float = Field(ge=0)
    court_ready_seconds: float = Field(ge=0)
    dominant_readiness: ReadinessComponent
    conduct_outcome: Literal["NONE"] = "NONE"
    interval_seed: str = Field(pattern=r"^[0-9]+$")

    @model_validator(mode="after")
    def validate_readiness(self) -> BetweenRallyIntervalEvent:
        if self.server_player_id == self.receiver_player_id:
            raise ValueError("between-rally server and receiver must be distinct")
        readiness = {
            ReadinessComponent.SERVER: self.server_ready_seconds,
            ReadinessComponent.RECEIVER: self.receiver_ready_seconds,
            ReadinessComponent.OFFICIAL: self.official_ready_seconds,
            ReadinessComponent.COURT: self.court_ready_seconds,
        }
        maximum = round(max(readiness.values()), 3)
        if self.elapsed_seconds != maximum:
            raise ValueError("between-rally elapsed time must equal maximum readiness")
        if readiness[self.dominant_readiness] != max(readiness.values()):
            raise ValueError(
                "between-rally dominant readiness is not a maximum component"
            )
        return self


class GameBreakEvent(MatchTimelineEventBase):
    schema_version: Literal["game_break_event.v1"] = "game_break_event.v1"
    event_type: Literal["GAME_BREAK"] = "GAME_BREAK"
    after_rally_index: int = Field(ge=1)
    completed_set_number: int = Field(ge=1)
    nominal_seconds: float = Field(gt=0)
    duration_source: Literal["NOMINAL_RULE"] = "NOMINAL_RULE"
    dynamic_recovery_applied: bool = False

    @model_validator(mode="after")
    def validate_nominal_duration(self) -> GameBreakEvent:
        if self.elapsed_seconds != self.nominal_seconds:
            raise ValueError(
                "pre-alpha game break must use its stored nominal duration"
            )
        return self


class ObjectiveDelayEvent(MatchTimelineEventBase):
    schema_version: Literal["objective_delay_event.v1"] = "objective_delay_event.v1"
    event_type: Literal["OBJECTIVE_DELAY"] = "OBJECTIVE_DELAY"
    after_rally_index: int = Field(ge=1)
    set_number: int = Field(ge=1)
    reason: Literal["COURT_CONDITION", "EXTERNAL_DISTRACTION", "BROKEN_BALL"]
    interruption_elapsed_seconds: float = Field(gt=0, allow_inf_nan=False)
    restart_ready_seconds: float = Field(ge=0)
    dynamic_recovery_applied: Literal[True] = True

    @model_validator(mode="after")
    def validate_duration(self) -> ObjectiveDelayEvent:
        if self.elapsed_seconds != round(
            max(self.interruption_elapsed_seconds, self.restart_ready_seconds), 3
        ):
            raise ValueError(
                "objective delay must count overlapping readiness only once"
            )
        return self


MatchTimelineEvent = Annotated[
    RallyTimelineEvent
    | BetweenRallyIntervalEvent
    | GameBreakEvent
    | ObjectiveDelayEvent,
    Field(discriminator="event_type"),
]


class MatchTimelineLog(BaseModel):
    schema_version: Literal["match_timeline_log.v1", "match_timeline_log.v2"] = (
        "match_timeline_log.v1"
    )
    match_id: str = Field(min_length=1)
    input_snapshot_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    events: tuple[MatchTimelineEvent, ...]
    total_timeline_events: int = Field(ge=0)
    rally_event_count: int = Field(ge=0)
    between_rally_interval_count: int = Field(ge=0)
    game_break_count: int = Field(ge=0)
    objective_delay_count: int = Field(default=0, ge=0)
    objective_delay_elapsed_seconds: float = Field(default=0, ge=0)
    rally_elapsed_seconds: float = Field(ge=0)
    between_rally_elapsed_seconds: float = Field(ge=0)
    game_break_elapsed_seconds: float = Field(ge=0)
    total_elapsed_seconds: float = Field(ge=0)
    unsupported_timeline_components: tuple[
        Literal[
            "medical_breaks",
            "objective_delay_events",
            "dynamic_stamina_recovery",
            "conduct_escalation",
            "non_scoring_replay_rallies",
            "variable_game_break_duration",
            "restart_rhythm_effects",
            "full_situational_restart_ai",
        ],
        ...,
    ] = (
        "medical_breaks",
        "objective_delay_events",
        "dynamic_stamina_recovery",
        "conduct_escalation",
        "non_scoring_replay_rallies",
        "variable_game_break_duration",
        "restart_rhythm_effects",
        "full_situational_restart_ai",
    )
    match_log_hash_algorithm: Literal["sha256"] = "sha256"
    match_log_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @staticmethod
    def _summarize_events(
        events: list[MatchTimelineEvent],
    ) -> dict[str, int | float]:
        counts = {
            "RALLY": 0,
            "BETWEEN_RALLY_INTERVAL": 0,
            "GAME_BREAK": 0,
            "OBJECTIVE_DELAY": 0,
        }
        totals = {
            "RALLY": 0.0,
            "BETWEEN_RALLY_INTERVAL": 0.0,
            "GAME_BREAK": 0.0,
            "OBJECTIVE_DELAY": 0.0,
        }
        for event in events:
            event_type = event.event_type
            counts[event_type] += 1
            totals[event_type] += event.elapsed_seconds
        rally_s = round(totals["RALLY"], 3)
        interval_s = round(totals["BETWEEN_RALLY_INTERVAL"], 3)
        break_s = round(totals["GAME_BREAK"], 3)
        delay_s = round(totals["OBJECTIVE_DELAY"], 3)
        return {
            "rally_event_count": counts["RALLY"],
            "between_rally_interval_count": counts["BETWEEN_RALLY_INTERVAL"],
            "game_break_count": counts["GAME_BREAK"],
            "objective_delay_count": counts["OBJECTIVE_DELAY"],
            "rally_elapsed_seconds": rally_s,
            "between_rally_elapsed_seconds": interval_s,
            "game_break_elapsed_seconds": break_s,
            "objective_delay_elapsed_seconds": delay_s,
            "total_elapsed_seconds": round(rally_s + interval_s + break_s + delay_s, 3),
        }

    @classmethod
    def _build_log_values(
        cls,
        match_id: str,
        input_snapshot_hash: str,
        events: list[MatchTimelineEvent],
        flags: tuple[bool, bool],
    ) -> dict[str, object]:
        dynamic_stamina_recovery, rules_applied = flags
        unsupported = list(cls.model_fields["unsupported_timeline_components"].default)
        if dynamic_stamina_recovery:
            unsupported.remove("dynamic_stamina_recovery")
        if rules_applied:
            unsupported.remove("non_scoring_replay_rallies")
            unsupported.remove("objective_delay_events")
        summary = cls._summarize_events(events)
        return {
            "schema_version": (
                "match_timeline_log.v2" if rules_applied else "match_timeline_log.v1"
            ),
            "match_id": match_id,
            "input_snapshot_hash": input_snapshot_hash,
            "events": tuple(events),
            "total_timeline_events": len(events),
            **summary,
            "unsupported_timeline_components": tuple(unsupported),
            "match_log_hash_algorithm": "sha256",
            "match_log_hash": events[-1].event_hash if events else input_snapshot_hash,
        }

    @classmethod
    def create(
        cls,
        *,
        match_id: str,
        input_snapshot_hash: str,
        events: list[MatchTimelineEvent],
        dynamic_stamina_recovery: bool = False,
        rules_applied: bool = False,
    ) -> MatchTimelineLog:
        values = cls._build_log_values(
            match_id,
            input_snapshot_hash,
            events,
            (dynamic_stamina_recovery, rules_applied),
        )
        return cls(**values)

    @classmethod
    def _construct_from_engine(
        cls,
        match_id: str,
        input_snapshot_hash: str,
        events: list[MatchTimelineEvent],
        flags: tuple[bool, bool],
    ) -> MatchTimelineLog:
        # Engine-created timeline events are already validated and hashed once.
        values = cls._build_log_values(match_id, input_snapshot_hash, events, flags)
        return cls.model_construct(**values).validate_chain_and_totals()

    @model_validator(mode="after")
    def validate_chain_and_totals(self) -> MatchTimelineLog:
        if self.schema_version == "match_timeline_log.v2" and any(
            item in self.unsupported_timeline_components
            for item in ("non_scoring_replay_rallies", "objective_delay_events")
        ):
            raise ValueError(
                "v2 timeline cannot mark replay or objective delays unsupported"
            )
        delays = [
            event for event in self.events if event.event_type == "OBJECTIVE_DELAY"
        ]
        if self.schema_version == "match_timeline_log.v1" and (
            delays or self.objective_delay_count or self.objective_delay_elapsed_seconds
        ):
            raise ValueError("legacy timeline cannot contain objective delays")
        if self.objective_delay_count != len(
            delays
        ) or self.objective_delay_elapsed_seconds != round(
            sum(event.elapsed_seconds for event in delays), 3
        ):
            raise ValueError("match timeline objective delay totals mismatch")
        previous_hash = self.input_snapshot_hash
        previous_event: MatchTimelineEvent | None = None
        rally_indices: list[int] = []
        for expected_index, event in enumerate(self.events, start=1):
            if (
                event.match_id != self.match_id
                or event.timeline_index != expected_index
            ):
                raise ValueError(
                    "match timeline has mismatched identity or event order"
                )
            if event.previous_event_hash != previous_hash:
                raise ValueError("match timeline hash chain is broken")
            if event.event_type == "RALLY":
                rally_indices.append(event.rally_index)
            elif previous_event is None or previous_event.event_type != "RALLY":
                raise ValueError("match timeline time event must follow a rally")
            if (
                previous_event is not None
                and previous_event.event_type != "RALLY"
                and event.event_type != "RALLY"
            ):
                raise ValueError("match timeline cannot contain adjacent time events")
            previous_hash = event.event_hash
            previous_event = event
        if rally_indices != list(range(1, len(rally_indices) + 1)):
            raise ValueError("match timeline rally references are not contiguous")
        if self.events and self.events[0].event_type != "RALLY":
            raise ValueError("match timeline must start with a rally")
        if self.events and self.events[-1].event_type in {
            "BETWEEN_RALLY_INTERVAL",
            "OBJECTIVE_DELAY",
        }:
            raise ValueError("between-rally interval cannot end a match timeline")
        rally_positions = [
            index
            for index, event in enumerate(self.events)
            if event.event_type == "RALLY"
        ]
        for left, right in pairwise(rally_positions):
            current = self.events[left]
            following = self.events[right]
            elapsed = self.events[left + 1 : right]
            if len(elapsed) != 1:
                raise ValueError(
                    "match timeline requires one elapsed event between rallies"
                )
            expected_type = (
                "BETWEEN_RALLY_INTERVAL"
                if current.set_number == following.set_number
                else "GAME_BREAK"
            )
            if elapsed[0].event_type != expected_type and not (
                expected_type == "BETWEEN_RALLY_INTERVAL"
                and elapsed[0].event_type == "OBJECTIVE_DELAY"
            ):
                raise ValueError(
                    "match timeline uses the wrong event between rally sets"
                )
            if elapsed[0].after_rally_index != current.rally_index:
                raise ValueError(
                    "match timeline elapsed event references the wrong rally"
                )
            if (
                elapsed[0].event_type in {"BETWEEN_RALLY_INTERVAL", "OBJECTIVE_DELAY"}
                and elapsed[0].set_number != current.set_number
            ) or (
                elapsed[0].event_type == "GAME_BREAK"
                and elapsed[0].completed_set_number != current.set_number
            ):
                raise ValueError(
                    "match timeline elapsed event references the wrong set"
                )
            if following.set_number not in {
                current.set_number,
                current.set_number + 1,
            }:
                raise ValueError("match timeline set order is broken")

        event_groups = {
            "RALLY": [event for event in self.events if event.event_type == "RALLY"],
            "BETWEEN_RALLY_INTERVAL": [
                event
                for event in self.events
                if event.event_type == "BETWEEN_RALLY_INTERVAL"
            ],
            "GAME_BREAK": [
                event for event in self.events if event.event_type == "GAME_BREAK"
            ],
        }
        if self.total_timeline_events != len(self.events):
            raise ValueError("match timeline total event count mismatch")
        if self.rally_event_count != len(event_groups["RALLY"]):
            raise ValueError("match timeline rally event count mismatch")
        if self.between_rally_interval_count != len(
            event_groups["BETWEEN_RALLY_INTERVAL"]
        ):
            raise ValueError("match timeline between-rally count mismatch")
        if self.game_break_count != len(event_groups["GAME_BREAK"]):
            raise ValueError("match timeline game-break count mismatch")

        expected_rally_seconds = round(
            sum(event.elapsed_seconds for event in event_groups["RALLY"]), 3
        )
        expected_interval_seconds = round(
            sum(
                event.elapsed_seconds
                for event in event_groups["BETWEEN_RALLY_INTERVAL"]
            ),
            3,
        )
        expected_game_break_seconds = round(
            sum(event.elapsed_seconds for event in event_groups["GAME_BREAK"]),
            3,
        )
        if self.rally_elapsed_seconds != expected_rally_seconds:
            raise ValueError("match timeline rally elapsed time mismatch")
        if self.between_rally_elapsed_seconds != expected_interval_seconds:
            raise ValueError("match timeline between-rally elapsed time mismatch")
        if self.game_break_elapsed_seconds != expected_game_break_seconds:
            raise ValueError("match timeline game-break elapsed time mismatch")
        if self.total_elapsed_seconds != round(
            expected_rally_seconds
            + expected_interval_seconds
            + expected_game_break_seconds
            + self.objective_delay_elapsed_seconds,
            # Objective interruptions overlap ordinary readiness, not another gap.
            3,
        ):
            raise ValueError("match timeline total elapsed time mismatch")
        if self.match_log_hash != previous_hash:
            raise ValueError("match timeline final hash mismatch")
        return self
