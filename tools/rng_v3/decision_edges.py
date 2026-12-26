"""Single-process diagnostics. Patch only the named model inputs for the duration of a probe."""

import math
from types import SimpleNamespace
from unittest.mock import patch

from beta_engine.core.portable_rng_v3 import PortableRngV3
from beta_engine.core.types import Seed
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.matches import match_engine as match
from beta_engine.domain.matches.control import RallyCalibrationProfile
from beta_engine.domain.matches.match_engine import MatchEngine
from beta_engine.domain.matches.stamina import (
    EffectiveMatchStaminaSnapshot,
    MatchStaminaLog,
    PlayerStaminaState,
    StaminaBarState,
    StaminaTransitionCause,
)
from beta_engine.domain.players import calendar_sporting_week as development
from beta_engine.domain.players import turn_pro_model as pro
from beta_engine.domain.players import turn_pro_perception as perception
from beta_engine.domain.players.attribute_catalog import CANONICAL_PLAYER_ATTRIBUTES
from beta_engine.domain.players.sporting import PlayerSportingRecord
from scripts import benchmark_match_engine as bench
from tools.rng_v3 import reference_math as reference

ATTRS = tuple((name, 100) for name in CANONICAL_PLAYER_ATTRIBUTES)
MODEL = pro.default_turn_pro_model_policy()
CALIBRATION = RallyCalibrationProfile()


def _control(index):
    state = MatchEngine._next_control_state(
        current_state=MatchEngine.CONTROL_STATE[-2],
        base_probability_player_a=0.688,
        intensity_a=1.0,
        intensity_b=1.0,
        calibration=CALIBRATION,
        roll=index / 2**53,
    )
    return MatchEngine.CONTROL_VALUE[state]


def _terminal(p):
    return MatchEngine._terminal_control_probability(
        base_probability_player_a=p,
        final_state=MatchEngine.CONTROL_STATE[0],
        mean_control_value=0.0,
        calibration=CALIBRATION,
    )


def _state(profile, fill):
    return PlayerStaminaState(
        player_id=profile.player_id,
        bars=tuple(
            StaminaBarState(dimension=bar.dimension, capacity=bar.capacity, current=fill * bar.capacity)
            for bar in profile.bars
        ),
    )


def _recover(profile, state, seconds):
    return MatchStaminaLog._delta(
        profile,
        state,
        cause=StaminaTransitionCause.BETWEEN_RALLY_RECOVERY,
        elapsed_seconds=seconds,
        workload_units=0.0,
        match_stamina_limits_recovery=True,
    ).explosive


def stamina():
    context = bench.context_for(*bench.match_set()[0][:4])
    snapshot = EffectiveMatchStaminaSnapshot.create(context=context)
    a, b = snapshot.player_profiles
    half = _state(a, 0.5)
    engine = MatchEngine(rng=PortableRngV3(Seed(2)))
    probability, details = engine._game_probability(
        adjusted_a=0.57,
        adjusted_b=0.52,
        context=context,
        games_a=0,
        games_b=0,
        stamina=snapshot,
        stamina_states=(half, _state(b, 1.0)),
    )
    seconds = float.fromhex("0x1.bba3030fbfb59p-9")
    return {
        "game": [details.base_probability_player_a, probability],
        "penalty": details.player_impacts[0].strength_penalty,
        "recovery": [_recover(a, half, t) for t in (seconds, math.nextafter(seconds, math.inf))],
    }


def scoring():
    index = 6775155159528317
    p = float.fromhex("0x1.99d8846600bafp-3")
    return {
        "control": [_control(i) for i in (index - 1, index, index + 1)],
        "terminal": [_terminal(x) for x in (0.0, math.nextafter(p, 0.0), p, math.nextafter(p, 1.0), 1.0)],
        **stamina(),
    }


def _week(width, week):
    return RunWeekPosition(calendar=RunCalendar(width, 1, 2030, 2), season_index=0, week=week)


def growth(width, week, roll):
    position = _week(width, week)
    player = PlayerSportingRecord(
        player_id="player",
        attributes=ATTRS,
        potential_ovr=150,
        potential_identity="fixed",
        potential_provenance="original",
        development_timing="Standard",
        current_form=100,
        long_term_form_norm=100,
        match_sharpness=50,
        long_term_fatigue=10,
    )
    checkpoint = SimpleNamespace(week=position, players=(player,), fingerprint="0" * 64)
    profile = SimpleNamespace(player_id="player", birth_year=2003, birth_year_week=1)
    with patch.object(development, "_roll", return_value=roll):
        developed, _ = development.develop_and_recover(
            checkpoint,
            SimpleNamespace(players=(profile,)),
            completed_week=position,
            seed=1,
            policy=development.CalendarAnnualDevelopmentPolicy(),
            counts=(("player", 0),),
        )
    return developed[0].attributes[0][1]


def observe(seed):
    return perception.perceive_self(
        policy=MODEL.perception,
        run_id="rng",
        player_id="player",
        attributes=ATTRS,
        seed=seed,
        week_ordinal=1,
        ambition=0.7,
        professionalism=0.8,
    )


def _left_sum(values):
    total = 0
    for value in values:
        total += value
    return total


def _readiness(add):
    with patch.object(perception, "sum", add, create=True):
        return observe(446).readiness


def _decide(candidate, width, draw):
    player = SimpleNamespace(player_id="player", age=17, status="active")
    predecessor = SimpleNamespace(
        policy=SimpleNamespace(requires_turn_pro=True),
        week=_week(width, 1),
        players=(player,),
        run_id="rng",
        branch_id="branch",
        fingerprint="0" * 64,
    )
    with patch.object(pro, "turn_pro_draw", return_value=draw):
        return bool(
            pro.decide_turn_pro(
                predecessor=predecessor,
                target=_week(width, 2),
                candidates=(candidate,),
                policy=MODEL,
                seed=55,
            )
        )


def turn_pro(width):
    observation = observe(55)
    candidate = pro.TurnProCandidate(
        player_id="player",
        age=17,
        readiness=observation.readiness,
        observation=observation,
        home_opportunity=True,
    )
    chance = pro.weekly_turn_pro_chance(MODEL, candidate, weeks_per_year=width)
    threshold = math.ceil(chance * 2**52)
    # The same representable draw on each host, then neighbours of the local cutoff and equality.
    fixed = float.fromhex("0x1.1f194885ab780p-6")
    draws = (fixed, (threshold - 1) / 2**52, threshold / 2**52, chance)
    return {"chance": chance.hex(), "draws": [_decide(candidate, width, d) for d in draws]}


def _decisions():
    return {"match": scoring(), "W52": turn_pro(52), "W61": turn_pro(61)}


def probe():
    host = _decisions()
    with patch.multiple(match, log=reference.log, exp=reference.exp), patch.object(pro, "math", reference):
        high_precision = _decisions()
    return {
        "host": host,
        "reference_log_exp": high_precision,
        "readiness_host_left_exact": [_readiness(add) for add in (sum, _left_sum, reference.exact_sum)],
        "growth": {str(w): [growth(w, 1, 1097), growth(w, 1, 1098), growth(w, 2, 1097)] for w in (52, 61)},
    }
