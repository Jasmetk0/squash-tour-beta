"""The per-segment sporting formulas of one hidden-control rally.

A rally plays up to 24 control segments and each one needs the same calibration,
player and gameplan numbers. ``RallySegmentModel`` reads them once per match and
keeps every partial result that depends only on them. The remaining arithmetic runs
in the original order on the original operands, so each value keeps its last bit.

Control is an integer from player A's side, ``2`` for strong control by A down to
``-2`` for strong control by B. Effort levels are positions in ``EFFORT_LEVELS``.
"""

from __future__ import annotations

from beta_engine.core.sport_arithmetic import exp, round_places
from beta_engine.domain.matches.control import RallyCalibrationProfile
from beta_engine.domain.matches.rallies import (
    RallyControlState,
    RallyControlTransitionKind,
    RallyEffortChangeReason,
    RallyEffortLevel,
    RallyPhasePace,
)

EFFORT_LEVELS: tuple[RallyEffortLevel, ...] = tuple(RallyEffortLevel)
REQUESTED_INTENSITY: tuple[float, ...] = (0.78, 1.00, 1.16, 1.32)
CONTROL_VALUES: tuple[int, ...] = (-2, -1, 0, 1, 2)
# Indexed by the control value itself, so -1 and -2 address the last two entries.
CONTROL_STATES: tuple[RallyControlState, ...] = (
    RallyControlState.NEUTRAL,
    RallyControlState.SLIGHT_CONTROL_A,
    RallyControlState.STRONG_CONTROL_A,
    RallyControlState.STRONG_CONTROL_B,
    RallyControlState.SLIGHT_CONTROL_B,
)
TRANSITION_KINDS: tuple[RallyControlTransitionKind, ...] = (
    RallyControlTransitionKind.STAY,
    RallyControlTransitionKind.LOCAL_SHIFT,
    RallyControlTransitionKind.SIGNIFICANT_BREAK,
    RallyControlTransitionKind.SIGNIFICANT_BREAK,
    RallyControlTransitionKind.DIRECT_REVERSAL,
)
ATTACKING_STYLES = frozenset({"attacking", "front-court"})
_PACE_LOW, _PACE_SPAN = -0.15, 0.15 - -0.15


def _bounded(value: float, low: float, high: float) -> float:
    return low if value <= low else min(high, value)


def transition_weight(distance: int, calibration: RallyCalibrationProfile) -> float:
    if distance == 0:
        return calibration.stay_transition_weight
    if distance == 1:
        return calibration.local_transition_weight
    if distance == 4:
        return calibration.direct_reversal_weight
    return calibration.significant_break_weight / ((distance - 1) ** 2)


def pressure_factor(
    state_value: float, player_index: int, calibration: RallyCalibrationProfile
) -> float:
    own_control = state_value if player_index == 0 else -state_value
    if own_control < 0.0:
        factor = 1.0 + (-own_control) * calibration.pressure_workload_per_control_step
    elif own_control > 0.0:
        factor = 1.0 - own_control * calibration.controlled_workload_relief_per_step
    else:
        return 1.0
    return _bounded(factor, 0.5, 1.5)


class RallySegmentModel:
    """Formulas of one calibration, for two players once ``players`` are given."""

    __slots__ = (
        "_closure_base",
        "_direction_weight",
        "_drawn",
        "_low_reserve",
        "_maximum",
        "_physical",
        "_strong_pressure",
        "_styles",
        "_tactical",
        "_transition",
        "pace_rules",
        "pressure",
    )

    def __init__(
        self, calibration: RallyCalibrationProfile, players: tuple = ()
    ) -> None:
        c = calibration
        self._maximum = c.maximum_control_segments
        self._closure_base = tuple(
            c.base_segment_closure_probability
            + (index - 1) * c.early_closure_growth_per_segment
            + max(0, index - c.late_closure_starts_after_segment)
            * c.late_closure_growth_per_segment
            for index in range(self._maximum + 1)
        )
        self._transition = {
            current: tuple(
                transition_weight(abs(x - current), c) for x in CONTROL_VALUES
            )
            for current in CONTROL_VALUES
        }
        self._direction_weight = c.transition_direction_log_weight
        self._drawn: dict[tuple[int, float], tuple[float, tuple[float, ...]]] = {}
        self._low_reserve = (
            c.low_reserve_effort_change_probability * 1.0,
            c.low_reserve_effort_change_probability * 0.68,
        )
        self._strong_pressure = (
            c.strong_pressure_effort_change_probability * 0.52,
            c.strong_pressure_effort_change_probability * 1.0,
        )
        # ``pressure[2 * control + 4]`` holds both players' unrounded and rounded
        # factors, also for the half steps between two control states.
        self.pressure = tuple(
            tuple(
                (factor, round_places(factor, 8))
                for factor in (pressure_factor(half / 2.0, side, c) for side in (0, 1))
            )
            for half in range(-4, 5)
        )
        self.pace_rules = {
            pace: (thresholds, low, high - low)
            for pace, thresholds, (low, high) in (
                (
                    RallyPhasePace.FAST,
                    c.fast_segment_shot_cdf,
                    c.fast_seconds_per_shot_range,
                ),
                (
                    RallyPhasePace.BALANCED,
                    c.balanced_segment_shot_cdf,
                    c.balanced_seconds_per_shot_range,
                ),
                (
                    RallyPhasePace.PATIENT,
                    c.patient_segment_shot_cdf,
                    c.patient_seconds_per_shot_range,
                ),
            )
        }
        self._physical = tuple(player.physical / 99.0 * 0.15 for player in players)
        self._styles = tuple(
            player.play_style in ATTACKING_STYLES for player in players
        )
        self._tactical = tuple(
            c.tactical_effort_change_probability * (0.72 + player.mental / 99.0 * 0.56)
            for player in players
        )

    def effort_change(
        self,
        side: int,
        control: int,
        level: int,
        reserve: float,
        roll: float,
        risk: float | None,
    ) -> tuple[int, RallyEffortChangeReason] | None:
        """The direction and reason of an effort change before this segment."""

        own = control if side == 0 else -control
        if reserve < 0.40 and level > 0:
            if roll < self._low_reserve[reserve >= 0.25]:
                return -1, RallyEffortChangeReason.CONSERVE_LOW_RESERVE
        elif own < 0 and level < 3:
            if roll < self._strong_pressure[own == -2]:
                return 1, RallyEffortChangeReason.RESPOND_TO_PRESSURE
        elif own > 0 and level < 3:
            style = (
                0.55 + risk * 0.70
                if risk is not None
                else 1.0
                if self._styles[side]
                else 0.48
            )
            if roll < 0.13 * style * (1.0 if own == 2 else 0.58):
                return 1, RallyEffortChangeReason.PRESS_CONTROL_ADVANTAGE
        if roll < self._tactical[side]:
            eager = risk >= 0.58 if risk is not None else self._styles[side]
            step = 1 if reserve >= 0.48 and (own < 0 or eager) else -1
            if 0 <= level + step < 4:
                return step, RallyEffortChangeReason.TACTICAL_VARIATION
        return None

    def intensity(self, side: int, level: int, reserve: float) -> float:
        requested = REQUESTED_INTENSITY[level]
        if requested <= 1.0:
            return requested
        execution = _bounded(0.45 + reserve * 0.40 + self._physical[side], 0.45, 1.0)
        return round_places(1.0 + (requested - 1.0) * execution, 8)

    def next_control(self, control: int, drive: float, roll: float) -> int:
        drive = _bounded(drive, -1.5, 1.5)
        known = self._drawn.get((control, drive))
        if known is None:
            weights = []
            total = 0.0
            for target, weight in zip(
                CONTROL_VALUES, self._transition[control], strict=True
            ):
                weight *= exp(target * drive * self._direction_weight)
                if target == control:
                    weight *= 1.0 + abs(control) * 0.12
                weights.append(weight)
                total += weight
            known = self._drawn[control, drive] = (total, tuple(weights))
        total, weights = known
        roll *= total
        cumulative = 0.0
        for target, weight in zip(CONTROL_VALUES, weights, strict=True):
            cumulative += weight
            if roll < cumulative:
                return target
        return 2

    @staticmethod
    def pace(intensity_sum: float, preference: float, roll: float) -> RallyPhasePace:
        signal = (
            intensity_sum / 2.0 - 1.0 + preference + (_PACE_LOW + _PACE_SPAN * roll)
        )
        if signal > 0.08:
            return RallyPhasePace.FAST
        if signal < -0.07:
            return RallyPhasePace.PATIENT
        return RallyPhasePace.BALANCED

    def closure_probability(
        self,
        index: int,
        control: int,
        pace: RallyPhasePace,
        mean_intensity: float,
        adjustment: float,
    ) -> float:
        if index == self._maximum:
            return 1.0
        probability = (
            self._closure_base[index]
            + abs(control) * 0.01
            - (0.008 if pace is RallyPhasePace.PATIENT else 0.0)
            + (mean_intensity - 1.0) * 0.035
            + adjustment
        )
        return round_places(_bounded(probability, 0.035, 0.96), 8)
