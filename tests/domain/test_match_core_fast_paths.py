"""The short paths of the match core against their plain definitions."""

from __future__ import annotations

import json
import random
from enum import Enum
from types import SimpleNamespace

import pytest
from pydantic import BaseModel, Field, field_serializer

from beta_engine.core import DeterministicRng, numerics_v3, sport_arithmetic
from beta_engine.domain.matches import MatchEngine
from beta_engine.domain.matches.canonical_text import model_text
from beta_engine.domain.matches.control import RallyCalibrationProfile
from beta_engine.domain.matches.rallies import RallyEffortChangeReason as Reason
from beta_engine.domain.matches.rallies import RallyPhasePace
from beta_engine.domain.matches.rally_segments import CONTROL_VALUES, RallySegmentModel
from beta_engine.domain.matches.stamina import (
    EffectiveMatchStaminaSnapshot,
    MatchStaminaLog,
    PlayerStaminaState,
    StaminaAdvanceMemo,
    StaminaTransitionCause,
)
from scripts import benchmark_match_engine as bench

CALIBRATION = RallyCalibrationProfile()


def ordinary(value, exclude=()):
    return json.dumps(
        value.model_dump(mode="json", exclude=set(exclude)),
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    )


class Colour(str, Enum):
    RED = "RED"


class Inner(BaseModel):
    name: str
    size: float


class Outer(BaseModel):
    text: str
    number: float = 1.0
    count: int = 1
    flag: bool = True
    colour: Colour | None = None
    inner: Inner | None = None
    many: tuple[Inner, ...] = ()
    pair: tuple[float, float] = (0.0, 1.0)
    anything: tuple[dict[str, object], ...] = ()


# --- canonical text -----------------------------------------------------------------


@pytest.fixture(scope="module")
def played():
    a = bench._player("CORE-Á", 86, style="attacking", archetype="explosive shotmaker")
    b = bench._player('CORE-"B"\\', 84, style="retrieving", archetype="durable grinder")
    context = bench.context_for("core-text", a, b, 5)
    return context, MatchEngine(DeterministicRng(77)).simulate(context)


def test_every_event_text_is_the_ordinary_encoding(played):
    _, result = played
    events = (
        *((x, ("event_hash", "event_hash_algorithm")) for x in result.rally_log.events),
        *(
            (x, ("event_hash", "event_hash_algorithm"))
            for x in result.timeline_log.events
        ),
        *(
            (x, ("transition_hash", "transition_hash_algorithm"))
            for x in result.stamina_log.transitions
        ),
    )
    assert len(events) > 100
    for event, excluded in events:
        assert model_text(event, excluded) == ordinary(event, excluded)


@pytest.mark.parametrize(
    "changes",
    [
        {"text": 'quote " slash \\ line \n tab \t nul \x00 del \x7f'},
        {"text": "Příliš žluťoučký \u2028 \U0001f3be '''{x}'''"},
        {"number": -0.0, "pair": (1e-7, 1e22)},
        {"number": 5e-324, "count": -(10**30), "flag": False},
        {"colour": Colour.RED, "inner": Inner(name="i", size=0.1)},
        {"many": (Inner(name="a", size=1.0), Inner(name="b", size=2.5))},
    ],
)
def test_declared_values_have_the_ordinary_text(changes):
    value = Outer(**{"text": "t", **changes})
    assert model_text(value) == ordinary(value)
    assert model_text(value, ("text",)) == ordinary(value, ("text",))


@pytest.mark.parametrize(
    "changes",
    [
        {"number": float("nan")},
        {"number": float("inf")},
        {"pair": (0.0, float("-inf"))},
        {"number": 1},
        {"count": True},
        {"count": 1.0},
        {"flag": 1},
        {"text": Colour.RED},
        {"colour": "RED"},
        {"many": [Inner(name="a", size=1.0)]},
        {"pair": (0.0,)},
        {"inner": {"name": "i", "size": 1.0}},
        {"inner": Outer(text="other class")},
        {"anything": ({"free": 1},)},
        {"undeclared": 1},
    ],
)
def test_undeclared_values_are_left_to_the_ordinary_encoder(changes):
    value = Outer(text="t")
    value.__dict__.update(changes)
    assert model_text(value) is None


def test_missing_members_and_special_classes_are_left_to_the_ordinary_encoder():
    value = Outer(text="t")
    del value.__dict__["count"]
    assert model_text(value) is None

    class Alias(BaseModel):
        name: str = Field(default="n", serialization_alias="other")

    class Hidden(BaseModel):
        name: str = Field(default="n", exclude=True)

    class Custom(BaseModel):
        name: str = "n"

        @field_serializer("name")
        def shout(self, value):
            return value.upper()

    class Holder(BaseModel):
        item: Custom = Custom()

    for special in (Alias(), Hidden(), Custom(), Holder()):
        assert model_text(special) is None


def test_text_follows_a_changed_value():
    value = Outer(text="t", inner=Inner(name="i", size=1.0))
    before = model_text(value)
    value.inner.size = 2.0
    assert model_text(value) == ordinary(value) != before


# --- one control segment ------------------------------------------------------------


def plain_effort_change(player, side, control, level, reserve, roll, risk):
    """The decision written out as the sporting rule describes it."""

    c, own = CALIBRATION, control if side == 0 else -control
    front = player.play_style in {"attacking", "front-court"}
    if reserve < 0.40 and level > 0:
        chance = c.low_reserve_effort_change_probability * (
            1.0 if reserve < 0.25 else 0.68
        )
        if roll < chance:
            return -1, Reason.CONSERVE_LOW_RESERVE
    elif own < 0 and level < 3:
        chance = c.strong_pressure_effort_change_probability * (
            1.0 if own == -2 else 0.52
        )
        if roll < chance:
            return 1, Reason.RESPOND_TO_PRESSURE
    elif own > 0 and level < 3:
        style = 0.55 + risk * 0.70 if risk is not None else 1.0 if front else 0.48
        if roll < 0.13 * style * (1.0 if own == 2 else 0.58):
            return 1, Reason.PRESS_CONTROL_ADVANTAGE
    if roll < c.tactical_effort_change_probability * (
        0.72 + player.mental / 99.0 * 0.56
    ):
        up = own < 0 or (risk >= 0.58 if risk is not None else front)
        step = 1 if up and reserve >= 0.48 else -1
        if 0 <= level + step < 4:
            return step, Reason.TACTICAL_VARIATION
    return None


def test_effort_changes_follow_the_written_rule():
    random_ = random.Random(5)
    players = tuple(
        SimpleNamespace(play_style=style, mental=mental, physical=80)
        for style, mental in (("attacking", 91), ("retrieving", 63))
    )
    model = RallySegmentModel(CALIBRATION, players)
    seen = set()
    for _ in range(20_000):
        side, control = random_.randrange(2), random_.choice(CONTROL_VALUES)
        level = random_.randrange(4)
        reserve = random_.choice((random_.random(), 0.25, 0.40, 0.48))
        roll = random_.random() * random_.choice((1.0, 0.1))
        risk = random_.choice((None, random_.random(), 0.58))
        expected = plain_effort_change(
            players[side], side, control, level, reserve, roll, risk
        )
        assert (
            model.effort_change(side, control, level, reserve, roll, risk) == expected
        )
        seen.add(expected)
    assert len(seen) == 6  # every reason, and tactical variation both ways, and None


@pytest.mark.parametrize("portable", [False, True])
def test_control_transitions_and_closure_follow_the_written_formula(portable):
    c, random_ = CALIBRATION, random.Random(6)
    stream = SimpleNamespace(numerics=numerics_v3.VERSION) if portable else None
    weights_by_distance = (
        c.stay_transition_weight,
        c.local_transition_weight,
        c.significant_break_weight,
        c.significant_break_weight / 4,
        c.direct_reversal_weight,
    )
    with sport_arithmetic.selected(stream):
        model = RallySegmentModel(c)
        for _ in range(1_500):
            control = random_.choice(CONTROL_VALUES)
            drive = random_.choice((random_.uniform(-2, 2), 0.0, -0.0, 1.5, -9.0))
            roll = random_.random()
            bounded = max(-1.5, min(1.5, drive))
            weights, total = [], 0.0
            for target in CONTROL_VALUES:
                weight = weights_by_distance[abs(target - control)]
                weight *= sport_arithmetic.exp(
                    target * bounded * c.transition_direction_log_weight
                )
                if target == control:
                    weight *= 1.0 + abs(control) * 0.12
                weights.append(weight)
                total += weight
            left, expected = 0.0, 2
            for target, weight in zip(CONTROL_VALUES, weights, strict=True):
                left += weight
                if roll * total < left:
                    expected = target
                    break
            # Asked twice: the second answer comes from the kept weights.
            assert model.next_control(control, drive, roll) == expected
            assert model.next_control(control, drive, roll) == expected

            index = random_.randint(1, c.maximum_control_segments)
            pace = random_.choice(tuple(RallyPhasePace))
            intensity, plan = (
                random_.uniform(0.7, 1.4),
                random_.uniform(-0.1, 0.1),
            )
            chance = (
                c.base_segment_closure_probability
                + (index - 1) * c.early_closure_growth_per_segment
                + max(0, index - c.late_closure_starts_after_segment)
                * c.late_closure_growth_per_segment
                + abs(control) * 0.01
                - (0.008 if pace == RallyPhasePace.PATIENT else 0.0)
                + (intensity - 1.0) * 0.035
                + plan
            )
            assert model.closure_probability(index, control, pace, intensity, plan) == (
                1.0
                if index == c.maximum_control_segments
                else round(max(0.035, min(0.96, chance)), 8)
            )


# --- stamina ------------------------------------------------------------------------


def test_bars_kept_in_another_order_give_the_same_reserves(played):
    context, _ = played
    effective = EffectiveMatchStaminaSnapshot.create(context=context)
    ids = tuple(profile.player_id for profile in effective.player_profiles)
    states = MatchStaminaLog.create_initial_states(effective=effective, player_ids=ids)
    turned = tuple(
        PlayerStaminaState(player_id=state.player_id, bars=state.bars[::-1])
        for state in states
    )
    for cause, workload in (
        (StaminaTransitionCause.RALLY_WORKLOAD, 3.7),
        (StaminaTransitionCause.BETWEEN_RALLY_RECOVERY, 0.0),
    ):
        given = {
            "effective": effective,
            "cause": cause,
            "elapsed_seconds": 9.3,
            "workload_units": workload,
        }
        deltas, states = MatchStaminaLog.advance_states(states=states, **given)
        same, turned = MatchStaminaLog.advance_states(states=turned, **given)
        assert same == deltas
        assert [state.bars[::-1] for state in turned] == [s.bars for s in states]


def test_the_live_record_answers_only_for_exactly_the_same_inputs(played):
    context, _ = played
    effective = EffectiveMatchStaminaSnapshot.create(context=context)
    ids = tuple(profile.player_id for profile in effective.player_profiles)
    states = MatchStaminaLog.create_initial_states(effective=effective, player_ids=ids)
    memo = StaminaAdvanceMemo(effective=effective, initial_states=states)
    given = {
        "states": states,
        "cause": StaminaTransitionCause.RALLY_WORKLOAD,
        "elapsed_seconds": 2.0,
        "workload_units": 0.0,
        "player_workload_units": {ids[0]: 1.0, ids[1]: 0.0},
    }
    live = memo.advance(**given)
    assert memo.recorded(effective=effective, **given) == live
    equal = {**given, "elapsed_seconds": float("2.00")}
    assert memo.recorded(effective=effective, **equal) == live
    for other in (
        {"states": tuple(states[:])[::-1]},
        {"cause": StaminaTransitionCause.GAME_BREAK_RECOVERY},
        {"elapsed_seconds": 2},
        {"workload_units": -0.0},
        {"player_workload_units": None},
        {"player_workload_units": {ids[0]: 1.0}},
        {"player_workload_units": {ids[0]: 1.0, ids[1]: -0.0}},
        {"player_workload_units": {ids[0]: 1, ids[1]: 0.0}},
    ):
        assert memo.recorded(effective=effective, **{**given, **other}) is None


# --- what one match keeps -----------------------------------------------------------


def test_kept_match_values_equal_fresh_ones(played, monkeypatch):
    context, _ = played

    def play():
        return MatchEngine(DeterministicRng(991)).simulate(context).model_dump_json()

    kept = play()
    terms, verdict, restart = (
        MatchEngine._gameplan_pair_terms,
        MatchEngine._resolve_rally_situation,
        MatchEngine._sample_restart_intent,
    )
    monkeypatch.setattr(
        MatchEngine,
        "_gameplan_pair_terms",
        classmethod(
            lambda cls, effective, plan, other, known: terms(
                effective, plan, other, None
            )
        ),
    )
    monkeypatch.setattr(
        MatchEngine,
        "_resolve_rally_situation",
        classmethod(lambda cls, **values: verdict(**{**values, "ordinary": None})),
    )
    monkeypatch.setattr(
        MatchEngine,
        "_sample_restart_intent",
        staticmethod(lambda **values: restart(**{**values, "known": None})),
    )
    assert play() == kept
