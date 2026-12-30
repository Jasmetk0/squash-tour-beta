"""The short paths of the match core against their plain definitions."""

from __future__ import annotations

import hashlib
import json
import random
from enum import Enum
from types import SimpleNamespace
from typing import Annotated

import pytest
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    PlainSerializer,
    RootModel,
    ValidationError,
    create_model,
    field_serializer,
)
from pydantic_core import core_schema

from beta_engine.core import DeterministicRng, numerics_v3, sport_arithmetic
from beta_engine.domain.matches import MatchEngine
from beta_engine.domain.matches.canonical_text import model_text
from beta_engine.domain.matches.control import RallyCalibrationProfile
from beta_engine.domain.matches.gameplans import EffectiveMatchGameplanSnapshot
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
from beta_engine.domain.players.sport_rng_v3 import VERSION, selected_stream
from beta_engine.experiment_gen2.match_rng import active_match_rng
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


def test_missing_members_are_left_to_the_ordinary_encoder():
    value = Outer(text="t")
    del value.__dict__["count"]
    assert model_text(value) is None


def test_a_nested_subclass_is_left_to_the_ordinary_encoder():
    class Quiet(Inner):
        @field_serializer("name")
        def hide(self, value):
            return "hidden"

    value = Outer(text="t", inner=Quiet(name="i", size=1.0))
    assert len(Quiet.model_fields) == len(Inner.model_fields)
    assert model_text(value) is None
    value = Outer(text="t", many=(Quiet(name="i", size=1.0),))
    assert model_text(value) is None


Rounded = Annotated[float, PlainSerializer(lambda value: round(value, 1))]


class Alias(BaseModel):
    name: str = Field(default="n", serialization_alias="other")


class Generated(BaseModel):
    model_config = ConfigDict(alias_generator=str.upper, serialize_by_alias=True)
    name: str = "n"


class Hidden(BaseModel):
    name: str = Field(default="n", exclude=True)


class Custom(BaseModel):
    name: str = "n"

    @field_serializer("name")
    def shout(self, value):
        return value.upper()


class Encoders(BaseModel):
    model_config = ConfigDict(json_encoders={float: lambda value: "encoded"})
    size: float = 1.5


class OwnDump(BaseModel):
    size: float = 1.5

    def model_dump(self, **_):
        return {"size": "own"}


class Root(RootModel[str]):
    root: str = "r"


class CoreSchema(BaseModel):
    size: int = 1

    @classmethod
    def __get_pydantic_core_schema__(cls, source, handler):
        return core_schema.no_info_after_validator_function(
            lambda value: value,
            handler(source),
            serialization=core_schema.plain_serializer_function_ser_schema(
                lambda value: "custom"
            ),
        )


class RoundedField(BaseModel):
    size: Rounded = 1.26


class RoundedMany(BaseModel):
    sizes: tuple[Rounded, ...] = (1.26,)


class RoundedPair(BaseModel):
    sizes: tuple[Rounded, Rounded] = (1.26, 1.26)


class RoundedOptional(BaseModel):
    size: Rounded | None = 1.26


class Tree(BaseModel):
    branches: tuple[Tree, ...] = ()


class Chain(BaseModel):
    following: Chain | None = None


SPECIAL = (Alias, Generated, Hidden, Custom, Encoders, OwnDump, Root, CoreSchema)
SPECIAL += (RoundedField, RoundedMany, RoundedPair, RoundedOptional, Tree, Chain)


@pytest.mark.parametrize("special", SPECIAL, ids=lambda cls: cls.__name__)
def test_special_classes_are_left_to_the_ordinary_encoder_at_any_depth(special):
    held = create_model("Held", item=(special, ...))
    many = create_model("Many", items=(tuple[special, ...], ...))
    maybe = create_model("Maybe", item=(special | None, ...))
    either = create_model("Either", item=(Inner | special, ...))
    for value in (
        special(),
        held(item=special()),
        many(items=(special(),)),
        maybe(item=special()),
        either(item=special()),
    ):
        assert model_text(value) is None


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


def test_intensity_pace_and_pressure_follow_the_written_formulas():
    c, random_ = CALIBRATION, random.Random(7)
    players = tuple(
        SimpleNamespace(play_style="retrieving", mental=70, physical=physical)
        for physical in (93, 41)
    )
    model = RallySegmentModel(c, players)
    paces = set()
    for _ in range(5_000):
        side, level = random_.randrange(2), random_.randrange(4)
        reserve = random_.choice((random_.random(), 0.0, 1.0))
        requested = (0.78, 1.00, 1.16, 1.32)[level]
        execution = 0.45 + reserve * 0.40 + players[side].physical / 99.0 * 0.15
        execution = max(0.45, min(1.0, execution))
        assert model.intensity(side, level, reserve) == (
            round(1.0 + (requested - 1.0) * execution, 8)
            if requested > 1.0
            else requested
        )

        intensities = random_.uniform(0.7, 1.4), random_.uniform(0.7, 1.4)
        preference, roll = random_.uniform(-0.3, 0.3), random_.random()
        noise = -0.15 + (0.15 - -0.15) * roll
        signal = sum(intensities) / 2.0 - 1.0 + preference + noise
        expected = (
            RallyPhasePace.FAST
            if signal > 0.08
            else RallyPhasePace.PATIENT
            if signal < -0.07
            else RallyPhasePace.BALANCED
        )
        assert model.pace(sum(intensities), preference, roll) is expected
        paces.add(expected)
    assert len(paces) == 3

    for before in CONTROL_VALUES:
        for after in CONTROL_VALUES:
            mean = (before + after) / 2.0
            for side, own in enumerate((mean, -mean)):
                factor = (
                    1.0 + -own * c.pressure_workload_per_control_step
                    if own < 0
                    else 1.0 - own * c.controlled_workload_relief_per_step
                )
                kept = model.pressure[before + after + 4][side]
                assert kept == (factor, round(factor, 8))
    for pace, thresholds, seconds in (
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
    ):
        low, high = seconds
        assert model.pace_rules[pace] == (thresholds, low, high - low)


# --- complete matches pinned on the engine before the fast paths ----------------------

# Computed on ``a67574fa6`` by ``unusual_matches`` below, on Python 3.12 and 3.11.
UNUSUAL_LEGACY = "1684e9665dcf64d9c68ca6f33d8bf8d7e44a46b286c1180ec9e1337245d8e9ba"
UNUSUAL_V3 = "b1f883c1e1bab3ecacba6edf2ccfe3786790f0fd4dffe2f9487a578a42521db3"


def unusual_matches():
    """Matches with other calibrations and with stamina bars kept in another order."""

    digest = hashlib.sha256()
    for index in range(6):
        random_ = random.Random(index)
        a, b = (
            bench._player(
                f"{side}{index}",
                random_.randrange(35, 96),
                style=random_.choice(bench.STYLES),
                archetype=random_.choice(bench.ARCHETYPES),
                spread=random_.randrange(9),
            )
            for side in "AB"
        )
        context = bench.context_for(f"unusual-{index}", a, b, 3)
        calibration = RallyCalibrationProfile(
            opening_terminal_probability=random_.uniform(0.0, 0.2),
            base_segment_closure_probability=random_.uniform(0.0, 0.2),
            late_closure_starts_after_segment=random_.randint(1, 23),
            fast_segment_shot_cdf=(0.2, 0.3, 0.5, 0.6),
            patient_segment_shot_cdf=(0.1, 0.2, 0.4, 0.5),
            stay_transition_weight=0.5,
            local_transition_weight=0.4,
            significant_break_weight=0.3,
            direct_reversal_weight=0.2,
            pressure_workload_per_control_step=random_.uniform(0.1, 0.25),
            controlled_workload_relief_per_step=random_.uniform(0.1, 0.25),
            low_reserve_effort_change_probability=0.7,
            strong_pressure_effort_change_probability=0.6,
            tactical_effort_change_probability=0.3,
        )
        stamina = EffectiveMatchStaminaSnapshot.create(context=context)
        values = stamina.model_dump()
        for profile in values["player_profiles"]:
            bars = list(profile["bars"])
            random_.shuffle(bars)
            for bar in bars:
                bar["workload_cost_factor"] *= 1 + index % 3
            profile["bars"] = tuple(bars)
        result = MatchEngine(DeterministicRng(4400 + index)).simulate(
            context,
            effective_match_stamina=type(stamina).model_validate(values),
            rally_calibration_profile=calibration,
        )
        digest.update(result.model_dump_json().encode("utf-8"))
    return digest.hexdigest()


def test_unusual_matches_are_byte_identical_to_the_engine_before():
    assert unusual_matches() == UNUSUAL_LEGACY


def test_unusual_v3_matches_are_byte_identical_to_the_engine_before():
    stream = selected_stream(VERSION, 803, numerics_v3.VERSION)
    with active_match_rng(stream=stream, replay=True):
        assert unusual_matches() == UNUSUAL_V3


# --- stamina ------------------------------------------------------------------------


def test_workloads_that_no_record_would_accept_are_refused():
    result = MatchEngine(DeterministicRng(5)).simulate(
        bench.context_for(
            "bad-workload", bench._player("A", 80), bench._player("B", 78), 3
        )
    )
    events, log = result.rally_log.events, result.stamina_log
    log.validate_rally_outcomes(events)
    transition = next(x for x in log.transitions if x.player_workloads)
    transition.player_workloads[0].workload_units = -1.0
    events[0].effort_context.player_efforts[0].workload_units = -1.0
    with pytest.raises(ValidationError):
        log.validate_rally_outcomes(events)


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
    # An entry holds its plans, otherwise their ids could be given to new ones.
    known = {}
    gameplans = EffectiveMatchGameplanSnapshot.create(
        context=context, simulation_seed=991
    )
    plans = gameplans.initial_gameplans
    entry = MatchEngine._gameplan_pair_terms(gameplans, *plans, known)
    assert known == {(id(plans[0]), id(plans[1])): entry}
    assert all(x is y for x, y in zip(entry.plans, plans, strict=True))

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
