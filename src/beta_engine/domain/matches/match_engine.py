"""Deterministic standalone set-by-set professional squash match engine."""

from __future__ import annotations

import hashlib
import json
from dataclasses import dataclass
from beta_engine.core.sport_arithmetic import exp, log, round_places, stamina_power as _power, total as sum
from typing import ClassVar

from beta_engine.core import DeterministicRng, SeedScope
from beta_engine.core.rng import match_rng as equivalent_match_rng, match_rng_source
from beta_engine.domain.matches.control import RallyCalibrationProfile
from beta_engine.domain.matches.gameplans import (
    EffectiveMatchGameplanSnapshot,
    GameplanDecisionAction,
    GameplanDecisionReason,
    GameplanStrategy,
    GameplanTimeHorizon,
    PlayerActiveGameplan,
    PlayerGameplanRallyEffect,
    PlayerGameplanState,
    PlayerRallyGameplanDecision,
    RallyGameplanContext,
)
from beta_engine.domain.matches.health import EffectiveMatchHealthSnapshot
from beta_engine.domain.matches.models import (
    MatchContext,
    MatchParticipantContext,
    MatchResult,
    MatchTerminationReason,
    RetirementTrigger,
    SetResult,
)
from beta_engine.domain.matches.rallies import (
    MatchRallyLog,
    PlayerControlSegmentWorkload,
    PlayerRallyControlWorkload,
    PlayerRallyEffort,
    PlayerRallyStaminaImpact,
    PostRallyStateSnapshot,
    RallyAnalyticalAttribution,
    RallyClosureReason,
    RallyControlSegment,
    RallyControlState,
    RallyControlTrace,
    RallyControlTransitionKind,
    RallyEffortChange,
    RallyEffortChangeReason,
    RallyEffortContext,
    RallyEffortDecisionFactor,
    RallyEffortLevel,
    RallyEvent,
    RallyPhasePace,
    RallyScoreMutation,
    RallyScoreSnapshot,
    RallyStaminaOutcomeContext,
    RallyTerminalTrigger,
)
from beta_engine.domain.matches.rally_rules import (
    BallHitPlayerRuleContext,
    EffectiveRallyRulesSnapshot,
    ExternalInterruptionRuleContext,
    InterferenceRuleContext,
    OfficialRallyCall,
    RallyRulesResolution,
    RallyRulesResolver,
    StandardRallyRuleContext,
)
from beta_engine.domain.matches.stamina import (
    EffectiveMatchStaminaSnapshot,
    MatchStaminaLog,
    PlayerStaminaState,
    StaminaAdvanceMemo,
    StaminaDimension,
    StaminaTransitionCause,
)
from beta_engine.domain.matches.timeline import (
    BetweenRallyIntervalEvent,
    GameBreakEvent,
    MatchTimelineEvent,
    MatchTimelineLog,
    ObjectiveDelayEvent,
    RallyTimelineEvent,
    ReadinessComponent,
)
from beta_engine.domain.matches.timing import (
    EffectiveMatchTimingSnapshot,
    RestartDecisionFactor,
    RestartIntent,
)
from beta_engine.domain.matches.working_state import (
    MatchRallyStepOutcome,
    MatchRallyWorkingState,
    MatchWorkingInput,
)


def _uniform(roll: float, low: float, high: float) -> float:
    """``rng.uniform(low, high)`` of the generator whose ``random()`` gave ``roll``."""

    return low + (high - low) * roll


@dataclass(frozen=True, slots=True)
class _BetweenRallySample:
    """Sampled restart after one rally, before it becomes a hashed timeline event.

    The live rally loop needs only the elapsed time and kind (for stamina); the
    timeline needs the same values as an event with its chain position. Both use
    the identical RNG branch, so the live sample is reused by ``_build_timeline``
    when the rally hash and derived interval seed prove it is the same restart.
    """

    previous_rally_hash: str
    interval_seed: int
    event_type: str
    elapsed_seconds: float
    values: dict[str, object]


@dataclass(frozen=True, slots=True)
class _LiveMatchReuse:
    """Exact live evidence one full ``simulate`` call hands to its own result.

    Both parts only ever replace a recomputation with the value the live loop
    computed from provably identical inputs; anything else is recomputed.
    """

    interval_samples: dict[int, _BetweenRallySample]
    stamina: StaminaAdvanceMemo


@dataclass(slots=True)
class MatchEngine:
    """Set-by-set BO5 simulation using deterministic RNG only."""

    rng: DeterministicRng

    STYLE_MATCHUP_EDGES: ClassVar[dict[tuple[str, str], float]] = {
        ("attacking", "retrieving"): 0.014,
        ("retrieving", "attacking"): -0.014,
        ("counter-punching", "attacking"): 0.012,
        ("attacking", "counter-punching"): -0.012,
        ("front-court", "counter-punching"): 0.011,
        ("counter-punching", "front-court"): -0.011,
        ("retrieving", "front-court"): 0.009,
        ("front-court", "retrieving"): -0.009,
        ("tempo-controller", "attacking"): 0.008,
        ("attacking", "tempo-controller"): -0.008,
        ("tempo-controller", "retrieving"): -0.006,
        ("retrieving", "tempo-controller"): 0.006,
    }

    ARCHETYPE_MATCHUP_EDGES: ClassVar[dict[tuple[str, str], float]] = {
        ("explosive shotmaker", "durable grinder"): 0.011,
        ("durable grinder", "explosive shotmaker"): -0.011,
        ("durable grinder", "late-blooming worker"): 0.007,
        ("late-blooming worker", "durable grinder"): -0.007,
        ("all-court tactician", "explosive shotmaker"): 0.01,
        ("explosive shotmaker", "all-court tactician"): -0.01,
        ("quick interceptor", "all-court tactician"): 0.009,
        ("all-court tactician", "quick interceptor"): -0.009,
        ("late-blooming worker", "quick interceptor"): 0.008,
        ("quick interceptor", "late-blooming worker"): -0.008,
    }

    CONTROL_VALUE: ClassVar[dict[RallyControlState, int]] = {
        RallyControlState.STRONG_CONTROL_A: 2,
        RallyControlState.SLIGHT_CONTROL_A: 1,
        RallyControlState.NEUTRAL: 0,
        RallyControlState.SLIGHT_CONTROL_B: -1,
        RallyControlState.STRONG_CONTROL_B: -2,
    }
    CONTROL_STATE: ClassVar[dict[int, RallyControlState]] = {
        2: RallyControlState.STRONG_CONTROL_A,
        1: RallyControlState.SLIGHT_CONTROL_A,
        0: RallyControlState.NEUTRAL,
        -1: RallyControlState.SLIGHT_CONTROL_B,
        -2: RallyControlState.STRONG_CONTROL_B,
    }
    EFFORT_LEVELS: ClassVar[tuple[RallyEffortLevel, ...]] = tuple(RallyEffortLevel)
    EFFORT_LEVEL_INDEX: ClassVar[dict[RallyEffortLevel, int]] = {
        level: index for index, level in enumerate(EFFORT_LEVELS)
    }
    EFFORT_REQUESTED_INTENSITY: ClassVar[dict[RallyEffortLevel, float]] = {
        RallyEffortLevel.CONSERVE: 0.78,
        RallyEffortLevel.NORMAL: 1.00,
        RallyEffortLevel.INCREASED: 1.16,
        RallyEffortLevel.MAXIMUM: 1.32,
    }
    STYLE_PACE: ClassVar[dict[str, float]] = {
        "attacking": 0.10,
        "front-court": 0.08,
        "counter-punching": 0.00,
        "retrieving": -0.04,
        "tempo-controller": -0.08,
    }
    TERMINAL_ERROR_TRIGGERS: ClassVar[tuple[RallyTerminalTrigger, ...]] = (
        RallyTerminalTrigger.RETURN_DOWN,
        RallyTerminalTrigger.RETURN_OUT,
        RallyTerminalTrigger.RETURN_NOT_UP,
    )

    def start_working_match(
        self,
        context: MatchContext,
        *,
        log_anchor_hash: str | None = None,
        effective_match_timing: EffectiveMatchTimingSnapshot | None = None,
        effective_match_stamina: EffectiveMatchStaminaSnapshot | None = None,
        rally_calibration_profile: RallyCalibrationProfile | None = None,
        effective_match_gameplans: EffectiveMatchGameplanSnapshot | None = None,
        effective_rally_rules: EffectiveRallyRulesSnapshot | None = None,
        effective_match_health: EffectiveMatchHealthSnapshot | None = None,
        include_health_projection: bool = True,
    ) -> tuple[MatchWorkingInput, MatchRallyWorkingState]:
        """Freeze effective inputs and create a serializable pre-first-rally state."""

        player_a = context.player_a.player
        player_b = context.player_b.player
        timing = effective_match_timing or EffectiveMatchTimingSnapshot.create(
            player_a_id=player_a.player_id,
            player_b_id=player_b.player_id,
        )
        stamina = effective_match_stamina or EffectiveMatchStaminaSnapshot.create(
            context=context
        )
        rally_calibration = rally_calibration_profile or RallyCalibrationProfile()
        rules = effective_rally_rules or EffectiveRallyRulesSnapshot()
        gameplans = effective_match_gameplans or EffectiveMatchGameplanSnapshot.create(
            context=context,
            simulation_seed=self.rng.seed.value,
        )
        health = (
            effective_match_health
            if effective_match_health is not None
            else EffectiveMatchHealthSnapshot.create_healthy(
                player_a_id=player_a.player_id,
                player_b_id=player_b.player_id,
            )
            if include_health_projection
            else None
        )
        working_input = MatchWorkingInput(
            context=context, sport_rng=getattr(match_rng_source.get(), "sport_rng", None),
            simulation_seed=self.rng.seed.value,
            input_hash=log_anchor_hash or self._default_log_anchor(context),
            timing=timing,
            stamina=stamina,
            rally_calibration=rally_calibration,
            gameplans=gameplans,
            rules=rules,
            health=health,
        )
        source = equivalent_match_rng(self.rng) if working_input.sport_rng else self.rng
        match_rng = source.branch(
            SeedScope.MATCH,
            context.match_id,
            player_a.player_id,
            player_b.player_id,
        )
        server_player_id = match_rng.branch(
            SeedScope.MATCH, "initial-server"
        ).choice([player_a.player_id, player_b.player_id])
        stamina_states = MatchStaminaLog.create_initial_states(
            effective=stamina,
            player_ids=(player_a.player_id, player_b.player_id),
        )
        gameplan_states = tuple(
            PlayerGameplanState(
                player_id=plan.player_id,
                active_plan=plan,
                rallies_since_reassessment=0,
                points_won_since_reassessment=0,
                points_lost_since_reassessment=0,
            )
            for plan in gameplans.initial_gameplans
        )
        state = MatchRallyWorkingState(
            input_fingerprint=working_input.fingerprint,
            set_number=1,
            games_a=0,
            games_b=0,
            sets=(),
            sets_won={player_a.player_id: 0, player_b.player_id: 0},
            momentum_owner=None,
            rally_events=(),
            rally_index=1,
            rally_in_set=1,
            consecutive_replays=0,
            server_player_id=server_player_id,
            service_box=match_rng.branch(
                SeedScope.MATCH, "service-box", 1
            ).choice(["LEFT", "RIGHT"]),
            previous_event_hash=working_input.input_hash,
            stamina_states=stamina_states,
            gameplan_states=gameplan_states,
            was_close_endgame=False,
        )
        return working_input, state

    def simulate_next_rally(
        self,
        working_input: MatchWorkingInput,
        state: MatchRallyWorkingState,
    ) -> MatchRallyStepOutcome:
        """Advance one authoritative rally from a persisted working-match state.

        The method never precomputes later rallies. It reconstructs only the current
        set's sequential terminal-roll cursor and uses the same deterministic branches
        and sporting helpers as full-match simulation.
        """

        if working_input.sport_rng != getattr(match_rng_source.get(), "sport_rng", None):
            raise ValueError("Working match requires the recorded sporting contract")
        if self.rng.seed.value != working_input.simulation_seed:
            raise ValueError("working-match engine seed does not match frozen input")
        if state.input_fingerprint != working_input.fingerprint:
            raise ValueError("working-match state does not belong to the frozen input")

        context = working_input.context
        player_a = context.player_a.player
        player_b = context.player_b.player
        player_a_id = player_a.player_id
        player_b_id = player_b.player_id
        if tuple(state.sets_won) != (player_a_id, player_b_id):
            raise ValueError("working-match participant order changed")

        source = equivalent_match_rng(self.rng) if working_input.sport_rng else self.rng
        match_rng = source.branch(
            SeedScope.MATCH,
            context.match_id,
            player_a_id,
            player_b_id,
        )
        if state.rally_in_set == 1 and state.games_a == 0 and state.games_b == 0:
            if (
                context.retirement_rule.enabled
                and context.retirement_rule.trigger
                == RetirementTrigger.PROBABILISTIC_SET_START
            ):
                threshold = context.retirement_rule.set_number
                for earlier_set in range(1, state.set_number):
                    if threshold is None or earlier_set >= threshold:
                        match_rng.random()
            retired_player_id = self._retirement_if_triggered(
                context, state.set_number, match_rng
            )
            if retired_player_id is not None:
                winner_id = (
                    player_b_id
                    if retired_player_id == player_a_id
                    else player_a_id
                )
                final = self._build_result(
                    context=context,
                    winner_player_id=winner_id,
                    loser_player_id=retired_player_id,
                    sets=list(state.sets),
                    sets_won=dict(state.sets_won),
                    termination_reason=MatchTerminationReason.RETIREMENT,
                    retired_player_id=retired_player_id,
                    retired_at_set_start=state.set_number,
                    rally_events=list(state.rally_events),
                    input_hash=working_input.input_hash,
                    match_rng=match_rng,
                    timing=working_input.timing,
                    stamina=working_input.stamina,
                    expected_final_stamina_states=state.stamina_states,
                    gameplan_applied=working_input.stamina.within_rally_effort_applied,
                )
                return MatchRallyStepOutcome(final_result=final)

        strength_a = self._base_strength(context.player_a)
        strength_b = self._base_strength(context.player_b)
        matchup_a, matchup_b = self._style_and_archetype_adjustment(
            player_a.play_style,
            player_b.play_style,
            player_a.archetype,
            player_b.archetype,
            include_style=not working_input.stamina.within_rally_effort_applied,
        )
        strength_a += matchup_a
        strength_b += matchup_b

        set_rng = match_rng.branch(SeedScope.MATCH, "set", state.set_number)
        momentum_adjustment = 0.035
        adjusted_a = strength_a + (
            momentum_adjustment if state.momentum_owner == player_a_id else 0.0
        )
        adjusted_b = strength_b + (
            momentum_adjustment if state.momentum_owner == player_b_id else 0.0
        )
        upset_roll = set_rng.uniform(-context.upset_variance, context.upset_variance)
        adjusted_a += upset_roll
        adjusted_b -= upset_roll
        # _simulate_set consumes one terminal roll per rally after its one upset roll.
        # Re-seeking this short deterministic stream avoids storing interpreter RNG
        # internals while reproducing the exact next draw.
        for _ in range(state.rally_in_set - 1):
            set_rng.random()

        gameplan_applied = working_input.stamina.within_rally_effort_applied
        gameplan_states = state.gameplan_states
        gameplan_context = None
        if gameplan_applied:
            gameplan_context, gameplan_states = self._prepare_rally_gameplans(
                context=context,
                effective=working_input.gameplans,
                states=gameplan_states,
                stamina_states=state.stamina_states,
                rally_index=state.rally_index,
                rng=match_rng.branch(
                    SeedScope.MATCH, "gameplan-decision", state.rally_index
                ),
            )
        gameplan_decisions = (
            {
                decision.player_id: decision
                for decision in gameplan_context.player_decisions
            }
            if gameplan_context is not None
            else {}
        )
        effort_rng = set_rng.branch(
            SeedScope.MATCH, "rally-effort", state.rally_in_set
        )
        efforts = (
            (
                self._select_rally_effort(
                    participant=context.player_a,
                    state=state.stamina_states[0],
                    own_points=state.games_a,
                    opponent_points=state.games_b,
                    games_to=context.games_to,
                    rng=effort_rng.branch(SeedScope.MATCH, player_a_id),
                    gameplan=gameplan_decisions.get(player_a_id),
                ),
                self._select_rally_effort(
                    participant=context.player_b,
                    state=state.stamina_states[1],
                    own_points=state.games_b,
                    opponent_points=state.games_a,
                    games_to=context.games_to,
                    rng=effort_rng.branch(SeedScope.MATCH, player_b_id),
                    gameplan=gameplan_decisions.get(player_b_id),
                ),
            )
            if working_input.stamina.pre_rally_effort_applied
            else None
        )
        game_prob_a, stamina_outcome = self._game_probability(
            adjusted_a=adjusted_a,
            adjusted_b=adjusted_b,
            context=context,
            games_a=state.games_a,
            games_b=state.games_b,
            stamina=working_input.stamina,
            stamina_states=state.stamina_states,
            efforts=efforts,
        )
        was_close_endgame = state.was_close_endgame or (
            state.games_a >= context.games_to - 2
            and state.games_b >= context.games_to - 2
        )
        score_before = RallyScoreSnapshot(
            player_a_id=player_a_id,
            player_b_id=player_b_id,
            sets_a=state.sets_won[player_a_id],
            sets_b=state.sets_won[player_b_id],
            points_a=state.games_a,
            points_b=state.games_b,
        )
        detail_rng = set_rng.branch(
            SeedScope.MATCH, "rally-detail", state.rally_in_set
        )
        terminal_roll = set_rng.random()
        control_trace = None
        if working_input.stamina.within_rally_effort_applied and efforts is not None:
            (
                rally_winner,
                trigger,
                attribution,
                control_trace,
                completed_efforts,
            ) = self._simulate_hidden_control_rally(
                context=context,
                server_player_id=state.server_player_id,
                base_probability_player_a=game_prob_a,
                efforts=efforts,
                stamina_states=state.stamina_states,
                calibration=working_input.rally_calibration,
                terminal_roll=terminal_roll,
                rng=detail_rng.branch(SeedScope.MATCH, "hidden-control"),
                gameplan_context=gameplan_context,
            )
        else:
            rally_winner = (
                player_a_id if terminal_roll < game_prob_a else player_b_id
            )
            trigger, attribution, segments, shots, elapsed = self._rally_detail(
                rng=detail_rng,
                server_player_id=state.server_player_id,
                winner_player_id=rally_winner,
            )
            completed_efforts = (
                tuple(
                    self._complete_rally_effort(
                        effort=effort,
                        base_workload=MatchStaminaLog.workload_from_detail(
                            elapsed_seconds=elapsed,
                            estimated_shot_count=shots,
                            abstract_segments=segments,
                        ),
                        won_rally=effort.player_id == rally_winner,
                        attribution=attribution,
                    )
                    for effort in efforts
                )
                if efforts is not None
                else None
            )

        resolution = None
        if gameplan_applied:
            resolution = self._resolve_rally_situation(
                context=context,
                rules=working_input.rules,
                trigger=trigger,
                provisional_winner=rally_winner,
                server_player_id=state.server_player_id,
                trace=control_trace,
                consecutive_replays=state.consecutive_replays,
                rng=detail_rng.branch(SeedScope.MATCH, "rule-situation-v1"),
            )
            rally_winner = resolution.point_winner_player_id
            if resolution.context.kind != "STANDARD":
                trigger = {
                    "INTERFERENCE": RallyTerminalTrigger.INTERFERENCE_STOP,
                    "BALL_HIT_PLAYER": RallyTerminalTrigger.BALL_HIT_PLAYER,
                    "EXTERNAL_INTERRUPTION": RallyTerminalTrigger.BALL_COURT_OR_EXTERNAL_STOP,
                }[resolution.context.kind]
                attribution = (
                    RallyAnalyticalAttribution.NEUTRAL_REPLAY
                    if resolution.replay_required
                    else RallyAnalyticalAttribution.OFFICIAL_AWARD
                )

        consecutive_replays = (
            state.consecutive_replays + 1 if rally_winner is None else 0
        )
        games_a = state.games_a + int(rally_winner == player_a_id)
        games_b = state.games_b + int(rally_winner == player_b_id)
        if control_trace is not None:
            segments = control_trace.control_segment_count
            shots = control_trace.estimated_shot_count
            elapsed = control_trace.active_rally_duration

        set_complete = self._set_finished(
            games_a, games_b, context.games_to, context.win_by
        )
        target_sets = context.best_of // 2 + 1
        projected_sets_a = state.sets_won[player_a_id] + (
            1 if set_complete and games_a > games_b else 0
        )
        projected_sets_b = state.sets_won[player_b_id] + (
            1 if set_complete and games_b > games_a else 0
        )
        score_after = RallyScoreSnapshot(
            player_a_id=player_a_id,
            player_b_id=player_b_id,
            sets_a=projected_sets_a,
            sets_b=projected_sets_b,
            points_a=games_a,
            points_b=games_b,
        )
        effort_context = None
        player_workloads = None
        if completed_efforts is not None:
            base_workload = MatchStaminaLog.workload_from_detail(
                elapsed_seconds=elapsed,
                estimated_shot_count=shots,
                abstract_segments=segments,
            )
            effort_context = RallyEffortContext(
                base_workload_units=base_workload,
                probability_before_effort_player_a=(
                    stamina_outcome.adjusted_probability_player_a
                ),
                probability_after_effort_player_a=game_prob_a,
                player_efforts=completed_efforts,
            )
            player_workloads = {
                effort.player_id: effort.workload_units
                for effort in completed_efforts
            }

        next_server = rally_winner or state.server_player_id
        next_service_box = (
            state.service_box
            if rally_winner is None
            else match_rng.branch(
                SeedScope.MATCH, "service-box", state.rally_index + 1
            ).choice(["LEFT", "RIGHT"])
            if set_complete or next_server != state.server_player_id
            else "RIGHT"
            if state.service_box == "LEFT"
            else "LEFT"
        )
        event = RallyEvent._create_from_engine(
            schema_version=(
                "rally_event.v6"
                if gameplan_context is not None and control_trace is not None
                else "rally_event.v4"
                if control_trace is not None
                else "rally_event.v3"
                if effort_context is not None
                else "rally_event.v2"
            ),
            match_id=context.match_id,
            rally_index=state.rally_index,
            set_number=state.set_number,
            rally_in_set=state.rally_in_set,
            serving_player_id=state.server_player_id,
            winner_player_id=rally_winner,
            primary_terminal_trigger=trigger,
            analytical_attribution=attribution,
            score_before=score_before,
            score_mutations=(
                RallyScoreMutation(
                    player_id=rally_winner,
                    reason="OFFICIAL_ADJUSTMENT"
                    if resolution is not None
                    and resolution.context.kind != "STANDARD"
                    else "RALLY_RESULT",
                ),
            )
            if rally_winner is not None
            else (),
            score_after=score_after,
            abstract_segments=segments,
            estimated_shot_count=shots,
            elapsed_seconds=elapsed,
            rally_seed=str(detail_rng.seed.value),
            post_rally_state=PostRallyStateSnapshot(
                score=score_after,
                next_server_player_id=next_server,
                set_complete=set_complete,
                match_complete=set_complete
                and max(projected_sets_a, projected_sets_b) >= target_sets,
                unsupported_dynamic_state=("mental_stamina",),
            ),
            stamina_outcome_context=stamina_outcome,
            effort_context=effort_context,
            control_trace=control_trace,
            gameplan_context=gameplan_context,
            rules_resolution=resolution,
            official_resolution=(
                resolution.final_call
                if resolution is not None
                else OfficialRallyCall.POINT_AWARDED
            ),
            service_box=state.service_box if resolution is not None else None,
            next_service_box=next_service_box if resolution is not None else None,
            previous_event_hash=state.previous_event_hash,
        )
        if gameplan_applied:
            gameplan_states = self._record_gameplan_outcome(
                states=gameplan_states,
                winner_player_id=rally_winner,
            )
        _, stamina_states = MatchStaminaLog.advance_states(
            effective=working_input.stamina,
            states=state.stamina_states,
            cause=StaminaTransitionCause.RALLY_WORKLOAD,
            elapsed_seconds=event.elapsed_seconds,
            workload_units=MatchStaminaLog.rally_workload(event),
            player_workload_units=player_workloads,
        )
        if not set_complete:
            interval = self._sample_between_rally_interval(
                context=context,
                timing=working_input.timing,
                previous_rally=event,
                interval_rng=match_rng.branch(
                    SeedScope.MATCH, "timeline-v1"
                ).branch(
                    SeedScope.MATCH, "between-rally", event.rally_index
                ),
            )
            _, stamina_states = MatchStaminaLog.advance_states(
                effective=working_input.stamina,
                states=stamina_states,
                cause=(
                    StaminaTransitionCause.OBJECTIVE_DELAY_RECOVERY
                    if interval.event_type == "OBJECTIVE_DELAY"
                    else StaminaTransitionCause.BETWEEN_RALLY_RECOVERY
                ),
                elapsed_seconds=interval.elapsed_seconds,
                workload_units=0.0,
            )

        rally_events = (*state.rally_events, event)
        next_rally_index = state.rally_index + 1
        if not set_complete:
            next_state = MatchRallyWorkingState(
                input_fingerprint=state.input_fingerprint,
                set_number=state.set_number,
                games_a=games_a,
                games_b=games_b,
                sets=state.sets,
                sets_won=dict(state.sets_won),
                momentum_owner=state.momentum_owner,
                rally_events=rally_events,
                rally_index=next_rally_index,
                rally_in_set=state.rally_in_set + 1,
                consecutive_replays=consecutive_replays,
                server_player_id=next_server,
                service_box=next_service_box,
                previous_event_hash=event.event_hash,
                stamina_states=stamina_states,
                gameplan_states=gameplan_states,
                was_close_endgame=was_close_endgame,
            )
            return MatchRallyStepOutcome(state=next_state, rally=event)

        set_winner = player_a_id if games_a > games_b else player_b_id
        set_loser = player_b_id if set_winner == player_a_id else player_a_id
        set_result = SetResult(
            set_number=state.set_number,
            winner_player_id=set_winner,
            loser_player_id=set_loser,
            winner_games=games_a if set_winner == player_a_id else games_b,
            loser_games=games_b if set_winner == player_a_id else games_a,
            was_close_endgame=was_close_endgame,
            ended_by_retirement=False,
        )
        sets = (*state.sets, set_result)
        sets_won = dict(state.sets_won)
        sets_won[set_winner] += 1
        if sets_won[set_winner] >= target_sets:
            final = self._build_result(
                context=context,
                winner_player_id=set_winner,
                loser_player_id=set_loser,
                sets=list(sets),
                sets_won=sets_won,
                termination_reason=MatchTerminationReason.COMPLETED,
                rally_events=list(rally_events),
                input_hash=working_input.input_hash,
                match_rng=match_rng,
                timing=working_input.timing,
                stamina=working_input.stamina,
                expected_final_stamina_states=stamina_states,
                gameplan_applied=gameplan_applied,
            )
            return MatchRallyStepOutcome(rally=event, final_result=final)

        _, stamina_states = MatchStaminaLog.advance_states(
            effective=working_input.stamina,
            states=stamina_states,
            cause=StaminaTransitionCause.GAME_BREAK_RECOVERY,
            elapsed_seconds=working_input.timing.nominal_game_break_seconds,
            workload_units=0.0,
        )
        next_state = MatchRallyWorkingState(
            input_fingerprint=state.input_fingerprint,
            set_number=state.set_number + 1,
            games_a=0,
            games_b=0,
            sets=sets,
            sets_won=sets_won,
            momentum_owner=set_winner,
            rally_events=rally_events,
            rally_index=next_rally_index,
            rally_in_set=1,
            consecutive_replays=0,
            server_player_id=next_server,
            service_box=next_service_box,
            previous_event_hash=event.event_hash,
            stamina_states=stamina_states,
            gameplan_states=gameplan_states,
            was_close_endgame=False,
        )
        return MatchRallyStepOutcome(state=next_state, rally=event)

    def simulate(
        self,
        context: MatchContext,
        *,
        log_anchor_hash: str | None = None,
        effective_match_timing: EffectiveMatchTimingSnapshot | None = None,
        effective_match_stamina: EffectiveMatchStaminaSnapshot | None = None,
        rally_calibration_profile: RallyCalibrationProfile | None = None,
        effective_match_gameplans: EffectiveMatchGameplanSnapshot | None = None,
        effective_rally_rules: EffectiveRallyRulesSnapshot | None = None,
        effective_match_health: EffectiveMatchHealthSnapshot | None = None,
    ) -> MatchResult:
        player_a = context.player_a.player
        player_b = context.player_b.player
        match_rng = equivalent_match_rng(self.rng).branch(
            SeedScope.MATCH, context.match_id, player_a.player_id, player_b.player_id
        )
        timing = effective_match_timing or EffectiveMatchTimingSnapshot.create(
            player_a_id=player_a.player_id,
            player_b_id=player_b.player_id,
        )
        stamina = effective_match_stamina or EffectiveMatchStaminaSnapshot.create(
            context=context
        )
        rally_calibration = rally_calibration_profile or RallyCalibrationProfile()
        rules = effective_rally_rules or EffectiveRallyRulesSnapshot()
        gameplans = effective_match_gameplans or EffectiveMatchGameplanSnapshot.create(
            context=context,
            simulation_seed=self.rng.seed.value,
        )
        health = effective_match_health or EffectiveMatchHealthSnapshot.create_healthy(
            player_a_id=player_a.player_id,
            player_b_id=player_b.player_id,
        )
        if {profile.player_id for profile in timing.player_restart_profiles} != {
            player_a.player_id,
            player_b.player_id,
        }:
            raise ValueError(
                "effective match timing profiles must match both participants"
            )
        if tuple(profile.player_id for profile in stamina.player_profiles) != (
            player_a.player_id,
            player_b.player_id,
        ):
            raise ValueError("effective stamina profiles must match participant order")
        if tuple(profile.player_id for profile in gameplans.natural_style_profiles) != (
            player_a.player_id,
            player_b.player_id,
        ):
            raise ValueError("effective gameplans must match participant order")
        if tuple(profile.player_id for profile in health.player_profiles) != (
            player_a.player_id,
            player_b.player_id,
        ):
            raise ValueError("effective Health profiles must match participant order")
        gameplan_applied = stamina.within_rally_effort_applied

        strength_a = self._base_strength(context.player_a)
        strength_b = self._base_strength(context.player_b)
        matchup_a, matchup_b = self._style_and_archetype_adjustment(
            player_a.play_style,
            player_b.play_style,
            player_a.archetype,
            player_b.archetype,
            include_style=not gameplan_applied,
        )
        strength_a += matchup_a
        strength_b += matchup_b

        sets: list[SetResult] = []
        rally_events: list[RallyEvent] = []
        sets_won = {player_a.player_id: 0, player_b.player_id: 0}
        target_sets = context.best_of // 2 + 1
        momentum_owner: str | None = None
        rally_index = 1
        server_player_id = match_rng.branch(SeedScope.MATCH, "initial-server").choice(
            [player_a.player_id, player_b.player_id]
        )
        input_hash = log_anchor_hash or self._default_log_anchor(context)
        stamina_states = MatchStaminaLog.create_initial_states(
            effective=stamina,
            player_ids=(player_a.player_id, player_b.player_id),
        )
        gameplan_states = tuple(
            PlayerGameplanState(
                player_id=plan.player_id,
                active_plan=plan,
                rallies_since_reassessment=0,
                points_won_since_reassessment=0,
                points_lost_since_reassessment=0,
            )
            for plan in gameplans.initial_gameplans
        )
        timeline_rng = match_rng.branch(SeedScope.MATCH, "timeline-v1")
        live_reuse = _LiveMatchReuse(
            interval_samples={},
            stamina=StaminaAdvanceMemo(effective=stamina, initial_states=stamina_states),
        )

        for set_number in range(1, context.best_of + 1):
            retired_player_id = self._retirement_if_triggered(
                context, set_number, match_rng
            )
            if retired_player_id is not None:
                winner_id = (
                    player_b.player_id
                    if retired_player_id == player_a.player_id
                    else player_a.player_id
                )
                return self._build_result(
                    context=context,
                    winner_player_id=winner_id,
                    loser_player_id=retired_player_id,
                    sets=sets,
                    sets_won=sets_won,
                    termination_reason=MatchTerminationReason.RETIREMENT,
                    retired_player_id=retired_player_id,
                    retired_at_set_start=set_number,
                    rally_events=rally_events,
                    input_hash=input_hash,
                    match_rng=match_rng,
                    timing=timing,
                    stamina=stamina,
                    expected_final_stamina_states=stamina_states,
                    gameplan_applied=gameplan_applied,
                    live_reuse=live_reuse,
                )

            (
                set_winner,
                set_result,
                set_events,
                rally_index,
                server_player_id,
                stamina_states,
                gameplan_states,
            ) = self._simulate_set(
                set_number=set_number,
                player_a_id=player_a.player_id,
                player_b_id=player_b.player_id,
                strength_a=strength_a,
                strength_b=strength_b,
                momentum_owner=momentum_owner,
                context=context,
                match_rng=match_rng,
                sets_won=sets_won,
                target_sets=target_sets,
                first_rally_index=rally_index,
                server_player_id=server_player_id,
                previous_event_hash=rally_events[-1].event_hash
                if rally_events
                else input_hash,
                timing=timing,
                stamina=stamina,
                stamina_states=stamina_states,
                timeline_rng=timeline_rng,
                rally_calibration=rally_calibration,
                gameplans=gameplans,
                gameplan_states=gameplan_states,
                gameplan_applied=gameplan_applied,
                rules=rules,
                live_reuse=live_reuse,
            )
            rally_events.extend(set_events)
            sets.append(set_result)
            sets_won[set_winner] += 1
            momentum_owner = set_winner
            if sets_won[set_winner] >= target_sets:
                loser_id = (
                    player_b.player_id
                    if set_winner == player_a.player_id
                    else player_a.player_id
                )
                return self._build_result(
                    context=context,
                    winner_player_id=set_winner,
                    loser_player_id=loser_id,
                    sets=sets,
                    sets_won=sets_won,
                    termination_reason=MatchTerminationReason.COMPLETED,
                    rally_events=rally_events,
                    input_hash=input_hash,
                    match_rng=match_rng,
                    timing=timing,
                    stamina=stamina,
                    expected_final_stamina_states=stamina_states,
                    gameplan_applied=gameplan_applied,
                    live_reuse=live_reuse,
                )
            _, stamina_states = live_reuse.stamina.advance(
                states=stamina_states,
                cause=StaminaTransitionCause.GAME_BREAK_RECOVERY,
                elapsed_seconds=timing.nominal_game_break_seconds,
                workload_units=0.0,
            )

        winner_id = (
            player_a.player_id
            if sets_won[player_a.player_id] > sets_won[player_b.player_id]
            else player_b.player_id
        )
        loser_id = (
            player_b.player_id
            if winner_id == player_a.player_id
            else player_a.player_id
        )
        return self._build_result(
            context=context,
            winner_player_id=winner_id,
            loser_player_id=loser_id,
            sets=sets,
            sets_won=sets_won,
            termination_reason=MatchTerminationReason.COMPLETED,
            rally_events=rally_events,
            input_hash=input_hash,
            match_rng=match_rng,
            timing=timing,
            stamina=stamina,
            expected_final_stamina_states=stamina_states,
            gameplan_applied=gameplan_applied,
            live_reuse=live_reuse,
        )

    def _build_result(
        self,
        *,
        context: MatchContext,
        winner_player_id: str,
        loser_player_id: str,
        sets: list[SetResult],
        sets_won: dict[str, int],
        termination_reason: MatchTerminationReason,
        rally_events: list[RallyEvent],
        input_hash: str,
        match_rng: DeterministicRng,
        timing: EffectiveMatchTimingSnapshot,
        stamina: EffectiveMatchStaminaSnapshot,
        expected_final_stamina_states: tuple[PlayerStaminaState, PlayerStaminaState],
        gameplan_applied: bool,
        retired_player_id: str | None = None,
        retired_at_set_start: int | None = None,
        live_reuse: _LiveMatchReuse | None = None,
    ) -> MatchResult:
        rally_log = MatchRallyLog._construct_from_engine(
            context.match_id,
            input_hash,
            rally_events,
            (
                "match_rally_log.v6"
                if gameplan_applied
                else "match_rally_log.v4"
                if stamina.within_rally_effort_applied
                else "match_rally_log.v3"
                if stamina.pre_rally_effort_applied
                else "match_rally_log.v2"
            ),
        )
        timeline_log = self._build_timeline(
            context=context,
            match_rng=match_rng,
            rally_log=rally_log,
            timing=timing,
            termination_reason=termination_reason,
            retired_at_set_start=retired_at_set_start,
            interval_samples=live_reuse.interval_samples if live_reuse else None,
        )
        stamina_log = MatchStaminaLog.build(
            context=context,
            timeline=timeline_log,
            rally_events=rally_log.events,
            effective=stamina,
            live_memo=live_reuse.stamina if live_reuse else None,
        )
        if stamina_log.final_states != expected_final_stamina_states:
            raise ValueError("live stamina state diverged from authoritative timeline")
        return MatchResult.model_construct(
            match_id=context.match_id,
            winner_player_id=winner_player_id,
            loser_player_id=loser_player_id,
            player_a_id=context.player_a.player.player_id,
            player_b_id=context.player_b.player.player_id,
            best_of=context.best_of,
            games_to=context.games_to,
            win_by=context.win_by,
            sets=sets,
            sets_won=sets_won,
            termination_reason=termination_reason,
            retired_player_id=retired_player_id,
            retired_at_set_start=retired_at_set_start,
            rally_log=rally_log,
            timeline_log=timeline_log,
            stamina_log=stamina_log,
        ).validate_rally_log_result()

    def _simulate_set(
        self,
        *,
        set_number: int,
        player_a_id: str,
        player_b_id: str,
        strength_a: float,
        strength_b: float,
        momentum_owner: str | None,
        context: MatchContext,
        match_rng: DeterministicRng,
        sets_won: dict[str, int],
        target_sets: int,
        first_rally_index: int,
        server_player_id: str,
        previous_event_hash: str,
        timing: EffectiveMatchTimingSnapshot,
        stamina: EffectiveMatchStaminaSnapshot,
        stamina_states: tuple[PlayerStaminaState, PlayerStaminaState],
        timeline_rng: DeterministicRng,
        rally_calibration: RallyCalibrationProfile,
        gameplans: EffectiveMatchGameplanSnapshot,
        gameplan_states: tuple[PlayerGameplanState, PlayerGameplanState],
        gameplan_applied: bool,
        rules: EffectiveRallyRulesSnapshot,
        live_reuse: _LiveMatchReuse,
    ) -> tuple[
        str,
        SetResult,
        list[RallyEvent],
        int,
        str,
        tuple[PlayerStaminaState, PlayerStaminaState],
        tuple[PlayerGameplanState, PlayerGameplanState],
    ]:
        set_rng = match_rng.branch(SeedScope.MATCH, "set", set_number)
        momentum_adjustment = 0.035
        adjusted_a = strength_a + (
            momentum_adjustment if momentum_owner == player_a_id else 0.0
        )
        adjusted_b = strength_b + (
            momentum_adjustment if momentum_owner == player_b_id else 0.0
        )

        upset_roll = set_rng.uniform(-context.upset_variance, context.upset_variance)
        adjusted_a += upset_roll
        adjusted_b -= upset_roll

        games_a = 0
        games_b = 0
        was_close_endgame = False
        rally_events: list[RallyEvent] = []
        rally_index = first_rally_index
        rally_in_set = 1
        consecutive_replays = 0
        service_box = match_rng.branch(
            SeedScope.MATCH, "service-box", first_rally_index
        ).choice(["LEFT", "RIGHT"])

        while not self._set_finished(
            games_a, games_b, context.games_to, context.win_by
        ):
            gameplan_context = None
            if gameplan_applied:
                gameplan_context, gameplan_states = self._prepare_rally_gameplans(
                    context=context,
                    effective=gameplans,
                    states=gameplan_states,
                    stamina_states=stamina_states,
                    rally_index=rally_index,
                    rng=match_rng.branch(
                        SeedScope.MATCH, "gameplan-decision", rally_index
                    ),
                )
            gameplan_decisions = (
                {
                    decision.player_id: decision
                    for decision in gameplan_context.player_decisions
                }
                if gameplan_context is not None
                else {}
            )
            effort_rng = set_rng.branch(SeedScope.MATCH, "rally-effort", rally_in_set)
            efforts = (
                (
                    self._select_rally_effort(
                        participant=context.player_a,
                        state=stamina_states[0],
                        own_points=games_a,
                        opponent_points=games_b,
                        games_to=context.games_to,
                        rng=effort_rng.branch(SeedScope.MATCH, player_a_id),
                        gameplan=gameplan_decisions.get(player_a_id),
                    ),
                    self._select_rally_effort(
                        participant=context.player_b,
                        state=stamina_states[1],
                        own_points=games_b,
                        opponent_points=games_a,
                        games_to=context.games_to,
                        rng=effort_rng.branch(SeedScope.MATCH, player_b_id),
                        gameplan=gameplan_decisions.get(player_b_id),
                    ),
                )
                if stamina.pre_rally_effort_applied
                else None
            )
            game_prob_a, stamina_outcome = self._game_probability(
                adjusted_a=adjusted_a,
                adjusted_b=adjusted_b,
                context=context,
                games_a=games_a,
                games_b=games_b,
                stamina=stamina,
                stamina_states=stamina_states,
                efforts=efforts,
            )
            if games_a >= context.games_to - 2 and games_b >= context.games_to - 2:
                was_close_endgame = True

            score_before = RallyScoreSnapshot(
                player_a_id=player_a_id,
                player_b_id=player_b_id,
                sets_a=sets_won[player_a_id],
                sets_b=sets_won[player_b_id],
                points_a=games_a,
                points_b=games_b,
            )
            detail_rng = set_rng.branch(SeedScope.MATCH, "rally-detail", rally_in_set)
            terminal_roll = set_rng.random()
            control_trace = None
            if stamina.within_rally_effort_applied and efforts is not None:
                (
                    rally_winner,
                    trigger,
                    attribution,
                    control_trace,
                    completed_efforts,
                ) = self._simulate_hidden_control_rally(
                    context=context,
                    server_player_id=server_player_id,
                    base_probability_player_a=game_prob_a,
                    efforts=efforts,
                    stamina_states=stamina_states,
                    calibration=rally_calibration,
                    terminal_roll=terminal_roll,
                    rng=detail_rng.branch(SeedScope.MATCH, "hidden-control"),
                    gameplan_context=gameplan_context,
                )
            else:
                rally_winner = (
                    player_a_id if terminal_roll < game_prob_a else player_b_id
                )
                trigger, attribution, segments, shots, elapsed = self._rally_detail(
                    rng=detail_rng,
                    server_player_id=server_player_id,
                    winner_player_id=rally_winner,
                )
                completed_efforts = (
                    tuple(
                        self._complete_rally_effort(
                            effort=effort,
                            base_workload=MatchStaminaLog.workload_from_detail(
                                elapsed_seconds=elapsed,
                                estimated_shot_count=shots,
                                abstract_segments=segments,
                            ),
                            won_rally=effort.player_id == rally_winner,
                            attribution=attribution,
                        )
                        for effort in efforts
                    )
                    if efforts is not None
                    else None
                )

            resolution = None
            if gameplan_applied:
                resolution = self._resolve_rally_situation(
                    context=context,
                    rules=rules,
                    trigger=trigger,
                    provisional_winner=rally_winner,
                    server_player_id=server_player_id,
                    trace=control_trace,
                    consecutive_replays=consecutive_replays,
                    rng=detail_rng.branch(SeedScope.MATCH, "rule-situation-v1"),
                )
                rally_winner = resolution.point_winner_player_id
                if resolution.context.kind != "STANDARD":
                    trigger = {
                        "INTERFERENCE": RallyTerminalTrigger.INTERFERENCE_STOP,
                        "BALL_HIT_PLAYER": RallyTerminalTrigger.BALL_HIT_PLAYER,
                        "EXTERNAL_INTERRUPTION": RallyTerminalTrigger.BALL_COURT_OR_EXTERNAL_STOP,
                    }[resolution.context.kind]
                    attribution = (
                        RallyAnalyticalAttribution.NEUTRAL_REPLAY
                        if resolution.replay_required
                        else RallyAnalyticalAttribution.OFFICIAL_AWARD
                    )
            consecutive_replays = consecutive_replays + 1 if rally_winner is None else 0
            if rally_winner == player_a_id:
                games_a += 1
            elif rally_winner == player_b_id:
                games_b += 1

            if control_trace is not None:
                segments = control_trace.control_segment_count
                shots = control_trace.estimated_shot_count
                elapsed = control_trace.active_rally_duration

            set_complete = self._set_finished(
                games_a, games_b, context.games_to, context.win_by
            )
            projected_sets_a = sets_won[player_a_id] + (
                1 if set_complete and games_a > games_b else 0
            )
            projected_sets_b = sets_won[player_b_id] + (
                1 if set_complete and games_b > games_a else 0
            )
            score_after = RallyScoreSnapshot(
                player_a_id=player_a_id,
                player_b_id=player_b_id,
                sets_a=projected_sets_a,
                sets_b=projected_sets_b,
                points_a=games_a,
                points_b=games_b,
            )
            effort_context = None
            player_workloads = None
            if completed_efforts is not None:
                base_workload = MatchStaminaLog.workload_from_detail(
                    elapsed_seconds=elapsed,
                    estimated_shot_count=shots,
                    abstract_segments=segments,
                )
                effort_context = RallyEffortContext(
                    base_workload_units=base_workload,
                    probability_before_effort_player_a=(
                        stamina_outcome.adjusted_probability_player_a
                    ),
                    probability_after_effort_player_a=game_prob_a,
                    player_efforts=completed_efforts,
                )
                player_workloads = {
                    effort.player_id: effort.workload_units
                    for effort in completed_efforts
                }
            next_server = rally_winner or server_player_id
            next_service_box = (
                service_box
                if rally_winner is None
                else match_rng.branch(
                    SeedScope.MATCH, "service-box", rally_index + 1
                ).choice(["LEFT", "RIGHT"])
                if set_complete or next_server != server_player_id
                else "RIGHT"
                if service_box == "LEFT"
                else "LEFT"
            )
            event = RallyEvent._create_from_engine(
                schema_version=(
                    "rally_event.v6"
                    if gameplan_context is not None and control_trace is not None
                    else "rally_event.v4"
                    if control_trace is not None
                    else "rally_event.v3"
                    if effort_context is not None
                    else "rally_event.v2"
                ),
                match_id=context.match_id,
                rally_index=rally_index,
                set_number=set_number,
                rally_in_set=rally_in_set,
                serving_player_id=server_player_id,
                winner_player_id=rally_winner,
                primary_terminal_trigger=trigger,
                analytical_attribution=attribution,
                score_before=score_before,
                score_mutations=(
                    RallyScoreMutation(
                        player_id=rally_winner,
                        reason="OFFICIAL_ADJUSTMENT"
                        if resolution is not None
                        and resolution.context.kind != "STANDARD"
                        else "RALLY_RESULT",
                    ),
                )
                if rally_winner is not None
                else (),
                score_after=score_after,
                abstract_segments=segments,
                estimated_shot_count=shots,
                elapsed_seconds=elapsed,
                rally_seed=str(detail_rng.seed.value),
                post_rally_state=PostRallyStateSnapshot(
                    score=score_after,
                    next_server_player_id=next_server,
                    set_complete=set_complete,
                    match_complete=set_complete
                    and max(projected_sets_a, projected_sets_b) >= target_sets,
                    unsupported_dynamic_state=("mental_stamina",),
                ),
                stamina_outcome_context=stamina_outcome,
                effort_context=effort_context,
                control_trace=control_trace,
                gameplan_context=gameplan_context,
                rules_resolution=resolution,
                official_resolution=resolution.final_call
                if resolution is not None
                else OfficialRallyCall.POINT_AWARDED,
                service_box=service_box if resolution is not None else None,
                next_service_box=next_service_box if resolution is not None else None,
                previous_event_hash=previous_event_hash,
            )
            rally_events.append(event)
            if gameplan_applied:
                gameplan_states = self._record_gameplan_outcome(
                    states=gameplan_states,
                    winner_player_id=rally_winner,
                )
            _, stamina_states = live_reuse.stamina.advance(
                states=stamina_states,
                cause=StaminaTransitionCause.RALLY_WORKLOAD,
                elapsed_seconds=event.elapsed_seconds,
                workload_units=MatchStaminaLog.rally_workload(event),
                player_workload_units=player_workloads,
            )
            if not set_complete:
                # Only the elapsed time and kind are needed live; the timeline
                # reuses this exact sample instead of drawing the restart again.
                interval = self._sample_between_rally_interval(
                    context=context,
                    timing=timing,
                    previous_rally=event,
                    interval_rng=timeline_rng.branch(
                        SeedScope.MATCH, "between-rally", event.rally_index
                    ),
                )
                live_reuse.interval_samples[event.rally_index] = interval
                _, stamina_states = live_reuse.stamina.advance(
                    states=stamina_states,
                    cause=(
                        StaminaTransitionCause.OBJECTIVE_DELAY_RECOVERY
                        if interval.event_type == "OBJECTIVE_DELAY"
                        else StaminaTransitionCause.BETWEEN_RALLY_RECOVERY
                    ),
                    elapsed_seconds=interval.elapsed_seconds,
                    workload_units=0.0,
                )
            previous_event_hash = event.event_hash
            server_player_id = next_server
            service_box = next_service_box
            rally_index += 1
            rally_in_set += 1

        winner_id = player_a_id if games_a > games_b else player_b_id
        loser_id = player_b_id if winner_id == player_a_id else player_a_id
        winner_games = games_a if winner_id == player_a_id else games_b
        loser_games = games_b if winner_id == player_a_id else games_a

        return (
            winner_id,
            SetResult(
                set_number=set_number,
                winner_player_id=winner_id,
                loser_player_id=loser_id,
                winner_games=winner_games,
                loser_games=loser_games,
                was_close_endgame=was_close_endgame,
                ended_by_retirement=False,
            ),
            rally_events,
            rally_index,
            server_player_id,
            stamina_states,
            gameplan_states,
        )

    @classmethod
    def _resolve_rally_situation(
        cls,
        *,
        context: MatchContext,
        rules: EffectiveRallyRulesSnapshot,
        trigger: RallyTerminalTrigger,
        provisional_winner: str,
        server_player_id: str,
        trace: RallyControlTrace,
        consecutive_replays: int,
        rng: DeterministicRng,
    ) -> RallyRulesResolution:
        """Generate abstract terminal facts; the resolver alone awards the point.

        Coefficients are provisional calibration v1, not measured incident rates.
        No geometric collision simulation or referee-error roll is implied.
        """
        player_a, player_b = context.player_a.player, context.player_b.player
        ids = (player_a.player_id, player_b.player_id)
        loser = ids[1] if provisional_winner == ids[0] else ids[0]
        standard = StandardRallyRuleContext(
            striker_player_id=provisional_winner
            if trigger == RallyTerminalTrigger.GOOD_RETURN_UNANSWERED
            else loser,
            non_striker_player_id=loser
            if trigger == RallyTerminalTrigger.GOOD_RETURN_UNANSWERED
            else provisional_winner,
            terminal_trigger=trigger,
        )
        # Faults and serve/first-return openings already have terminal truth.
        # At the generation guard, generate an ordinary finish, never overturn a let.
        if (
            trace.estimated_shot_count <= 2
            or trigger == RallyTerminalTrigger.SERVE_FAULT
            or consecutive_replays >= rules.max_consecutive_replays
        ):
            return RallyRulesResolver.resolve(standard)
        pressure = abs(cls.CONTROL_VALUE[trace.final_state]) / 2.0
        movement_deficit = 1 - (player_a.movement + player_b.movement) / 198.0
        interference_probability = rules.interference_probability * (
            0.75 + 0.35 * pressure + 0.4 * movement_deficit
        )
        roll = rng.random()
        # At an interrupted terminal attempt, identify the would-be striker from
        # alternating service/return order. Counts remain abstract estimates.
        striker = (
            server_player_id
            if trace.estimated_shot_count % 2
            else (ids[1] if server_player_id == ids[0] else ids[0])
        )
        other = ids[1] if striker == ids[0] else ids[0]
        player = player_a if striker == ids[0] else player_b
        non_striker = player_b if striker == ids[0] else player_a
        common = {"striker_player_id": striker, "non_striker_player_id": other}
        if roll < interference_probability:
            obstruction = rng.choice(("VIEW", "ACCESS", "SWING", "FRONT_WALL"))
            good = rng.random() < cls._clamp(
                0.58 + player.movement / 350 - pressure * 0.12, 0.35, 0.95
            )
            swing_blocked = obstruction == "SWING"
            facts = InterferenceRuleContext(
                **common,
                fair_view=obstruction != "VIEW",
                direct_access=obstruction != "ACCESS",
                reasonable_swing=not swing_blocked,
                front_wall_freedom=obstruction != "FRONT_WALL",
                good_return_possible=good,
                winning_return=good and rng.random() < 0.12,
                clearing_effort=rng.random() < 0.55 + non_striker.movement / 300,
                striker_effort=rng.random() >= 0.04,
                self_created_path=rng.random() < 0.03,
                minimal_interference=rng.random() < 0.1 and obstruction == "ACCESS",
                played_through=rng.random() < 0.025,
                swing_prevented=swing_blocked and rng.random() < 0.25,
                turning=rng.random() < 0.06,
                attempt="FURTHER" if rng.random() < 0.035 else "FIRST",
                non_striker_had_time_to_clear=rng.random() >= 0.2,
                front_wall_path="VIA_OTHER_WALL" if rng.random() < 0.25 else "DIRECT",
            )
            return RallyRulesResolver.resolve(facts)
        if roll < interference_probability + rules.ball_hit_probability:
            outbound = rng.random() < 0.8
            good = rng.random() < 0.85
            if not outbound:
                # Once the struck ball returns from the front wall, the receiver
                # is the striker; the previous shot-maker is the non-striker.
                common = {"striker_player_id": other, "non_striker_player_id": striker}
            facts = BallHitPlayerRuleContext(
                **common,
                hit_player="NON_STRIKER" if rng.random() < 0.9 else "STRIKER",
                ball_phase="TO_FRONT_WALL" if outbound else "FROM_FRONT_WALL",
                good_return_possible=good,
                winning_return=good and rng.random() < 0.1,
                front_wall_path="DIRECT" if rng.random() < 0.75 else "VIA_OTHER_WALL",
                attempt=("FURTHER" if rng.random() < 0.1 else "FIRST")
                if outbound
                else rng.choice(("NONE", "FIRST", "FURTHER")),
                turning=outbound and rng.random() < 0.06,
            )
            return RallyRulesResolver.resolve(facts)
        if (
            roll
            < interference_probability
            + rules.ball_hit_probability
            + rules.external_interruption_probability
        ):
            return RallyRulesResolver.resolve(
                ExternalInterruptionRuleContext(
                    **common,
                    reason=rng.choice(
                        ("COURT_CONDITION", "EXTERNAL_DISTRACTION", "BROKEN_BALL")
                    ),
                    interruption_elapsed_seconds=round_places(rng.uniform(30, 90), 3),
                )
            )
        return RallyRulesResolver.resolve(standard)

    def _build_timeline(
        self,
        *,
        context: MatchContext,
        match_rng: DeterministicRng,
        rally_log: MatchRallyLog,
        timing: EffectiveMatchTimingSnapshot,
        termination_reason: MatchTerminationReason,
        retired_at_set_start: int | None,
        interval_samples: dict[int, _BetweenRallySample] | None = None,
    ) -> MatchTimelineLog:
        """Build time truth from an isolated RNG branch after scoring is complete."""

        samples = interval_samples or {}
        timeline_events: list[MatchTimelineEvent] = []
        previous_hash = rally_log.input_snapshot_hash
        timeline_rng = match_rng.branch(SeedScope.MATCH, "timeline-v1")

        for position, rally in enumerate(rally_log.events):
            marker = RallyTimelineEvent._create_from_engine(
                match_id=context.match_id,
                timeline_index=len(timeline_events) + 1,
                rally_index=rally.rally_index,
                set_number=rally.set_number,
                rally_event_hash=rally.event_hash,
                elapsed_seconds=rally.elapsed_seconds,
                previous_event_hash=previous_hash,
            )
            timeline_events.append(marker)
            previous_hash = marker.event_hash

            next_rally = (
                rally_log.events[position + 1]
                if position + 1 < len(rally_log.events)
                else None
            )
            if next_rally is not None and next_rally.set_number == rally.set_number:
                interval = self._between_rally_interval(
                    context=context,
                    timing=timing,
                    previous_rally=rally,
                    interval_rng=timeline_rng.branch(
                        SeedScope.MATCH, "between-rally", rally.rally_index
                    ),
                    timeline_index=len(timeline_events) + 1,
                    previous_event_hash=previous_hash,
                    sample=samples.get(rally.rally_index),
                )
                timeline_events.append(interval)
                previous_hash = interval.event_hash
            elif next_rally is not None or (
                termination_reason == MatchTerminationReason.RETIREMENT
                and retired_at_set_start is not None
                and retired_at_set_start > rally.set_number
            ):
                game_break = self._game_break_event(
                    context=context,
                    timing=timing,
                    previous_rally=rally,
                    timeline_index=len(timeline_events) + 1,
                    previous_event_hash=previous_hash,
                )
                timeline_events.append(game_break)
                previous_hash = game_break.event_hash

        return MatchTimelineLog._construct_from_engine(
            context.match_id,
            rally_log.input_snapshot_hash,
            timeline_events,
            (True, rally_log.schema_version == "match_rally_log.v6"),
        )

    def _between_rally_interval(
        self,
        *,
        context: MatchContext,
        timing: EffectiveMatchTimingSnapshot,
        previous_rally: RallyEvent,
        interval_rng: DeterministicRng,
        timeline_index: int,
        previous_event_hash: str,
        sample: _BetweenRallySample | None = None,
    ) -> BetweenRallyIntervalEvent | ObjectiveDelayEvent:
        if (
            sample is None
            or sample.previous_rally_hash != previous_rally.event_hash
            or sample.interval_seed != interval_rng.seed.value
        ):
            sample = self._sample_between_rally_interval(
                context=context,
                timing=timing,
                previous_rally=previous_rally,
                interval_rng=interval_rng,
            )
        event_type = (
            ObjectiveDelayEvent
            if sample.event_type == "OBJECTIVE_DELAY"
            else BetweenRallyIntervalEvent
        )
        return event_type._create_from_engine(
            match_id=context.match_id,
            timeline_index=timeline_index,
            **sample.values,
            previous_event_hash=previous_event_hash,
        )

    def _sample_between_rally_interval(
        self,
        *,
        context: MatchContext,
        timing: EffectiveMatchTimingSnapshot,
        previous_rally: RallyEvent,
        interval_rng: DeterministicRng,
    ) -> _BetweenRallySample:
        player_a_id = context.player_a.player.player_id
        player_b_id = context.player_b.player.player_id
        server_player_id = previous_rally.post_rally_state.next_server_player_id
        receiver_player_id = (
            player_b_id if server_player_id == player_a_id else player_a_id
        )
        server_profile = timing.profile_for(server_player_id)
        receiver_profile = timing.profile_for(receiver_player_id)
        (
            server_intent_roll,
            receiver_intent_roll,
            server_ready_roll,
            receiver_ready_roll,
            official_ready_roll,
            court_ready_roll,
        ) = interval_rng.first_randoms(
            SeedScope.MATCH,
            ("server-intent",),
            ("receiver-intent",),
            ("server-ready",),
            ("receiver-ready",),
            ("official-ready",),
            ("court-ready",),
        )
        server_intent, server_factors = self._sample_restart_intent(
            roll=server_intent_roll,
            tendency=server_profile.serve_tendency,
            previous_rally=previous_rally,
            games_to=context.games_to,
        )
        receiver_intent, receiver_factors = self._sample_restart_intent(
            roll=receiver_intent_roll,
            tendency=receiver_profile.return_tendency,
            previous_rally=previous_rally,
            games_to=context.games_to,
        )
        server_ready = self._player_ready_seconds(
            roll=server_ready_roll,
            intent=server_intent,
            previous_rally=previous_rally,
            role="server",
        )
        receiver_ready = self._player_ready_seconds(
            roll=receiver_ready_roll,
            intent=receiver_intent,
            previous_rally=previous_rally,
            role="receiver",
        )
        official_ready = round_places(_uniform(official_ready_roll, 5.5, 9.5), 3)
        court_ready = round_places(_uniform(court_ready_roll, 4.0, 8.5), 3)
        readiness = {
            ReadinessComponent.SERVER: server_ready,
            ReadinessComponent.RECEIVER: receiver_ready,
            ReadinessComponent.OFFICIAL: official_ready,
            ReadinessComponent.COURT: court_ready,
        }
        dominant = max(readiness, key=readiness.__getitem__)
        if previous_rally.rules_resolution is not None and isinstance(
            previous_rally.rules_resolution.context, ExternalInterruptionRuleContext
        ):
            facts = previous_rally.rules_resolution.context
            elapsed = round_places(
                max(facts.interruption_elapsed_seconds, *readiness.values()), 3
            )
            return _BetweenRallySample(
                previous_rally_hash=previous_rally.event_hash,
                interval_seed=interval_rng.seed.value,
                event_type="OBJECTIVE_DELAY",
                elapsed_seconds=elapsed,
                values={
                    "after_rally_index": previous_rally.rally_index,
                    "set_number": previous_rally.set_number,
                    "reason": facts.reason,
                    "interruption_elapsed_seconds": facts.interruption_elapsed_seconds,
                    "restart_ready_seconds": round_places(max(readiness.values()), 3),
                    "elapsed_seconds": elapsed,
                },
            )
        elapsed = round_places(max(readiness.values()), 3)
        return _BetweenRallySample(
            previous_rally_hash=previous_rally.event_hash,
            interval_seed=interval_rng.seed.value,
            event_type="BETWEEN_RALLY_INTERVAL",
            elapsed_seconds=elapsed,
            values={
                "after_rally_index": previous_rally.rally_index,
                "set_number": previous_rally.set_number,
                "server_player_id": server_player_id,
                "receiver_player_id": receiver_player_id,
                "server_intent": server_intent,
                "receiver_intent": receiver_intent,
                "server_decision_factors": server_factors,
                "receiver_decision_factors": receiver_factors,
                "server_ready_seconds": server_ready,
                "receiver_ready_seconds": receiver_ready,
                "official_ready_seconds": official_ready,
                "court_ready_seconds": court_ready,
                "dominant_readiness": dominant,
                "elapsed_seconds": elapsed,
                "interval_seed": str(interval_rng.seed.value),
            },
        )

    @staticmethod
    def _game_break_event(
        *,
        context: MatchContext,
        timing: EffectiveMatchTimingSnapshot,
        previous_rally: RallyEvent,
        timeline_index: int,
        previous_event_hash: str,
    ) -> GameBreakEvent:
        return GameBreakEvent._create_from_engine(
            match_id=context.match_id,
            timeline_index=timeline_index,
            after_rally_index=previous_rally.rally_index,
            completed_set_number=previous_rally.set_number,
            nominal_seconds=timing.nominal_game_break_seconds,
            elapsed_seconds=timing.nominal_game_break_seconds,
            dynamic_recovery_applied=True,
            previous_event_hash=previous_event_hash,
        )

    @staticmethod
    def _sample_restart_intent(
        *,
        roll: float,
        tendency: RestartIntent,
        previous_rally: RallyEvent,
        games_to: int,
    ) -> tuple[RestartIntent, tuple[RestartDecisionFactor, ...]]:
        factors = [RestartDecisionFactor.NATURAL_TENDENCY]
        weights = {
            RestartIntent.ACCELERATE: 0.18,
            RestartIntent.NATURAL: 0.64,
            RestartIntent.DELAY: 0.18,
        }
        weights[tendency] += 0.32
        weights[RestartIntent.NATURAL] -= 0.16
        opposite = (
            RestartIntent.DELAY
            if tendency == RestartIntent.ACCELERATE
            else RestartIntent.ACCELERATE
        )
        if tendency != RestartIntent.NATURAL:
            weights[opposite] -= 0.16

        physically_demanding = (
            previous_rally.elapsed_seconds >= 16
            or previous_rally.estimated_shot_count >= 24
        )
        score = previous_rally.score_after
        close_endgame = (
            max(score.points_a, score.points_b) >= games_to - 2
            and abs(score.points_a - score.points_b) <= 2
        )
        recovery_shift = 0.0
        if physically_demanding:
            recovery_shift += 0.12
            factors.append(RestartDecisionFactor.PREVIOUS_RALLY_LOAD)
        if close_endgame:
            recovery_shift += 0.05
            factors.append(RestartDecisionFactor.CLOSE_ENDGAME)
        if recovery_shift:
            weights[RestartIntent.DELAY] += recovery_shift
            weights[RestartIntent.NATURAL] -= recovery_shift

        total = sum(weights.values())
        cumulative = 0.0
        for intent in (
            RestartIntent.ACCELERATE,
            RestartIntent.NATURAL,
            RestartIntent.DELAY,
        ):
            cumulative += weights[intent] / total
            if roll < cumulative:
                return intent, tuple(factors)
        return RestartIntent.DELAY, tuple(factors)

    @staticmethod
    def _player_ready_seconds(
        *,
        roll: float,
        intent: RestartIntent,
        previous_rally: RallyEvent,
        role: str,
    ) -> float:
        lower, upper = (7.5, 13.0) if role == "server" else (8.0, 13.5)
        base = _uniform(roll, lower, upper)
        workload_delay = min(
            3.0,
            max(0.0, previous_rally.elapsed_seconds - 8.0) * 0.06
            + max(0, previous_rally.estimated_shot_count - 12) * 0.045,
        )
        intent_adjustment = {
            RestartIntent.ACCELERATE: -1.8,
            RestartIntent.NATURAL: 0.0,
            RestartIntent.DELAY: 2.4,
        }[intent]
        return round_places(
            MatchEngine._clamp(
                base + workload_delay + intent_adjustment,
                5.0,
                22.0,
            ),
            3,
        )

    @staticmethod
    def _base_strength(participant: MatchParticipantContext) -> float:
        p = participant.player
        weighted = (
            p.technique * 0.21
            + p.movement * 0.18
            + p.physical * 0.14
            + p.mental * 0.14
            + p.consistency * 0.12
            + p.clutch * 0.11
            + p.recovery * 0.10
        ) / 99.0
        modifiers = (
            participant.form_modifier * 0.35
            + participant.sharpness_modifier * 0.20
            + participant.fatigue_modifier * 0.3
            + participant.health_modifier * 0.25
            + participant.travel_modifier * 0.1
        )
        return weighted + modifiers

    @staticmethod
    def _style_and_archetype_adjustment(
        style_a: str,
        style_b: str,
        archetype_a: str,
        archetype_b: str,
        *,
        include_style: bool = True,
    ) -> tuple[float, float]:
        style_adjustment = (
            MatchEngine.STYLE_MATCHUP_EDGES.get((style_a, style_b), 0.0)
            if include_style
            else 0.0
        )
        adj_a = style_adjustment + MatchEngine.ARCHETYPE_MATCHUP_EDGES.get(
            (archetype_a, archetype_b),
            0.0,
        )
        return adj_a, -adj_a

    @staticmethod
    def _set_finished(games_a: int, games_b: int, games_to: int, win_by: int) -> bool:
        return (games_a >= games_to or games_b >= games_to) and abs(
            games_a - games_b
        ) >= win_by

    @staticmethod
    def _clamp(value: float, min_value: float, max_value: float) -> float:
        if value <= min_value:
            return min_value
        if value >= max_value:
            return max_value
        return value

    @classmethod
    def _prepare_rally_gameplans(
        cls,
        *,
        context: MatchContext,
        effective: EffectiveMatchGameplanSnapshot,
        states: tuple[PlayerGameplanState, PlayerGameplanState],
        stamina_states: tuple[PlayerStaminaState, PlayerStaminaState],
        rally_index: int,
        rng: DeterministicRng,
    ) -> tuple[
        RallyGameplanContext,
        tuple[PlayerGameplanState, PlayerGameplanState],
    ]:
        """Choose from information available before this rally, then expose effects."""

        participants = (context.player_a, context.player_b)
        player_ids = tuple(participant.player.player_id for participant in participants)
        if tuple(state.player_id for state in states) != player_ids:
            raise ValueError("runtime gameplan states must match participant order")
        current_plans = tuple(state.active_plan for state in states)
        decisions: list[PlayerRallyGameplanDecision] = []
        next_states: list[PlayerGameplanState] = []
        for player_index, participant in enumerate(participants):
            decision, next_state = cls._review_player_gameplan(
                participant=participant,
                opponent_active_plan=current_plans[1 - player_index],
                effective=effective,
                state=states[player_index],
                rally_index=rally_index,
                rng=rng.branch(SeedScope.MATCH, player_ids[player_index]),
            )
            decisions.append(decision)
            next_states.append(next_state)

        active_plans = tuple(state.active_plan for state in next_states)
        effects: list[PlayerGameplanRallyEffect] = []
        for player_index, plan in enumerate(active_plans):
            profile = effective.profile_for(plan.player_id)
            reserve = cls._stamina_reserve(stamina_states[player_index])
            execution_factor = cls._clamp(
                plan.base_execution_factor * (0.78 + reserve * 0.22),
                0.35,
                1.08,
            )
            counter_fit = effective.counter_fit(
                plan.axes, active_plans[1 - player_index].axes
            )
            natural_fit = 1.0 - plan.axes.mean_distance(profile.axes)
            tactical_fit = (
                counter_fit
                if plan.strategy == GameplanStrategy.COUNTER_ESTIMATE
                else natural_fit
            )
            control_signal = cls._clamp(
                (execution_factor - 0.76) * 0.19 + (tactical_fit - 0.60) * 0.09,
                -0.25,
                0.25,
            )
            pace_signal = cls._clamp(
                (plan.axes.tempo - 0.5) * 0.34 + (plan.axes.risk - 0.5) * 0.08,
                -0.30,
                0.30,
            )
            closure_signal = cls._clamp(
                (plan.axes.risk - 0.5) * 0.055 + (plan.axes.tempo - 0.5) * 0.018,
                -0.10,
                0.10,
            )
            workload_factor = cls._clamp(
                1.0
                + (plan.axes.tempo - 0.5) * 0.10
                + (plan.axes.court_positioning - 0.5) * 0.06
                + (1.0 - plan.style_familiarity) * 0.13
                + max(0.0, 0.78 - execution_factor) * 0.08,
                0.75,
                1.35,
            )
            effects.append(
                PlayerGameplanRallyEffect(
                    player_id=plan.player_id,
                    execution_factor=round_places(execution_factor, 8),
                    actual_counter_fit=round_places(counter_fit, 8),
                    control_execution_signal=round_places(control_signal, 8),
                    pace_preference_signal=round_places(pace_signal, 8),
                    closure_pressure_signal=round_places(closure_signal, 8),
                    workload_factor=round_places(workload_factor, 8),
                )
            )

        gameplan_context = RallyGameplanContext(
            player_decisions=tuple(decisions),
            player_effects=tuple(effects),
            control_drive_adjustment_player_a=round_places(
                effects[0].control_execution_signal
                - effects[1].control_execution_signal,
                8,
            ),
            shared_pace_signal=round_places(
                sum(effect.pace_preference_signal for effect in effects) / 2.0,
                8,
            ),
            shared_closure_probability_adjustment=round_places(
                sum(effect.closure_pressure_signal for effect in effects) / 2.0,
                8,
            ),
        )
        return gameplan_context, tuple(next_states)

    @classmethod
    def _review_player_gameplan(
        cls,
        *,
        participant: MatchParticipantContext,
        opponent_active_plan: PlayerActiveGameplan,
        effective: EffectiveMatchGameplanSnapshot,
        state: PlayerGameplanState,
        rally_index: int,
        rng: DeterministicRng,
    ) -> tuple[PlayerRallyGameplanDecision, PlayerGameplanState]:
        plan = state.active_plan
        observed_rallies = state.rallies_since_reassessment
        point_differential = (
            state.points_won_since_reassessment - state.points_lost_since_reassessment
        )
        raw_signal = point_differential / observed_rallies if observed_rallies else 0.0
        profile = effective.profile_for(state.player_id)

        if rally_index == 1 and observed_rallies == 0:
            action = GameplanDecisionAction.START
            reason = GameplanDecisionReason.INITIAL_SELECTION
            perceived_signal = 0.0
            next_state = state
        elif observed_rallies < plan.reassessment_after_rallies:
            action = GameplanDecisionAction.STICK
            reason = GameplanDecisionReason.REVIEW_NOT_DUE
            perceived_signal = raw_signal
            next_state = state
        else:
            perception_error = (
                0.08
                + (1.0 - profile.adaptability_proxy) * 0.15
                + (1.0 - plan.opponent_estimate.confidence) * 0.16
            )
            perceived_signal = cls._clamp(
                raw_signal + rng.uniform(-perception_error, perception_error),
                -1.0,
                1.0,
            )
            poor_signal = perceived_signal < -0.16
            expected_later = (
                plan.time_horizon == GameplanTimeHorizon.MATCH_LONG
                and rally_index
                < plan.selected_before_rally_index
                + plan.anticipated_payoff_after_rallies
            )
            stick_score = (
                plan.confidence * 0.44
                + (1.0 - profile.adaptability_proxy) * 0.24
                + (0.28 if expected_later else 0.0)
                + rng.uniform(-0.18, 0.18)
            )
            if poor_signal and stick_score < 0.53:
                plan = effective.revise_plan(
                    participant=participant,
                    opponent_active_axes=opponent_active_plan.axes,
                    previous_plan=plan,
                    selected_before_rally_index=rally_index,
                    rng=rng.branch(SeedScope.MATCH, "adapt", plan.revision + 1),
                )
                action = GameplanDecisionAction.ADAPT
                reason = GameplanDecisionReason.NEGATIVE_REASSESSMENT
            else:
                action = GameplanDecisionAction.STICK
                if expected_later and poor_signal:
                    reason = GameplanDecisionReason.EXPECTED_LATER_PAYOFF
                elif raw_signal < -0.16 <= perceived_signal:
                    reason = GameplanDecisionReason.MISREAD_PERFORMANCE_STICK
                elif poor_signal and profile.adaptability_proxy < 0.52:
                    reason = GameplanDecisionReason.LOW_ADAPTABILITY_STICK
                elif poor_signal:
                    reason = GameplanDecisionReason.HIGH_CONFIDENCE_STICK
                else:
                    reason = GameplanDecisionReason.OBSERVED_PLAN_WORKING
            next_state = PlayerGameplanState(
                player_id=state.player_id,
                active_plan=plan,
                rallies_since_reassessment=0,
                points_won_since_reassessment=0,
                points_lost_since_reassessment=0,
            )

        decision = PlayerRallyGameplanDecision(
            player_id=state.player_id,
            active_plan=plan,
            action=action,
            reason=reason,
            observed_rallies=observed_rallies,
            observed_neutral_replays=state.neutral_replays_since_reassessment,
            observed_point_differential=point_differential,
            perceived_performance_signal=round_places(perceived_signal, 8),
        )
        return decision, next_state

    @staticmethod
    def _record_gameplan_outcome(
        *,
        states: tuple[PlayerGameplanState, PlayerGameplanState],
        winner_player_id: str | None,
    ) -> tuple[PlayerGameplanState, PlayerGameplanState]:
        if winner_player_id is not None and winner_player_id not in {
            state.player_id for state in states
        }:
            raise ValueError("gameplan outcome winner must be a match participant")
        return tuple(
            PlayerGameplanState(
                player_id=state.player_id,
                active_plan=state.active_plan,
                rallies_since_reassessment=state.rallies_since_reassessment + 1,
                points_won_since_reassessment=(
                    state.points_won_since_reassessment
                    + (state.player_id == winner_player_id)
                ),
                points_lost_since_reassessment=(
                    state.points_lost_since_reassessment
                    + (
                        winner_player_id is not None
                        and state.player_id != winner_player_id
                    )
                ),
                neutral_replays_since_reassessment=state.neutral_replays_since_reassessment
                + (winner_player_id is None),
            )
            for state in states
        )

    @classmethod
    def _select_rally_effort(
        cls,
        *,
        participant: MatchParticipantContext,
        state: PlayerStaminaState,
        own_points: int,
        opponent_points: int,
        games_to: int,
        rng: DeterministicRng,
        gameplan: PlayerRallyGameplanDecision | None = None,
    ) -> PlayerRallyEffort:
        """Choose an imperfect pre-rally effort intent from information the player has."""

        player = participant.player
        # Explicit pre-alpha calibration only: the Master fixes the four choices and
        # limited perception, while leaving their exact decision mathematics open.
        actual_reserve = (
            state.current(StaminaDimension.EXPLOSIVE)
            / state.capacity(StaminaDimension.EXPLOSIVE)
            * 0.45
            + state.current(StaminaDimension.RALLY)
            / state.capacity(StaminaDimension.RALLY)
            * 0.35
            + state.current(StaminaDimension.MATCH)
            / state.capacity(StaminaDimension.MATCH)
            * 0.20
        )
        perception_error = 0.085 - player.mental / 99.0 * 0.045
        perceived_reserve = round_places(
            cls._clamp(
                actual_reserve + rng.uniform(-perception_error, perception_error),
                0.0,
                1.0,
            ),
            8,
        )

        factors = [RallyEffortDecisionFactor.NATURAL_STYLE]
        score = (
            (gameplan.axes.risk - 0.5) * 0.72 + (gameplan.axes.tempo - 0.5) * 0.24
            if gameplan is not None
            else {
                "attacking": 0.35,
                "retrieving": 0.20,
                "front-court": 0.20,
                "counter-punching": 0.05,
                "tempo-controller": -0.10,
            }.get(player.play_style, 0.0)
        )
        if perceived_reserve < 0.38:
            score -= 0.85
            factors.append(RallyEffortDecisionFactor.PERCEIVED_LOW_RESERVE)
        elif perceived_reserve < 0.58:
            score -= 0.35
            factors.append(RallyEffortDecisionFactor.PERCEIVED_LOW_RESERVE)

        close_endgame = (
            own_points >= games_to - 2
            and opponent_points >= games_to - 2
            and abs(own_points - opponent_points) <= 2
        )
        if close_endgame:
            score += 0.65
            factors.append(RallyEffortDecisionFactor.CLOSE_ENDGAME)
        elif own_points <= opponent_points - 3:
            score += 0.35
            factors.append(RallyEffortDecisionFactor.TRAILING_SCORE)
        elif own_points >= opponent_points + 4:
            score -= 0.25
            factors.append(RallyEffortDecisionFactor.LEADING_SCORE)

        tactical_noise = rng.uniform(-0.38, 0.38)
        score += tactical_noise
        if abs(tactical_noise) >= 0.25:
            factors.append(RallyEffortDecisionFactor.TACTICAL_VARIATION)

        if score < -0.45:
            level = RallyEffortLevel.CONSERVE
        elif score < 0.45:
            level = RallyEffortLevel.NORMAL
        elif score < 0.95:
            level = RallyEffortLevel.INCREASED
        else:
            level = RallyEffortLevel.MAXIMUM

        requested = {
            RallyEffortLevel.CONSERVE: 0.78,
            RallyEffortLevel.NORMAL: 1.00,
            RallyEffortLevel.INCREASED: 1.16,
            RallyEffortLevel.MAXIMUM: 1.32,
        }[level]
        physical_execution = cls._clamp(
            0.45 + actual_reserve * 0.40 + player.physical / 99.0 * 0.15,
            0.45,
            1.0,
        )
        executed = (
            1.0 + (requested - 1.0) * physical_execution
            if requested > 1.0
            else requested
        )
        movement_efficiency = cls._clamp(
            1.12 - player.movement / 450.0 - player.physical / 900.0,
            0.82,
            1.12,
        )
        style_workload = {
            "attacking": 1.05,
            "retrieving": 1.10,
            "front-court": 1.02,
            "counter-punching": 0.98,
            "tempo-controller": 0.94,
        }.get(player.play_style, 1.0)
        outcome_adjustment = (executed - 1.0) * 0.10
        return PlayerRallyEffort(
            player_id=player.player_id,
            intended_level=level,
            decision_factors=tuple(factors),
            perceived_reserve=perceived_reserve,
            requested_intensity_multiplier=round_places(requested, 8),
            executed_intensity_multiplier=round_places(executed, 8),
            outcome_strength_adjustment=round_places(outcome_adjustment, 8),
            movement_efficiency_factor=round_places(movement_efficiency, 8),
            style_workload_factor=round_places(style_workload, 8),
            pressure_workload_factor=1.0,
            workload_units=0.0,
        )

    @staticmethod
    def _complete_rally_effort(
        *,
        effort: PlayerRallyEffort,
        base_workload: float,
        won_rally: bool,
        attribution: RallyAnalyticalAttribution,
    ) -> PlayerRallyEffort:
        # Until hidden control states are active, the terminal result is a bounded
        # proxy for who carried more pressure load; it is logged and replaceable.
        pressure_factor = 0.96 if won_rally else 1.08
        if not won_rally and attribution == RallyAnalyticalAttribution.FORCED_ERROR:
            pressure_factor += 0.05
        workload = (
            base_workload
            * effort.executed_intensity_multiplier
            * effort.movement_efficiency_factor
            * effort.style_workload_factor
            * pressure_factor
        )
        return effort.model_copy(
            update={
                "pressure_workload_factor": round_places(pressure_factor, 8),
                "workload_units": round_places(workload, 4),
            }
        )

    @classmethod
    def _simulate_hidden_control_rally(
        cls,
        *,
        context: MatchContext,
        server_player_id: str,
        base_probability_player_a: float,
        efforts: tuple[PlayerRallyEffort, PlayerRallyEffort],
        stamina_states: tuple[PlayerStaminaState, PlayerStaminaState],
        calibration: RallyCalibrationProfile,
        terminal_roll: float,
        rng: DeterministicRng,
        gameplan_context: RallyGameplanContext | None = None,
    ) -> tuple[
        str,
        RallyTerminalTrigger,
        RallyAnalyticalAttribution,
        RallyControlTrace,
        tuple[PlayerRallyEffort, PlayerRallyEffort],
    ]:
        """Create one causal opening -> control -> terminal rally truth."""

        participants = (context.player_a, context.player_b)
        player_ids = tuple(participant.player.player_id for participant in participants)
        if tuple(effort.player_id for effort in efforts) != player_ids:
            raise ValueError("rally efforts must use match participant order")
        if tuple(state.player_id for state in stamina_states) != player_ids:
            raise ValueError("rally stamina must use match participant order")
        if server_player_id not in player_ids:
            raise ValueError("rally server must be a match participant")
        if (
            gameplan_context is not None
            and tuple(
                decision.player_id for decision in gameplan_context.player_decisions
            )
            != player_ids
        ):
            raise ValueError("rally gameplans must use match participant order")
        gameplan_effects = (
            gameplan_context.player_effects
            if gameplan_context is not None
            else (None, None)
        )
        gameplan_decisions = (
            gameplan_context.player_decisions
            if gameplan_context is not None
            else (None, None)
        )

        opening_rng = rng.branch(SeedScope.MATCH, "opening")
        (
            opening_control_roll,
            opening_terminal_roll,
            opening_duration_roll,
        ) = opening_rng.first_randoms(
            SeedScope.MATCH, ("control",), ("closure",), ("duration",)
        )
        opening_state = cls._opening_control_state(
            context=context,
            server_player_id=server_player_id,
            base_probability_player_a=base_probability_player_a,
            roll=opening_control_roll,
            gameplan_context=gameplan_context,
        )
        current_levels = [effort.intended_level for effort in efforts]
        actual_reserves = [cls._stamina_reserve(state) for state in stamina_states]
        opening_terminal_probability = round_places(
            cls._clamp(
                calibration.opening_terminal_probability
                * (
                    0.92
                    + 0.08
                    * sum(effort.executed_intensity_multiplier for effort in efforts)
                    / 2.0
                )
                + (
                    gameplan_context.shared_closure_probability_adjustment * 0.40
                    if gameplan_context is not None
                    else 0.0
                ),
                0.03,
                0.16,
            ),
            8,
        )
        opening_shots = 2
        opening_duration_range = calibration.opening_elapsed_seconds_range
        opening_elapsed = round_places(
            _uniform(opening_duration_roll, *opening_duration_range),
            3,
        )
        opening_base_workload = 0.22 + opening_elapsed * 0.04 + opening_shots * 0.025
        opening_workloads: list[float] = []
        pressure_samples: list[list[tuple[float, float]]] = [[], []]
        for player_index, effort in enumerate(efforts):
            pressure_factor = cls._control_pressure_factor(
                state_value=float(cls.CONTROL_VALUE[opening_state]),
                player_index=player_index,
                calibration=calibration,
            )
            opening_workload = round_places(
                opening_base_workload
                * effort.executed_intensity_multiplier
                * effort.movement_efficiency_factor
                * effort.style_workload_factor
                * (
                    gameplan_effects[player_index].workload_factor
                    if gameplan_effects[player_index] is not None
                    else 1.0
                )
                * pressure_factor,
                4,
            )
            opening_workloads.append(opening_workload)
            pressure_samples[player_index].append(
                (pressure_factor, opening_base_workload)
            )

        if opening_terminal_roll < opening_terminal_probability:
            terminal_probability = cls._terminal_control_probability(
                base_probability_player_a=base_probability_player_a,
                final_state=opening_state,
                mean_control_value=float(cls.CONTROL_VALUE[opening_state]),
                calibration=calibration,
            )
            winner_player_id = (
                player_ids[0] if terminal_roll < terminal_probability else player_ids[1]
            )
            cause_rng = rng.branch(SeedScope.MATCH, "terminal", "cause")
            if winner_player_id != server_player_id and cause_rng.random() < 0.22:
                trigger = RallyTerminalTrigger.SERVE_FAULT
                attribution = RallyAnalyticalAttribution.UNFORCED_ERROR
                opening_shots = 1
                serve_fault_duration_range = (
                    calibration.serve_fault_elapsed_seconds_range
                )
                opening_elapsed = round_places(
                    opening_rng.branch(SeedScope.MATCH, "serve-fault-duration").uniform(
                        *serve_fault_duration_range
                    ),
                    3,
                )
                opening_base_workload = (
                    0.22 + opening_elapsed * 0.04 + opening_shots * 0.025
                )
                opening_workloads = []
                pressure_samples = [[], []]
                for player_index, effort in enumerate(efforts):
                    pressure_factor = cls._control_pressure_factor(
                        state_value=float(cls.CONTROL_VALUE[opening_state]),
                        player_index=player_index,
                        calibration=calibration,
                    )
                    opening_workloads.append(
                        round_places(
                            opening_base_workload
                            * effort.executed_intensity_multiplier
                            * effort.movement_efficiency_factor
                            * effort.style_workload_factor
                            * (
                                gameplan_effects[player_index].workload_factor
                                if gameplan_effects[player_index] is not None
                                else 1.0
                            )
                            * pressure_factor,
                            4,
                        )
                    )
                    pressure_samples[player_index].append(
                        (pressure_factor, opening_base_workload)
                    )
            else:
                trigger = RallyTerminalTrigger.GOOD_RETURN_UNANSWERED
                attribution = RallyAnalyticalAttribution.CLEAN_WINNER

            control_workloads, completed_efforts = cls._complete_control_workloads(
                efforts=efforts,
                opening_workloads=tuple(opening_workloads),
                segments=(),
                terminal_workloads=(0.0, 0.0),
                pressure_samples=pressure_samples,
            )
            trace = RallyControlTrace(
                calibration_version=calibration.calibration_version,
                trace_seed=str(rng.seed.value),
                opening_state=opening_state,
                opening_terminal_probability=opening_terminal_probability,
                opening_terminal_roll=opening_terminal_roll,
                segments=(),
                final_state=opening_state,
                closure_reason=RallyClosureReason.OPENING_TERMINAL,
                control_segment_count=0,
                opening_shot_count=opening_shots,
                terminal_shot_count=0,
                estimated_shot_count=opening_shots,
                opening_elapsed_seconds=opening_elapsed,
                terminal_elapsed_seconds=0.0,
                active_rally_duration=opening_elapsed,
                probability_before_control_player_a=base_probability_player_a,
                terminal_probability_player_a=terminal_probability,
                terminal_roll=terminal_roll,
                player_workloads=control_workloads,
            )
            return (
                winner_player_id,
                trigger,
                attribution,
                trace,
                completed_efforts,
            )

        segments: list[RallyControlSegment] = []
        cumulative_workloads = list(opening_workloads)
        current_state = opening_state
        # Every random number of a segment is the first one of its own branch.
        segment_draws = (
            ("effort", player_ids[0]),
            ("effort", player_ids[1]),
            ("transition",),
            ("pace",),
            ("shots",),
            ("duration",),
            ("closure",),
        )
        for segment_index in range(1, calibration.maximum_control_segments + 1):
            (
                *effort_rolls,
                transition_roll,
                pace_roll,
                shots_roll,
                duration_roll,
                closure_roll,
            ) = rng.branch(SeedScope.MATCH, "segment", segment_index).first_randoms(
                SeedScope.MATCH, *segment_draws
            )
            effort_changes: list[RallyEffortChange] = []
            for player_index, participant in enumerate(participants):
                perceived_reserve = cls._clamp(
                    efforts[player_index].perceived_reserve
                    - cumulative_workloads[player_index] * 0.018,
                    0.0,
                    1.0,
                )
                next_level, change = cls._within_rally_effort_change(
                    participant=participant,
                    player_index=player_index,
                    control_state=current_state,
                    current_level=current_levels[player_index],
                    perceived_reserve=perceived_reserve,
                    calibration=calibration,
                    decision_roll=effort_rolls[player_index],
                    gameplan=gameplan_decisions[player_index],
                )
                current_levels[player_index] = next_level
                if change is not None:
                    effort_changes.append(change)

            intensities = tuple(
                cls._executed_effort_intensity(
                    level=current_levels[player_index],
                    actual_reserve=cls._clamp(
                        actual_reserves[player_index]
                        - cumulative_workloads[player_index] * 0.012,
                        0.0,
                        1.0,
                    ),
                    physical=participants[player_index].player.physical,
                )
                for player_index in range(2)
            )
            next_state = cls._next_control_state(
                current_state=current_state,
                base_probability_player_a=base_probability_player_a,
                intensity_a=intensities[0],
                intensity_b=intensities[1],
                calibration=calibration,
                roll=transition_roll,
                gameplan_control_drive=(
                    gameplan_context.control_drive_adjustment_player_a
                    if gameplan_context is not None
                    else 0.0
                ),
            )
            transition_distance = abs(
                cls.CONTROL_VALUE[next_state] - cls.CONTROL_VALUE[current_state]
            )
            transition_kind = (
                RallyControlTransitionKind.STAY
                if transition_distance == 0
                else RallyControlTransitionKind.LOCAL_SHIFT
                if transition_distance == 1
                else RallyControlTransitionKind.DIRECT_REVERSAL
                if transition_distance == 4
                else RallyControlTransitionKind.SIGNIFICANT_BREAK
            )
            pace = cls._rally_phase_pace(
                participants=participants,
                intensities=intensities,
                roll=pace_roll,
                gameplan_context=gameplan_context,
            )
            segment_shots = cls._segment_shot_count(
                pace=pace,
                calibration=calibration,
                roll=shots_roll,
            )
            segment_elapsed = cls._segment_elapsed_seconds(
                pace=pace,
                estimated_shot_count=segment_shots,
                calibration=calibration,
                roll=duration_roll,
            )
            segment_base_workload = (
                0.055 + segment_elapsed * 0.045 + segment_shots * 0.022
            )
            mean_state_value = (
                cls.CONTROL_VALUE[current_state] + cls.CONTROL_VALUE[next_state]
            ) / 2.0
            segment_player_workloads: list[PlayerControlSegmentWorkload] = []
            for player_index, effort in enumerate(efforts):
                pressure_factor = cls._control_pressure_factor(
                    state_value=mean_state_value,
                    player_index=player_index,
                    calibration=calibration,
                )
                workload_units = round_places(
                    segment_base_workload
                    * intensities[player_index]
                    * effort.movement_efficiency_factor
                    * effort.style_workload_factor
                    * (
                        gameplan_effects[player_index].workload_factor
                        if gameplan_effects[player_index] is not None
                        else 1.0
                    )
                    * pressure_factor,
                    4,
                )
                cumulative_workloads[player_index] += workload_units
                pressure_samples[player_index].append(
                    (pressure_factor, segment_base_workload)
                )
                segment_player_workloads.append(
                    PlayerControlSegmentWorkload(
                        player_id=player_ids[player_index],
                        effort_level=current_levels[player_index],
                        intensity_multiplier=intensities[player_index],
                        control_pressure_factor=round_places(pressure_factor, 8),
                        workload_units=workload_units,
                    )
                )

            closure_probability = cls._segment_closure_probability(
                segment_index=segment_index,
                control_state=next_state,
                pace=pace,
                mean_intensity=sum(intensities) / 2.0,
                calibration=calibration,
                gameplan_closure_adjustment=(
                    gameplan_context.shared_closure_probability_adjustment
                    if gameplan_context is not None
                    else 0.0
                ),
            )
            closed_rally = closure_roll < closure_probability
            segment = RallyControlSegment(
                segment_index=segment_index,
                state_before=current_state,
                state_after=next_state,
                transition_kind=transition_kind,
                phase_pace=pace,
                estimated_shot_count=segment_shots,
                elapsed_seconds=segment_elapsed,
                closure_probability=closure_probability,
                closure_roll=closure_roll,
                closed_rally=closed_rally,
                effort_changes=tuple(effort_changes),
                player_workloads=tuple(segment_player_workloads),
            )
            segments.append(segment)
            current_state = next_state
            if closed_rally:
                closure_reason = (
                    RallyClosureReason.HARD_SEGMENT_CAP
                    if segment_index == calibration.maximum_control_segments
                    else RallyClosureReason.NATURAL_TERMINAL
                )
                break
        else:  # pragma: no cover - segment 24 is forced closed by calibration logic.
            raise RuntimeError("hidden rally control exceeded its hard segment cap")

        control_value_map = cls.CONTROL_VALUE
        segment_shots_total = 0
        segment_weighted_control = 0
        segment_elapsed_total = 0.0
        for segment in segments:
            shots = segment.estimated_shot_count
            segment_shots_total += shots
            segment_weighted_control += control_value_map[segment.state_after] * shots
            segment_elapsed_total += segment.elapsed_seconds
        control_weight = opening_shots + segment_shots_total
        mean_control_value = (
            control_value_map[opening_state] * opening_shots + segment_weighted_control
        ) / control_weight
        terminal_probability = cls._terminal_control_probability(
            base_probability_player_a=base_probability_player_a,
            final_state=current_state,
            mean_control_value=mean_control_value,
            calibration=calibration,
        )
        terminal_rng = rng.branch(SeedScope.MATCH, "terminal")
        winner_player_id = (
            player_ids[0] if terminal_roll < terminal_probability else player_ids[1]
        )
        trigger, attribution = cls._control_terminal_detail(
            final_state=current_state,
            winner_player_id=winner_player_id,
            player_a_id=player_ids[0],
            rng=terminal_rng.branch(SeedScope.MATCH, "cause"),
        )
        terminal_shots = 1
        terminal_duration_range = calibration.terminal_elapsed_seconds_range
        terminal_elapsed = round_places(
            terminal_rng.branch(SeedScope.MATCH, "duration").uniform(
                *terminal_duration_range
            ),
            3,
        )
        terminal_base_workload = 0.075 + terminal_elapsed * 0.04 + 0.025
        terminal_workloads: list[float] = []
        for player_index, effort in enumerate(efforts):
            pressure_factor = cls._control_pressure_factor(
                state_value=float(control_value_map[current_state]),
                player_index=player_index,
                calibration=calibration,
            )
            terminal_workload = round_places(
                terminal_base_workload
                * cls._executed_effort_intensity(
                    level=current_levels[player_index],
                    actual_reserve=cls._clamp(
                        actual_reserves[player_index]
                        - cumulative_workloads[player_index] * 0.012,
                        0.0,
                        1.0,
                    ),
                    physical=participants[player_index].player.physical,
                )
                * effort.movement_efficiency_factor
                * effort.style_workload_factor
                * (
                    gameplan_effects[player_index].workload_factor
                    if gameplan_effects[player_index] is not None
                    else 1.0
                )
                * pressure_factor,
                4,
            )
            terminal_workloads.append(terminal_workload)
            pressure_samples[player_index].append(
                (pressure_factor, terminal_base_workload)
            )

        control_workloads, completed_efforts = cls._complete_control_workloads(
            efforts=efforts,
            opening_workloads=tuple(opening_workloads),
            segments=tuple(segments),
            terminal_workloads=tuple(terminal_workloads),
            pressure_samples=pressure_samples,
        )
        estimated_shots = opening_shots + segment_shots_total + terminal_shots
        active_duration = round_places(
            opening_elapsed + segment_elapsed_total + terminal_elapsed,
            3,
        )
        trace = RallyControlTrace(
            calibration_version=calibration.calibration_version,
            trace_seed=str(rng.seed.value),
            opening_state=opening_state,
            opening_terminal_probability=opening_terminal_probability,
            opening_terminal_roll=opening_terminal_roll,
            segments=tuple(segments),
            final_state=current_state,
            closure_reason=closure_reason,
            control_segment_count=len(segments),
            opening_shot_count=opening_shots,
            terminal_shot_count=terminal_shots,
            estimated_shot_count=estimated_shots,
            opening_elapsed_seconds=opening_elapsed,
            terminal_elapsed_seconds=terminal_elapsed,
            active_rally_duration=active_duration,
            probability_before_control_player_a=base_probability_player_a,
            terminal_probability_player_a=terminal_probability,
            terminal_roll=terminal_roll,
            player_workloads=control_workloads,
        )
        return (
            winner_player_id,
            trigger,
            attribution,
            trace,
            completed_efforts,
        )

    @classmethod
    def _opening_control_state(
        cls,
        *,
        context: MatchContext,
        server_player_id: str,
        base_probability_player_a: float,
        roll: float,
        gameplan_context: RallyGameplanContext | None = None,
    ) -> RallyControlState:
        player_a = context.player_a.player
        player_b = context.player_b.player
        server = player_a if server_player_id == player_a.player_id else player_b
        receiver = player_b if server is player_a else player_a
        serve_execution = (
            server.technique * 0.62 + server.consistency * 0.23 + server.mental * 0.15
        ) / 99.0
        return_execution = (
            receiver.technique * 0.48
            + receiver.movement * 0.32
            + receiver.consistency * 0.20
        ) / 99.0
        role_edge_for_a = serve_execution - return_execution
        if server.player_id != player_a.player_id:
            role_edge_for_a *= -1
        base_edge = cls._probability_logit(base_probability_player_a) / 5.0
        gameplan_drive = (
            gameplan_context.control_drive_adjustment_player_a * 1.55
            if gameplan_context is not None
            else 0.0
        )
        signal = (
            base_edge
            + role_edge_for_a * 0.90
            + gameplan_drive
            + _uniform(roll, -0.68, 0.68)
        )
        if signal >= 0.76:
            return RallyControlState.STRONG_CONTROL_A
        if signal >= 0.20:
            return RallyControlState.SLIGHT_CONTROL_A
        if signal > -0.20:
            return RallyControlState.NEUTRAL
        if signal > -0.76:
            return RallyControlState.SLIGHT_CONTROL_B
        return RallyControlState.STRONG_CONTROL_B

    @classmethod
    def _within_rally_effort_change(
        cls,
        *,
        participant: MatchParticipantContext,
        player_index: int,
        control_state: RallyControlState,
        current_level: RallyEffortLevel,
        perceived_reserve: float,
        calibration: RallyCalibrationProfile,
        decision_roll: float,
        gameplan: PlayerRallyGameplanDecision | None = None,
    ) -> tuple[RallyEffortLevel, RallyEffortChange | None]:
        state_value = cls.CONTROL_VALUE[control_state]
        own_control = state_value if player_index == 0 else -state_value
        pressure = -own_control if own_control < 0 else 0
        level_index = cls.EFFORT_LEVEL_INDEX[current_level]
        direction = 0
        reason: RallyEffortChangeReason | None = None

        if perceived_reserve < 0.40 and level_index > 0:
            probability = calibration.low_reserve_effort_change_probability * (
                1.0 if perceived_reserve < 0.25 else 0.68
            )
            if decision_roll < probability:
                direction = -1
                reason = RallyEffortChangeReason.CONSERVE_LOW_RESERVE
        elif pressure > 0 and level_index < len(cls.EFFORT_LEVELS) - 1:
            probability = calibration.strong_pressure_effort_change_probability * (
                1.0 if pressure == 2 else 0.52
            )
            if decision_roll < probability:
                direction = 1
                reason = RallyEffortChangeReason.RESPOND_TO_PRESSURE
        elif own_control > 0 and level_index < len(cls.EFFORT_LEVELS) - 1:
            style_factor = (
                0.55 + gameplan.axes.risk * 0.70
                if gameplan is not None
                else 1.0
                if participant.player.play_style in {"attacking", "front-court"}
                else 0.48
            )
            probability = 0.13 * style_factor * (1.0 if own_control == 2 else 0.58)
            if decision_roll < probability:
                direction = 1
                reason = RallyEffortChangeReason.PRESS_CONTROL_ADVANTAGE

        if reason is None:
            tactical_probability = calibration.tactical_effort_change_probability * (
                0.72 + participant.player.mental / 99.0 * 0.56
            )
            if decision_roll < tactical_probability:
                prefer_up = pressure > 0 or (
                    gameplan.axes.risk >= 0.58
                    if gameplan is not None
                    else participant.player.play_style in {"attacking", "front-court"}
                )
                if perceived_reserve < 0.48:
                    prefer_up = False
                direction = 1 if prefer_up else -1
                if 0 <= level_index + direction < len(cls.EFFORT_LEVELS):
                    reason = RallyEffortChangeReason.TACTICAL_VARIATION

        if reason is None or direction == 0:
            return current_level, None
        next_level = cls.EFFORT_LEVELS[level_index + direction]
        return next_level, RallyEffortChange(
            player_id=participant.player.player_id,
            from_level=current_level,
            to_level=next_level,
            reason=reason,
        )

    @staticmethod
    def _control_transition_weight(
        distance: int,
        calibration: RallyCalibrationProfile,
    ) -> float:
        if distance == 0:
            return calibration.stay_transition_weight
        if distance == 1:
            return calibration.local_transition_weight
        if distance == 4:
            return calibration.direct_reversal_weight
        return calibration.significant_break_weight / ((distance - 1) ** 2)

    @classmethod
    def _next_control_state(
        cls,
        *,
        current_state: RallyControlState,
        base_probability_player_a: float,
        intensity_a: float,
        intensity_b: float,
        calibration: RallyCalibrationProfile,
        roll: float,
        gameplan_control_drive: float = 0.0,
    ) -> RallyControlState:
        current_value = cls.CONTROL_VALUE[current_state]
        base_drive = cls._probability_logit(base_probability_player_a) / 3.5
        effort_drive = (intensity_a - intensity_b) * 1.15
        direction_drive = cls._clamp(
            base_drive + effort_drive + gameplan_control_drive * 2.25,
            -1.5,
            1.5,
        )
        dir_log_w = calibration.transition_direction_log_weight
        weights = [0.0, 0.0, 0.0, 0.0, 0.0]
        total = 0.0
        for idx, candidate_value in enumerate((-2, -1, 0, 1, 2)):
            weight = cls._control_transition_weight(
                abs(candidate_value - current_value), calibration
            )
            weight *= exp(candidate_value * direction_drive * dir_log_w)
            if candidate_value == current_value:
                weight *= 1.0 + abs(current_value) * 0.12
            weights[idx] = weight
            total += weight
        return cls._sample_control_state(roll, total, weights)

    @classmethod
    def _sample_control_state(
        cls, roll: float, total: float, weights: list[float]
    ) -> RallyControlState:
        roll *= total
        cumulative = 0.0
        for candidate_value, weight in zip((-2, -1, 0, 1, 2), weights, strict=True):
            cumulative += weight
            if roll < cumulative:
                return cls.CONTROL_STATE[candidate_value]
        return cls.CONTROL_STATE[2]

    @staticmethod
    def _rally_phase_pace(
        *,
        participants: tuple[MatchParticipantContext, MatchParticipantContext],
        intensities: tuple[float, float],
        roll: float,
        gameplan_context: RallyGameplanContext | None = None,
    ) -> RallyPhasePace:
        if gameplan_context is not None:
            plan_or_style_signal = gameplan_context.shared_pace_signal
        else:
            style_pace = MatchEngine.STYLE_PACE
            plan_or_style_signal = (
                style_pace.get(participants[0].player.play_style, 0.0)
                + style_pace.get(participants[1].player.play_style, 0.0)
            ) / 2.0
        signal = (
            (intensities[0] + intensities[1]) / 2.0
            - 1.0
            + plan_or_style_signal
            + _uniform(roll, -0.15, 0.15)
        )
        if signal > 0.08:
            return RallyPhasePace.FAST
        if signal < -0.07:
            return RallyPhasePace.PATIENT
        return RallyPhasePace.BALANCED

    @staticmethod
    def _segment_shot_count(
        *,
        pace: RallyPhasePace,
        calibration: RallyCalibrationProfile,
        roll: float,
    ) -> int:
        if pace == RallyPhasePace.FAST:
            thresholds = calibration.fast_segment_shot_cdf
        elif pace == RallyPhasePace.BALANCED:
            thresholds = calibration.balanced_segment_shot_cdf
        else:
            thresholds = calibration.patient_segment_shot_cdf
        for shots, threshold in enumerate(thresholds, start=1):
            if roll < threshold:
                return shots
        return 5

    @staticmethod
    def _segment_elapsed_seconds(
        *,
        pace: RallyPhasePace,
        estimated_shot_count: int,
        calibration: RallyCalibrationProfile,
        roll: float,
    ) -> float:
        if pace == RallyPhasePace.FAST:
            lower, upper = calibration.fast_seconds_per_shot_range
        elif pace == RallyPhasePace.BALANCED:
            lower, upper = calibration.balanced_seconds_per_shot_range
        else:
            lower, upper = calibration.patient_seconds_per_shot_range
        seconds_per_shot = _uniform(roll, lower, upper)
        return round_places(0.16 + estimated_shot_count * seconds_per_shot, 3)

    @classmethod
    def _segment_closure_probability(
        cls,
        *,
        segment_index: int,
        control_state: RallyControlState,
        pace: RallyPhasePace,
        mean_intensity: float,
        calibration: RallyCalibrationProfile,
        gameplan_closure_adjustment: float = 0.0,
    ) -> float:
        if segment_index == calibration.maximum_control_segments:
            return 1.0
        probability = (
            calibration.base_segment_closure_probability
            + (segment_index - 1) * calibration.early_closure_growth_per_segment
            + max(0, segment_index - calibration.late_closure_starts_after_segment)
            * calibration.late_closure_growth_per_segment
            + abs(cls.CONTROL_VALUE[control_state]) * 0.01
            - (0.008 if pace == RallyPhasePace.PATIENT else 0.0)
            + (mean_intensity - 1.0) * 0.035
            + gameplan_closure_adjustment
        )
        return round_places(cls._clamp(probability, 0.035, 0.96), 8)

    @classmethod
    def _terminal_control_probability(
        cls,
        *,
        base_probability_player_a: float,
        final_state: RallyControlState,
        mean_control_value: float,
        calibration: RallyCalibrationProfile,
    ) -> float:
        base_logit = cls._probability_logit(base_probability_player_a)
        terminal_logit = (
            base_logit
            + cls.CONTROL_VALUE[final_state] * calibration.final_control_logit_weight
            + mean_control_value * calibration.mean_control_logit_weight
        )
        return round_places(cls._clamp(1.0 / (1.0 + exp(-terminal_logit)), 0.02, 0.98), 8)

    @classmethod
    def _control_terminal_detail(
        cls,
        *,
        final_state: RallyControlState,
        winner_player_id: str,
        player_a_id: str,
        rng: DeterministicRng,
    ) -> tuple[RallyTerminalTrigger, RallyAnalyticalAttribution]:
        winner_control = cls.CONTROL_VALUE[final_state]
        if winner_player_id != player_a_id:
            winner_control *= -1
        roll = rng.random()
        if winner_control >= 1 and roll < 0.30:
            return (
                RallyTerminalTrigger.GOOD_RETURN_UNANSWERED,
                RallyAnalyticalAttribution.CLEAN_WINNER,
            )
        trigger = rng.choice(cls.TERMINAL_ERROR_TRIGGERS)
        forced_probability = 0.70 if winner_control >= 1 else 0.48
        attribution = (
            RallyAnalyticalAttribution.FORCED_ERROR
            if rng.random() < forced_probability
            else RallyAnalyticalAttribution.UNFORCED_ERROR
        )
        return trigger, attribution

    @classmethod
    def _control_pressure_factor(
        cls,
        *,
        state_value: float,
        player_index: int,
        calibration: RallyCalibrationProfile,
    ) -> float:
        own_control = state_value if player_index == 0 else -state_value
        if own_control < 0.0:
            factor = 1.0 + (-own_control) * calibration.pressure_workload_per_control_step
            return cls._clamp(factor, 0.5, 1.5)
        if own_control > 0.0:
            factor = 1.0 - own_control * calibration.controlled_workload_relief_per_step
            return cls._clamp(factor, 0.5, 1.5)
        return 1.0

    @staticmethod
    def _stamina_reserve(state: PlayerStaminaState) -> float:
        explosive = 0.0
        rally = 0.0
        match = 0.0
        for bar in state.bars:
            dim = bar.dimension
            if dim is StaminaDimension.EXPLOSIVE:
                explosive = bar.current / bar.capacity
            elif dim is StaminaDimension.RALLY:
                rally = bar.current / bar.capacity
            else:
                match = bar.current / bar.capacity
        return explosive * 0.45 + rally * 0.35 + match * 0.20

    @classmethod
    def _probability_logit(cls, probability: float) -> float:
        safe_probability = cls._clamp(probability, 0.00000001, 0.99999999)
        return log(safe_probability / (1.0 - safe_probability))

    @classmethod
    def _executed_effort_intensity(
        cls,
        *,
        level: RallyEffortLevel,
        actual_reserve: float,
        physical: int,
    ) -> float:
        requested = cls.EFFORT_REQUESTED_INTENSITY[level]
        physical_execution = cls._clamp(
            0.45 + actual_reserve * 0.40 + physical / 99.0 * 0.15,
            0.45,
            1.0,
        )
        executed = (
            1.0 + (requested - 1.0) * physical_execution
            if requested > 1.0
            else requested
        )
        return round_places(executed, 8)

    @staticmethod
    def _complete_control_workloads(
        *,
        efforts: tuple[PlayerRallyEffort, PlayerRallyEffort],
        opening_workloads: tuple[float, float],
        segments: tuple[RallyControlSegment, ...],
        terminal_workloads: tuple[float, float],
        pressure_samples: list[list[tuple[float, float]]],
    ) -> tuple[
        tuple[PlayerRallyControlWorkload, PlayerRallyControlWorkload],
        tuple[PlayerRallyEffort, PlayerRallyEffort],
    ]:
        control_workloads: list[PlayerRallyControlWorkload] = []
        completed_efforts: list[PlayerRallyEffort] = []
        for player_index, effort in enumerate(efforts):
            segment_workload = round_places(
                sum(
                    segment.player_workloads[player_index].workload_units
                    for segment in segments
                ),
                4,
            )
            samples = pressure_samples[player_index]
            sample_weight = 0.0
            weighted_pressure = 0.0
            for pressure, weight in samples:
                sample_weight += weight
                weighted_pressure += pressure * weight
            mean_pressure = weighted_pressure / sample_weight if sample_weight else 1.0
            total_workload = round_places(
                opening_workloads[player_index]
                + segment_workload
                + terminal_workloads[player_index],
                4,
            )
            mean_pressure_rounded = round_places(mean_pressure, 8)
            control_workloads.append(
                PlayerRallyControlWorkload(
                    player_id=effort.player_id,
                    opening_workload_units=opening_workloads[player_index],
                    segment_workload_units=segment_workload,
                    terminal_workload_units=terminal_workloads[player_index],
                    mean_control_pressure_factor=mean_pressure_rounded,
                    total_workload_units=total_workload,
                )
            )
            completed_efforts.append(
                effort.model_copy(
                    update={
                        "pressure_workload_factor": mean_pressure_rounded,
                        "workload_units": total_workload,
                    }
                )
            )
        return tuple(control_workloads), tuple(completed_efforts)

    def _game_probability(
        self,
        *,
        adjusted_a: float,
        adjusted_b: float,
        context: MatchContext,
        games_a: int,
        games_b: int,
        stamina: EffectiveMatchStaminaSnapshot,
        stamina_states: tuple[PlayerStaminaState, PlayerStaminaState],
        efforts: tuple[PlayerRallyEffort, PlayerRallyEffort] | None = None,
    ) -> tuple[float, RallyStaminaOutcomeContext]:
        strength_delta = adjusted_a - adjusted_b
        base_probability = 1.0 / (1.0 + exp(-(strength_delta * 5.1)))
        impact_a = self._stamina_impact(
            stamina_states[0], enabled=stamina.outcome_effect_applied
        )
        impact_b = self._stamina_impact(
            stamina_states[1], enabled=stamina.outcome_effect_applied
        )
        adjusted_probability = 1.0 / (
            1.0
            + exp(
                -(
                    (
                        strength_delta
                        - impact_a.strength_penalty
                        + impact_b.strength_penalty
                    )
                    * 5.1
                )
            )
        )

        close_phase = (
            games_a >= context.games_to - 2 and games_b >= context.games_to - 2
        )
        if close_phase:
            clutch_a = context.player_a.player.clutch / 99.0
            clutch_b = context.player_b.player.clutch / 99.0
            mental_a = context.player_a.player.mental / 99.0
            mental_b = context.player_b.player.mental / 99.0
            pressure_shift = ((clutch_a + mental_a) - (clutch_b + mental_b)) * 0.18
            base_probability += pressure_shift
            adjusted_probability += pressure_shift

        consistency_delta = (
            context.player_a.player.consistency - context.player_b.player.consistency
        ) / 99.0
        base_probability += consistency_delta * 0.06
        adjusted_probability += consistency_delta * 0.06

        base_probability = round_places(self._clamp(base_probability, 0.05, 0.95), 8)
        adjusted_probability = round_places(self._clamp(adjusted_probability, 0.05, 0.95), 8)
        stamina_outcome = RallyStaminaOutcomeContext(
            base_probability_player_a=base_probability,
            adjusted_probability_player_a=adjusted_probability,
            player_impacts=(impact_a, impact_b),
        )
        if efforts is not None:
            adjusted_probability = round_places(
                self._clamp(
                    adjusted_probability
                    + efforts[0].outcome_strength_adjustment
                    - efforts[1].outcome_strength_adjustment,
                    0.05,
                    0.95,
                ),
                8,
            )
        return adjusted_probability, stamina_outcome

    @staticmethod
    def _stamina_impact(
        state: PlayerStaminaState, *, enabled: bool
    ) -> PlayerRallyStaminaImpact:
        fills = {
            bar.dimension: round_places(bar.current / bar.capacity, 8) for bar in state.bars
        }
        nonlinear = {
            dimension: _power(1.0 - fills[dimension], 2.2) for dimension in StaminaDimension
        }
        weighted_deficit = (
            nonlinear[StaminaDimension.EXPLOSIVE] * 0.45
            + nonlinear[StaminaDimension.RALLY] * 0.35
            + nonlinear[StaminaDimension.MATCH] * 0.20
        )
        weighted_deficit = round_places(weighted_deficit, 8)
        penalty = 0.18 * weighted_deficit if enabled else 0.0
        return PlayerRallyStaminaImpact(
            player_id=state.player_id,
            explosive_fill_ratio=fills[StaminaDimension.EXPLOSIVE],
            rally_fill_ratio=fills[StaminaDimension.RALLY],
            match_fill_ratio=fills[StaminaDimension.MATCH],
            weighted_nonlinear_deficit=weighted_deficit,
            strength_penalty=round_places(penalty, 8),
        )

    @staticmethod
    def _rally_detail(
        *,
        rng: DeterministicRng,
        server_player_id: str,
        winner_player_id: str,
    ) -> tuple[
        RallyTerminalTrigger,
        RallyAnalyticalAttribution,
        int,
        int,
        float,
    ]:
        """Create correlated compact detail without changing the scoring RNG stream."""

        roll = rng.random()
        if server_player_id != winner_player_id and roll < 0.035:
            trigger = RallyTerminalTrigger.SERVE_FAULT
            attribution = RallyAnalyticalAttribution.UNFORCED_ERROR
            segments = 0
            shots = 1
        elif roll < 0.32:
            trigger = RallyTerminalTrigger.GOOD_RETURN_UNANSWERED
            attribution = RallyAnalyticalAttribution.CLEAN_WINNER
            segments = rng.randint(0, 8)
            shots = max(1, 2 + segments * 2 + rng.randint(-1, 2))
        else:
            trigger = rng.choice(
                [
                    RallyTerminalTrigger.RETURN_DOWN,
                    RallyTerminalTrigger.RETURN_OUT,
                    RallyTerminalTrigger.RETURN_NOT_UP,
                ]
            )
            attribution = (
                RallyAnalyticalAttribution.FORCED_ERROR
                if rng.random() < 0.62
                else RallyAnalyticalAttribution.UNFORCED_ERROR
            )
            segments = rng.randint(0, 24)
            shots = max(1, 2 + segments * 2 + rng.randint(-1, 3))
        elapsed = round_places(max(0.5, 0.7 + shots * 0.72 + segments * 0.18), 3)
        return trigger, attribution, segments, shots, elapsed

    @staticmethod
    def _default_log_anchor(context: MatchContext) -> str:
        encoded = json.dumps(
            context.model_dump(mode="json"),
            sort_keys=True,
            separators=(",", ":"),
            ensure_ascii=False,
        ).encode("utf-8")
        return hashlib.sha256(encoded).hexdigest()

    @staticmethod
    def _retirement_if_triggered(
        context: MatchContext, set_number: int, match_rng: DeterministicRng
    ) -> str | None:
        rule = context.retirement_rule
        if not rule.enabled or rule.retired_player_id is None:
            return None
        if rule.trigger == RetirementTrigger.EXPLICIT_SET_START:
            if rule.set_number == set_number:
                return rule.retired_player_id
            return None

        if rule.set_number is not None and set_number < rule.set_number:
            return None
        return rule.retired_player_id if match_rng.random() < rule.probability else None
