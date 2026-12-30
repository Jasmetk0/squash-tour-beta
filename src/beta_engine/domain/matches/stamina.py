"""Versioned physical-stamina calibration and authoritative transition log."""

from __future__ import annotations

from enum import Enum
from beta_engine.core.sport_arithmetic import round_places, stamina_power as _power
from typing import TYPE_CHECKING, Literal, Self

from pydantic import BaseModel, Field, model_validator

from beta_engine.domain.matches.content_hash import (
    canonical_sha256,
    create_with_input_hash,
    create_with_validated_hash,
    hash_check_deferred,
    model_sha256,
)
from beta_engine.domain.matches.rallies import RallyEvent
from beta_engine.domain.matches.timeline import MatchTimelineLog

if TYPE_CHECKING:
    from beta_engine.domain.matches.models import MatchContext, MatchParticipantContext


def _round(value: float) -> float:
    return round_places(value, 4)


def _clamp(value: float, minimum: float, maximum: float) -> float:
    if value <= minimum:
        return minimum
    if value >= maximum:
        return maximum
    return value


class StaminaDimension(str, Enum):
    EXPLOSIVE = "EXPLOSIVE"
    RALLY = "RALLY"
    MATCH = "MATCH"


# Iterating an Enum class rebuilds a generator over its members on every call;
# the hot stamina paths use this tuple (same members, same definition order).
_DIMENSIONS: tuple[StaminaDimension, ...] = tuple(StaminaDimension)
_DIMENSION_SET: frozenset[StaminaDimension] = frozenset(_DIMENSIONS)
_MATCH_LIMITS_RECOVERY_VERSIONS: frozenset[str] = frozenset(
    {
        "pre_alpha_physical_v2",
        "pre_alpha_physical_v3",
        "pre_alpha_physical_v4",
    }
)


class StaminaTransitionCause(str, Enum):
    RALLY_WORKLOAD = "RALLY_WORKLOAD"
    BETWEEN_RALLY_RECOVERY = "BETWEEN_RALLY_RECOVERY"
    GAME_BREAK_RECOVERY = "GAME_BREAK_RECOVERY"
    OBJECTIVE_DELAY_RECOVERY = "OBJECTIVE_DELAY_RECOVERY"


class StaminaBarProfile(BaseModel):
    dimension: StaminaDimension
    capacity: float = Field(gt=0, le=100)
    workload_cost_factor: float = Field(gt=0)
    recovery_per_second: float = Field(ge=0)


def _aligned(bars: tuple[StaminaBarProfile | StaminaBarState, ...]) -> bool:
    return (bars[0].dimension, bars[1].dimension, bars[2].dimension) == _DIMENSIONS


def _first(bars: tuple, dimension: StaminaDimension):
    for bar in bars:
        if bar.dimension == dimension:
            return bar
    raise StopIteration  # as next() on the exhausted search did


def _in_order(bars: tuple) -> tuple:
    if len(bars) == 3 and _aligned(bars):
        return bars
    explosive, rally, match = _DIMENSIONS
    return _first(bars, explosive), _first(bars, rally), _first(bars, match)


class PlayerStaminaProfile(BaseModel):
    player_id: str = Field(min_length=1)
    initial_readiness_factor: float = Field(gt=0, le=1.2)
    bars: tuple[StaminaBarProfile, ...]

    @model_validator(mode="after")
    def validate_dimensions(self) -> PlayerStaminaProfile:
        if {bar.dimension for bar in self.bars} != _DIMENSION_SET:
            raise ValueError("stamina profile requires every physical dimension once")
        if len(self.bars) != len(_DIMENSIONS):
            raise ValueError("stamina profile contains duplicate dimensions")
        return self

    def bars_in_order(self) -> tuple[StaminaBarProfile, ...]:
        """The bars as explosive, rally, match, whatever order they are kept in."""

        return _in_order(self.bars)

    def bar(self, dimension: StaminaDimension) -> StaminaBarProfile:
        for bar in self.bars:
            if bar.dimension == dimension:
                return bar
        raise StopIteration  # as next() on the exhausted search did


class EffectiveMatchStaminaSnapshot(BaseModel):
    """Hash-protected, replaceable pre-alpha calibration used by one match."""

    schema_version: Literal[
        "effective_match_stamina.v1",
        "effective_match_stamina.v2",
        "effective_match_stamina.v3",
    ] = "effective_match_stamina.v3"
    calibration_version: Literal[
        "pre_alpha_physical_v1",
        "pre_alpha_physical_v2",
        "pre_alpha_physical_v3",
        "pre_alpha_physical_v4",
    ] = "pre_alpha_physical_v4"
    player_profiles: tuple[PlayerStaminaProfile, PlayerStaminaProfile]
    outcome_effect_applied: bool = True
    pre_rally_effort_applied: bool = False
    within_rally_effort_applied: bool = False
    unsupported_components: tuple[
        Literal[
            "stamina_outcome_coupling",
            "within_rally_effort_changes",
            "within_rally_explosive_recovery",
            "carried_reserves_between_matches",
            "injury_specific_cost_profiles",
        ],
        ...,
    ] = (
        "within_rally_effort_changes",
        "within_rally_explosive_recovery",
        "carried_reserves_between_matches",
        "injury_specific_cost_profiles",
    )

    @classmethod
    def create(
        cls,
        *,
        context: MatchContext,
        outcome_effect_applied: bool = True,
    ) -> EffectiveMatchStaminaSnapshot:
        unsupported = list(cls.model_fields["unsupported_components"].default)
        calibration_version = (
            "pre_alpha_physical_v4"
            if outcome_effect_applied
            else "pre_alpha_physical_v1"
        )
        if not outcome_effect_applied:
            unsupported.insert(0, "stamina_outcome_coupling")
        else:
            unsupported.remove("within_rally_effort_changes")
        return cls(
            schema_version=(
                "effective_match_stamina.v3"
                if outcome_effect_applied
                else "effective_match_stamina.v1"
            ),
            calibration_version=calibration_version,
            player_profiles=(
                cls._profile(context.player_a),
                cls._profile(context.player_b),
            ),
            outcome_effect_applied=outcome_effect_applied,
            pre_rally_effort_applied=outcome_effect_applied,
            within_rally_effort_applied=outcome_effect_applied,
            unsupported_components=tuple(unsupported),
        )

    def snapshot_payload(self) -> dict[str, object]:
        payload = self.model_dump(mode="json")
        if self.schema_version in {
            "effective_match_stamina.v1",
            "effective_match_stamina.v2",
        }:
            payload.pop("within_rally_effort_applied", None)
        if self.schema_version == "effective_match_stamina.v1":
            payload.pop("pre_rally_effort_applied", None)
        return payload

    @classmethod
    def _profile(cls, participant: MatchParticipantContext) -> PlayerStaminaProfile:
        player = participant.player
        readiness = _clamp(
            1.0
            + participant.fatigue_modifier * 0.55
            + participant.health_modifier * 0.35
            + participant.travel_modifier * 0.10,
            0.45,
            1.10,
        )
        # These formulas are an explicit, versioned calibration rather than canon.
        # They use only existing physical inputs and can be replaced without
        # reinterpreting historical matches.
        capacities = {
            StaminaDimension.EXPLOSIVE: 55
            + player.physical * 0.25
            + player.movement * 0.20,
            StaminaDimension.RALLY: 55
            + player.physical * 0.30
            + player.movement * 0.15,
            StaminaDimension.MATCH: 55
            + player.physical * 0.25
            + player.recovery * 0.20,
        }
        cost_factors = {
            StaminaDimension.EXPLOSIVE: 1.18 - player.movement * 0.0025,
            StaminaDimension.RALLY: 1.12 - player.physical * 0.0020,
            StaminaDimension.MATCH: 0.58 - player.physical * 0.0012,
        }
        recovery_rates = {
            StaminaDimension.EXPLOSIVE: 0.028
            + player.recovery * 0.00022
            + player.physical * 0.00010,
            StaminaDimension.RALLY: 0.018
            + player.recovery * 0.00017
            + player.physical * 0.00008,
            StaminaDimension.MATCH: 0.008
            + player.recovery * 0.00010
            + player.physical * 0.00005,
        }
        return PlayerStaminaProfile(
            player_id=player.player_id,
            initial_readiness_factor=_round(readiness),
            bars=tuple(
                StaminaBarProfile(
                    dimension=dimension,
                    capacity=_round(capacities[dimension]),
                    workload_cost_factor=_round(cost_factors[dimension]),
                    recovery_per_second=_round(recovery_rates[dimension]),
                )
                for dimension in StaminaDimension
            ),
        )

    @model_validator(mode="after")
    def validate_players(self) -> EffectiveMatchStaminaSnapshot:
        if len({profile.player_id for profile in self.player_profiles}) != 2:
            raise ValueError("effective stamina requires two distinct players")
        if self.schema_version == "effective_match_stamina.v1":
            if self.pre_rally_effort_applied or self.within_rally_effort_applied:
                raise ValueError("v1 effective stamina cannot activate rally effort")
        elif self.schema_version == "effective_match_stamina.v2" and (
            self.calibration_version != "pre_alpha_physical_v3"
            or not self.outcome_effect_applied
            or not self.pre_rally_effort_applied
            or self.within_rally_effort_applied
        ):
            raise ValueError("v2 effective stamina requires active v3 rally effort")
        elif self.schema_version == "effective_match_stamina.v3" and (
            self.calibration_version != "pre_alpha_physical_v4"
            or not self.outcome_effect_applied
            or not self.pre_rally_effort_applied
            or not self.within_rally_effort_applied
            or "within_rally_effort_changes" in self.unsupported_components
        ):
            raise ValueError("v3 effective stamina requires active hidden-rally effort")
        return self

    def profile_for(self, player_id: str) -> PlayerStaminaProfile:
        try:
            return next(
                profile
                for profile in self.player_profiles
                if profile.player_id == player_id
            )
        except StopIteration as exc:
            raise ValueError(f"no stamina profile for player '{player_id}'") from exc


class StaminaBarState(BaseModel):
    dimension: StaminaDimension
    capacity: float = Field(gt=0, le=100)
    current: float = Field(ge=0, le=100)

    @model_validator(mode="after")
    def validate_current(self) -> StaminaBarState:
        if self.current > self.capacity:
            raise ValueError("stamina current value cannot exceed capacity")
        return self


class PlayerStaminaState(BaseModel):
    player_id: str = Field(min_length=1)
    bars: tuple[StaminaBarState, ...]

    @model_validator(mode="after")
    def validate_dimensions(self) -> PlayerStaminaState:
        if len(self.bars) != len(_DIMENSIONS) or {
            bar.dimension for bar in self.bars
        } != _DIMENSION_SET:
            raise ValueError("stamina state requires every physical dimension once")
        return self

    def bars_in_order(self) -> tuple[StaminaBarState, ...]:
        """The bars as explosive, rally, match, whatever order they are kept in."""

        return _in_order(self.bars)

    def current(self, dimension: StaminaDimension) -> float:
        for bar in self.bars:
            if bar.dimension == dimension:
                return bar.current
        raise StopIteration  # as next() on the exhausted search did

    def capacity(self, dimension: StaminaDimension) -> float:
        for bar in self.bars:
            if bar.dimension == dimension:
                return bar.capacity
        raise StopIteration  # as next() on the exhausted search did


class PlayerStaminaDelta(BaseModel):
    player_id: str = Field(min_length=1)
    explosive: float
    rally: float
    match: float

    def for_dimension(self, dimension: StaminaDimension) -> float:
        return getattr(self, _DELTA_FIELDS[dimension])

    def changes_for(self, bars: tuple[StaminaBarState, ...]) -> tuple[float, ...]:
        """This change in the order of the given bars."""

        if len(bars) == 3 and _aligned(bars):
            return (self.explosive, self.rally, self.match)
        return tuple(self.for_dimension(bar.dimension) for bar in bars)


_DELTA_FIELDS: dict[StaminaDimension, str] = {
    StaminaDimension.EXPLOSIVE: "explosive",
    StaminaDimension.RALLY: "rally",
    StaminaDimension.MATCH: "match",
}


class PlayerStaminaWorkload(BaseModel):
    player_id: str = Field(min_length=1)
    workload_units: float = Field(ge=0)


_HASH_FIELDS = ("transition_hash", "transition_hash_algorithm")
_V1_HASH_FIELDS = (*_HASH_FIELDS, "player_workloads")


class StaminaTransition(BaseModel):
    schema_version: Literal["stamina_transition.v1", "stamina_transition.v2"] = (
        "stamina_transition.v1"
    )
    match_id: str = Field(min_length=1)
    transition_index: int = Field(ge=1)
    source_timeline_index: int = Field(ge=1)
    source_timeline_event_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    cause: StaminaTransitionCause
    elapsed_seconds: float = Field(gt=0)
    workload_units: float = Field(ge=0)
    player_workloads: tuple[PlayerStaminaWorkload, ...] = ()
    states_before: tuple[PlayerStaminaState, PlayerStaminaState]
    deltas: tuple[PlayerStaminaDelta, PlayerStaminaDelta]
    states_after: tuple[PlayerStaminaState, PlayerStaminaState]
    previous_transition_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    transition_hash_algorithm: Literal["sha256"] = "sha256"
    transition_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @classmethod
    def create(cls, **values: object) -> Self:
        return create_with_input_hash(
            cls, values, "transition_hash", cls._transition_hash,
        )

    @classmethod
    def _create_from_engine(cls, **values: object) -> Self:
        return create_with_validated_hash(
            cls, values, "transition_hash", cls._transition_hash,
        )

    @classmethod
    def _transition_hash(cls, transition: StaminaTransition) -> str:
        # Recovery events still use v1. Its historical payload omits
        # player_workloads, which the same model plan can exclude directly.
        exclude = _V1_HASH_FIELDS if transition.schema_version == "stamina_transition.v1" else _HASH_FIELDS
        known = model_sha256(transition, exclude)
        if known is not None:
            return known
        return cls._content_hash(cls._hash_payload(transition))

    def _validate_participants(self) -> None:
        b0, b1 = self.states_before
        a0, a1 = self.states_after
        d0, d1 = self.deltas
        ids = (b0.player_id, b1.player_id)
        if ids[0] == ids[1] or (a0.player_id, a1.player_id) != ids or (d0.player_id, d1.player_id) != ids:
            raise ValueError("stamina transition participants do not agree")
        if self.schema_version == "stamina_transition.v2":
            workloads = self.player_workloads
            if len(workloads) != 2 or (workloads[0].player_id, workloads[1].player_id) != ids:
                raise ValueError("individual workloads do not match participant order")
        elif self.player_workloads:
            raise ValueError("v1 stamina transition cannot carry individual workloads")

    @model_validator(mode="after")
    def validate_transition(self) -> StaminaTransition:
        self._validate_participants()
        has_workload = self.workload_units > 0 or any(
            workload.workload_units > 0 for workload in self.player_workloads
        )
        if has_workload and self.cause != StaminaTransitionCause.RALLY_WORKLOAD:
            raise ValueError("only rally workload transitions may carry workload")
        for before, delta, after in zip(
            self.states_before, self.deltas, self.states_after, strict=True
        ):
            self._validate_player_step(before, delta, after)
        if hash_check_deferred(self):
            return self  # The engine factory hashes this validated value.
        if self.transition_hash != self._transition_hash(self):
            raise ValueError("stamina transition hash mismatch")
        return self

    @classmethod
    def _validate_player_step(
        cls,
        before: PlayerStaminaState,
        delta: PlayerStaminaDelta,
        after: PlayerStaminaState,
    ) -> None:
        b_bars = before.bars
        a_bars = after.bars
        if _aligned(b_bars) and _aligned(a_bars):
            for idx, d_val in enumerate((delta.explosive, delta.rally, delta.match)):
                expected = _round(_clamp(b_bars[idx].current + d_val, 0, b_bars[idx].capacity))
                if a_bars[idx].current != expected:
                    raise ValueError("stamina transition delta does not match state")
            return
        for dimension in _DIMENSIONS:
            expected = _round(
                _clamp(
                    before.current(dimension) + delta.for_dimension(dimension),
                    0,
                    before.capacity(dimension),
                )
            )
            if after.current(dimension) != expected:
                raise ValueError("stamina transition delta does not match state")

    @staticmethod
    def _hash_payload(transition: StaminaTransition) -> dict[str, object]:
        payload = transition.model_dump(
            mode="json", exclude={"transition_hash", "transition_hash_algorithm"}
        )
        if transition.schema_version == "stamina_transition.v1":
            payload.pop("player_workloads", None)
        return payload

    @staticmethod
    def _content_hash(payload: dict[str, object]) -> str:
        return canonical_sha256(payload)


class MatchStaminaLog(BaseModel):
    schema_version: Literal[
        "match_stamina_log.v1", "match_stamina_log.v2", "match_stamina_log.v3"
    ] = "match_stamina_log.v3"
    match_id: str = Field(min_length=1)
    timeline_log_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    calibration_version: Literal[
        "pre_alpha_physical_v1",
        "pre_alpha_physical_v2",
        "pre_alpha_physical_v3",
        "pre_alpha_physical_v4",
    ]
    initial_states: tuple[PlayerStaminaState, PlayerStaminaState]
    transitions: tuple[StaminaTransition, ...]
    final_states: tuple[PlayerStaminaState, PlayerStaminaState]
    total_transitions: int = Field(ge=0)
    outcome_effect_applied: bool = False
    pre_rally_effort_applied: bool = False
    within_rally_effort_applied: bool = False
    unsupported_components: tuple[
        Literal[
            "stamina_outcome_coupling",
            "within_rally_effort_changes",
            "within_rally_explosive_recovery",
            "carried_reserves_between_matches",
            "injury_specific_cost_profiles",
        ],
        ...,
    ]
    match_log_hash_algorithm: Literal["sha256"] = "sha256"
    match_log_hash: str = Field(pattern=r"^[0-9a-f]{64}$")

    @classmethod
    def build(
        cls,
        *,
        context: MatchContext,
        timeline: MatchTimelineLog,
        rally_events: tuple[RallyEvent, ...],
        effective: EffectiveMatchStaminaSnapshot,
        live_memo: StaminaAdvanceMemo | None = None,
    ) -> MatchStaminaLog:
        player_ids = (
            context.player_a.player.player_id,
            context.player_b.player.player_id,
        )
        rally_by_hash = {event.event_hash: event for event in rally_events}
        initial = cls.create_initial_states(effective=effective, player_ids=player_ids)
        if live_memo is not None and not live_memo.matches_snapshot(effective):
            live_memo = None
        current = (
            live_memo.chain_start(effective=effective, initial_states=initial)
            if live_memo is not None
            else initial
        )
        transitions: list[StaminaTransition] = []
        previous_hash = timeline.match_log_hash
        for source in timeline.events:
            if source.event_type == "RALLY":
                rally = rally_by_hash[source.rally_event_hash]
                workload = cls.rally_workload(rally)
                player_workloads = cls.rally_player_workloads(rally)
                cause = StaminaTransitionCause.RALLY_WORKLOAD
            elif source.event_type == "BETWEEN_RALLY_INTERVAL":
                workload = 0.0
                player_workloads = None
                cause = StaminaTransitionCause.BETWEEN_RALLY_RECOVERY
            elif source.event_type == "OBJECTIVE_DELAY":
                workload = 0.0
                player_workloads = None
                cause = StaminaTransitionCause.OBJECTIVE_DELAY_RECOVERY
            else:
                workload = 0.0
                player_workloads = None
                cause = StaminaTransitionCause.GAME_BREAK_RECOVERY
            recorded = (
                live_memo.recorded(
                    effective=effective,
                    states=current,
                    cause=cause,
                    elapsed_seconds=source.elapsed_seconds,
                    workload_units=workload,
                    player_workload_units=player_workloads,
                )
                if live_memo is not None
                else None
            )
            deltas, after = recorded or cls.advance_states(
                effective=effective,
                states=current,
                cause=cause,
                elapsed_seconds=source.elapsed_seconds,
                workload_units=workload,
                player_workload_units=player_workloads,
            )
            transition = StaminaTransition._create_from_engine(
                schema_version=(
                    "stamina_transition.v2"
                    if player_workloads is not None
                    else "stamina_transition.v1"
                ),
                match_id=context.match_id,
                transition_index=len(transitions) + 1,
                source_timeline_index=source.timeline_index,
                source_timeline_event_hash=source.event_hash,
                cause=cause,
                elapsed_seconds=source.elapsed_seconds,
                workload_units=workload,
                player_workloads=tuple(
                    {"player_id": player_id, "workload_units": units}
                    for player_id, units in (player_workloads or {}).items()
                ),
                states_before=current,
                deltas=deltas,
                states_after=after,
                previous_transition_hash=previous_hash,
            )
            transitions.append(transition)
            current = after
            previous_hash = transition.transition_hash
        return cls.model_construct(
            schema_version=(
                "match_stamina_log.v3"
                if effective.within_rally_effort_applied
                else "match_stamina_log.v2"
                if effective.pre_rally_effort_applied
                else "match_stamina_log.v1"
            ),
            match_id=context.match_id,
            timeline_log_hash=timeline.match_log_hash,
            calibration_version=effective.calibration_version,
            initial_states=initial,
            transitions=tuple(transitions),
            final_states=current,
            total_transitions=len(transitions),
            outcome_effect_applied=effective.outcome_effect_applied,
            pre_rally_effort_applied=effective.pre_rally_effort_applied,
            within_rally_effort_applied=effective.within_rally_effort_applied,
            unsupported_components=effective.unsupported_components,
            match_log_hash_algorithm="sha256",
            match_log_hash=previous_hash,
        ).validate_chain()

    @staticmethod
    def _initial_state(profile: PlayerStaminaProfile) -> PlayerStaminaState:
        return PlayerStaminaState(
            player_id=profile.player_id,
            bars=tuple(
                StaminaBarState(
                    dimension=bar.dimension,
                    capacity=bar.capacity,
                    current=_round(
                        min(
                            bar.capacity,
                            bar.capacity * profile.initial_readiness_factor,
                        )
                    ),
                )
                for bar in profile.bars
            ),
        )

    @classmethod
    def create_initial_states(
        cls,
        *,
        effective: EffectiveMatchStaminaSnapshot,
        player_ids: tuple[str, str],
    ) -> tuple[PlayerStaminaState, PlayerStaminaState]:
        return (
            cls._initial_state(effective.profile_for(player_ids[0])),
            cls._initial_state(effective.profile_for(player_ids[1])),
        )

    @staticmethod
    def rally_workload(rally: RallyEvent) -> float:
        return MatchStaminaLog.workload_from_detail(
            elapsed_seconds=rally.elapsed_seconds,
            estimated_shot_count=rally.estimated_shot_count,
            abstract_segments=rally.abstract_segments,
        )

    @staticmethod
    def workload_from_detail(
        *,
        elapsed_seconds: float,
        estimated_shot_count: int,
        abstract_segments: int,
    ) -> float:
        return _round(
            0.45
            + elapsed_seconds * 0.05
            + estimated_shot_count * 0.025
            + abstract_segments * 0.03
        )

    @staticmethod
    def rally_player_workloads(rally: RallyEvent) -> dict[str, float] | None:
        if rally.effort_context is None:
            return None
        return {
            effort.player_id: effort.workload_units
            for effort in rally.effort_context.player_efforts
        }

    @staticmethod
    def _delta(
        profile: PlayerStaminaProfile,
        state: PlayerStaminaState,
        *,
        cause: StaminaTransitionCause,
        elapsed_seconds: float,
        workload_units: float,
        match_stamina_limits_recovery: bool,
    ) -> PlayerStaminaDelta:
        explosive, rally, match = profile.bars_in_order()
        if cause == StaminaTransitionCause.RALLY_WORKLOAD:
            return PlayerStaminaDelta(
                player_id=profile.player_id,
                explosive=_round(-workload_units * explosive.workload_cost_factor),
                rally=_round(-workload_units * rally.workload_cost_factor),
                match=_round(-workload_units * match.workload_cost_factor),
            )
        filled = [bar.current for bar in state.bars_in_order()]
        recovery_efficiency = 1.0
        if match_stamina_limits_recovery:
            match_fill = filled[2] / match.capacity
            recovery_efficiency = 0.45 + 0.55 * (_power(match_fill, 0.7))
        recovered = [
            _round(
                min(
                    bar.capacity - current,
                    elapsed_seconds * bar.recovery_per_second * recovery_efficiency,
                )
            )
            for bar, current in zip((explosive, rally, match), filled, strict=True)
        ]
        return PlayerStaminaDelta(
            player_id=profile.player_id,
            explosive=recovered[0],
            rally=recovered[1],
            match=recovered[2],
        )

    @staticmethod
    def _apply_delta(
        state: PlayerStaminaState, delta: PlayerStaminaDelta
    ) -> PlayerStaminaState:
        # The state validates its bars with the same validators as the bar class.
        return PlayerStaminaState(
            player_id=state.player_id,
            bars=tuple(
                [
                    {
                        "dimension": bar.dimension,
                        "capacity": bar.capacity,
                        "current": _round(
                            _clamp(bar.current + change, 0, bar.capacity)
                        ),
                    }
                    for bar, change in zip(
                        state.bars, delta.changes_for(state.bars), strict=True
                    )
                ]
            ),
        )

    @classmethod
    def advance_states(
        cls,
        *,
        effective: EffectiveMatchStaminaSnapshot,
        states: tuple[PlayerStaminaState, PlayerStaminaState],
        cause: StaminaTransitionCause,
        elapsed_seconds: float,
        workload_units: float,
        player_workload_units: dict[str, float] | None = None,
    ) -> tuple[
        tuple[PlayerStaminaDelta, PlayerStaminaDelta],
        tuple[PlayerStaminaState, PlayerStaminaState],
    ]:
        limits_recovery = (
            effective.calibration_version in _MATCH_LIMITS_RECOVERY_VERSIONS
        )
        s0, s1 = states
        w0 = (
            player_workload_units.get(s0.player_id, workload_units)
            if player_workload_units is not None
            else workload_units
        )
        w1 = (
            player_workload_units.get(s1.player_id, workload_units)
            if player_workload_units is not None
            else workload_units
        )
        deltas = (
            cls._delta(
                effective.profile_for(s0.player_id),
                s0,
                cause=cause,
                elapsed_seconds=elapsed_seconds,
                workload_units=w0,
                match_stamina_limits_recovery=limits_recovery,
            ),
            cls._delta(
                effective.profile_for(s1.player_id),
                s1,
                cause=cause,
                elapsed_seconds=elapsed_seconds,
                workload_units=w1,
                match_stamina_limits_recovery=limits_recovery,
            ),
        )
        return deltas, (
            cls._apply_delta(s0, deltas[0]),
            cls._apply_delta(s1, deltas[1]),
        )

    @model_validator(mode="after")
    def validate_chain(self) -> MatchStaminaLog:
        previous_hash = self.timeline_log_hash
        current = self.initial_states
        for expected_index, transition in enumerate(self.transitions, start=1):
            if (
                transition.match_id != self.match_id
                or transition.transition_index != expected_index
                or transition.source_timeline_index != expected_index
            ):
                raise ValueError("stamina transition identity or order mismatch")
            if transition.previous_transition_hash != previous_hash:
                raise ValueError("stamina transition hash chain is broken")
            if transition.states_before != current:
                raise ValueError("stamina state continuity is broken")
            current = transition.states_after
            previous_hash = transition.transition_hash
        if self.total_transitions != len(self.transitions):
            raise ValueError("stamina transition total mismatch")
        if self.final_states != current:
            raise ValueError("stamina final states do not match transition chain")
        if self.match_log_hash != previous_hash:
            raise ValueError("stamina log final hash mismatch")
        if self.schema_version == "match_stamina_log.v1" and (
            self.pre_rally_effort_applied or self.within_rally_effort_applied
        ):
            raise ValueError("v1 stamina log cannot activate rally effort")
        if self.schema_version == "match_stamina_log.v2" and (
            not self.pre_rally_effort_applied or self.within_rally_effort_applied
        ):
            raise ValueError("v2 stamina log requires only pre-rally effort")
        if self.schema_version == "match_stamina_log.v3" and not (
            self.pre_rally_effort_applied and self.within_rally_effort_applied
        ):
            raise ValueError("v3 stamina log requires within-rally effort")
        return self

    def validate_timeline(self, timeline: MatchTimelineLog) -> None:
        if (
            self.match_id != timeline.match_id
            or self.timeline_log_hash != timeline.match_log_hash
        ):
            raise ValueError("stamina log does not match authoritative timeline")
        if len(self.transitions) != len(timeline.events):
            raise ValueError("stamina log must cover every timeline event")
        for transition, source in zip(self.transitions, timeline.events, strict=True):
            expected_cause = {
                "RALLY": StaminaTransitionCause.RALLY_WORKLOAD,
                "BETWEEN_RALLY_INTERVAL": StaminaTransitionCause.BETWEEN_RALLY_RECOVERY,
                "GAME_BREAK": StaminaTransitionCause.GAME_BREAK_RECOVERY,
                "OBJECTIVE_DELAY": StaminaTransitionCause.OBJECTIVE_DELAY_RECOVERY,
            }[source.event_type]
            if (
                transition.source_timeline_event_hash != source.event_hash
                or transition.source_timeline_index != source.timeline_index
                or transition.elapsed_seconds != source.elapsed_seconds
                or transition.cause != expected_cause
            ):
                raise ValueError(
                    "stamina transition references the wrong timeline event"
                )

    def validate_effective_snapshot(
        self, effective: EffectiveMatchStaminaSnapshot
    ) -> None:
        if self.calibration_version != effective.calibration_version:
            raise ValueError("stamina log uses the wrong input calibration")
        expected = tuple(
            self._initial_state(profile) for profile in effective.player_profiles
        )
        if self.initial_states != expected:
            raise ValueError("stamina initial state does not match effective input")
        if self.unsupported_components != effective.unsupported_components:
            raise ValueError(
                "stamina log support boundary does not match effective input"
            )
        if self.outcome_effect_applied != effective.outcome_effect_applied:
            raise ValueError(
                "stamina log outcome boundary does not match effective input"
            )
        if self.pre_rally_effort_applied != effective.pre_rally_effort_applied:
            raise ValueError(
                "stamina log effort boundary does not match effective input"
            )
        if self.within_rally_effort_applied != effective.within_rally_effort_applied:
            raise ValueError("stamina log within-rally boundary does not match input")

    def validate_rally_outcomes(self, rally_events: tuple[RallyEvent, ...]) -> None:
        transitions = tuple(
            transition
            for transition in self.transitions
            if transition.cause == StaminaTransitionCause.RALLY_WORKLOAD
        )
        if len(transitions) != len(rally_events):
            raise ValueError("stamina outcome audit does not cover every rally")
        for rally, transition in zip(rally_events, transitions, strict=True):
            context = rally.stamina_outcome_context
            if context is None:
                if self.outcome_effect_applied:
                    raise ValueError(
                        "active stamina log requires rally outcome context"
                    )
                continue
            for state, impact in zip(
                transition.states_before, context.player_impacts, strict=True
            ):
                explosive, rally_fill, match = [
                    round(bar.current / bar.capacity, 8)
                    for bar in state.bars_in_order()
                ]
                if impact.player_id != state.player_id or (
                    impact.explosive_fill_ratio,
                    impact.rally_fill_ratio,
                    impact.match_fill_ratio,
                ) != (explosive, rally_fill, match):
                    raise ValueError("rally stamina impact does not match live state")
                nonlinear_deficit = round(
                    _power(1 - explosive, 2.2) * 0.45
                    + _power(1 - rally_fill, 2.2) * 0.35
                    + _power(1 - match, 2.2) * 0.20,
                    8,
                )
                expected_penalty = round(
                    0.18 * nonlinear_deficit if self.outcome_effect_applied else 0.0,
                    8,
                )
                if (
                    impact.weighted_nonlinear_deficit != nonlinear_deficit
                    or impact.strength_penalty != expected_penalty
                ):
                    raise ValueError("rally stamina outcome curve is inconsistent")

            effort_context = rally.effort_context
            if effort_context is None:
                if self.pre_rally_effort_applied:
                    raise ValueError("active effort log requires rally effort context")
                if transition.player_workloads:
                    raise ValueError("legacy rally cannot carry individual workload")
                continue
            if not self.pre_rally_effort_applied:
                raise ValueError(
                    "inactive effort log cannot contain rally effort context"
                )
            if effort_context.base_workload_units != self.rally_workload(rally):
                raise ValueError("rally effort uses the wrong base workload")
            # Building the records also validates the live workloads again.
            expected_workloads = tuple(
                PlayerStaminaWorkload(
                    player_id=effort.player_id,
                    workload_units=effort.workload_units,
                )
                for effort in effort_context.player_efforts
            )
            if transition.player_workloads != expected_workloads:
                raise ValueError(
                    "rally individual workload does not match effort context"
                )
            if self.within_rally_effort_applied and rally.control_trace is None:
                raise ValueError("active within-rally log requires control trace")
            if not self.within_rally_effort_applied and rally.control_trace is not None:
                raise ValueError(
                    "inactive within-rally log cannot contain control trace"
                )
            if (
                context.adjusted_probability_player_a
                != effort_context.probability_before_effort_player_a
            ):
                raise ValueError("rally effort and outcome probabilities do not agree")


def _exact_scalar(value: object) -> tuple[str, object]:
    # Type-exact identity of a numeric input: 0.0/-0.0 and 1/1.0 compare equal
    # but produce different stamina bytes, so they must never share a result.
    if type(value) is float:
        return ("float", value.hex())
    return (type(value).__name__, value)


def _same_number(known: object, given: object) -> bool:
    return known is given or _exact_scalar(known) == _exact_scalar(given)


def _same_workloads(
    known: dict[str, float] | None, given: dict[str, float] | None
) -> bool:
    if known is None or given is None:
        return known is given
    return known.keys() == given.keys() and all(
        _same_number(units, given[player_id]) for player_id, units in known.items()
    )


def _states_json(states: tuple[PlayerStaminaState, PlayerStaminaState]) -> tuple[bytes, ...]:
    return tuple(state.model_dump_json().encode("utf-8") for state in states)


class StaminaAdvanceMemo:
    """Exact-input record of the live ``advance_states`` results of one match.

    ``MatchStaminaLog.build`` rebuilds every transition from the authoritative
    timeline and compares its final states with the live ones. ``advance_states``
    is a pure function of (effective snapshot, states, cause, elapsed, workload,
    player workloads), so when the rebuild presents exactly the inputs the live
    rally loop already evaluated (the same state objects, the same snapshot
    object and type-exact equal scalars), its result is that live result. Any
    input that differs, e.g. a timeline elapsed time that disagrees with the live
    loop, misses the memo and is recomputed, so the divergence check keeps its
    meaning. Only ``match_engine`` records into it while simulating a match.
    """

    __slots__ = ("_effective_json", "_initial_json", "_steps", "effective", "initial_states")

    def __init__(
        self,
        *,
        effective: EffectiveMatchStaminaSnapshot,
        initial_states: tuple[PlayerStaminaState, PlayerStaminaState],
    ) -> None:
        self.effective = effective
        self._effective_json = effective.model_dump_json()
        self.initial_states = initial_states
        self._initial_json = _states_json(initial_states)
        self._steps: dict[tuple[object, ...], tuple[object, ...]] = {}

    def matches_snapshot(self, effective: EffectiveMatchStaminaSnapshot) -> bool:
        """Check the mutable input's contents once before rebuilding the log."""
        return effective is self.effective and effective.model_dump_json() == self._effective_json

    def advance(
        self,
        *,
        states: tuple[PlayerStaminaState, PlayerStaminaState],
        cause: StaminaTransitionCause,
        elapsed_seconds: float,
        workload_units: float,
        player_workload_units: dict[str, float] | None = None,
    ) -> tuple[
        tuple[PlayerStaminaDelta, PlayerStaminaDelta],
        tuple[PlayerStaminaState, PlayerStaminaState],
    ]:
        deltas, after = MatchStaminaLog.advance_states(
            effective=self.effective,
            states=states,
            cause=cause,
            elapsed_seconds=elapsed_seconds,
            workload_units=workload_units,
            player_workload_units=player_workload_units,
        )
        # The input states object is retained, so its id cannot be reused.
        given = (cause, elapsed_seconds, workload_units, player_workload_units)
        self._steps[id(states)] = (states, given, deltas, after)
        return deltas, after

    def chain_start(
        self,
        *,
        effective: EffectiveMatchStaminaSnapshot,
        initial_states: tuple[PlayerStaminaState, PlayerStaminaState],
    ) -> tuple[PlayerStaminaState, PlayerStaminaState]:
        """The live initial states when they are byte-identical to the rebuild's."""
        if effective is self.effective and _states_json(initial_states) == self._initial_json:
            return self.initial_states
        return initial_states

    def recorded(
        self,
        *,
        effective: EffectiveMatchStaminaSnapshot,
        states: tuple[PlayerStaminaState, PlayerStaminaState],
        cause: StaminaTransitionCause,
        elapsed_seconds: float,
        workload_units: float,
        player_workload_units: dict[str, float] | None = None,
    ) -> (
        tuple[
            tuple[PlayerStaminaDelta, PlayerStaminaDelta],
            tuple[PlayerStaminaState, PlayerStaminaState],
        ]
        | None
    ):
        if effective is not self.effective:
            return None
        entry = self._steps.get(id(states))
        if entry is None or entry[0] is not states:
            return None
        known_cause, elapsed, workload, workloads = entry[1]
        if (
            known_cause != cause
            or not _same_number(elapsed, elapsed_seconds)
            or not _same_number(workload, workload_units)
            or not _same_workloads(workloads, player_workload_units)
        ):
            return None
        return entry[2], entry[3]
