"""Independent byte contracts for proposed player draws and legacy replay inputs."""

import hashlib

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.players.sport_rng_v3 import PlayerRandomV3
from beta_engine.domain.players.turn_pro import opening_turn_pro_tie_break_token, turn_pro_tie_break_token
from beta_engine.domain.players.turn_pro_model import initial_turn_pro_draw, turn_pro_draw

pytestmark = pytest.mark.pr_critical


def _digest(literal: str) -> str:
    # Literal material, not the production encoder or serializer.
    return hashlib.sha256(literal.encode("utf-8")).hexdigest()


def _draw(literal: str) -> float:
    return int(_digest(literal)[:13], 16) * 2.0**-52


def _week(width, horizon):
    clock = RunCalendar(weeks_per_year=width, season_start_year_week=1, start_year=2000, season_count=horizon)
    return RunWeekPosition(calendar=clock, season_index=0, week=3)


def test_existing_turn_pro_draws_and_tokens_retain_their_exact_identity_inputs():
    run = dict(run_id="r", player_id="p")
    assert initial_turn_pro_draw(seed=7, **run) == _draw(
        '{"kind":"initial_turn_pro.v1","player":"p","run":"r","seed":7}'
    )
    assert opening_turn_pro_tie_break_token(**run) == _digest(
        '{"kind":"initial_turn_pro.v1","player":"p","run":"r"}'
    )
    assert turn_pro_draw(seed=7, branch_id="b", target=_week(61, 2), **run) == _draw(
        '{"branch":"b","kind":"turn_pro_model.v1","player":"p","run":"r","seed":7,"week":2}'
    )
    assert turn_pro_tie_break_token(branch_id="b", **run) == _digest(
        '{"branch":"b","kind":"turn_pro.v87","player":"p","run":"r"}'
    )


def test_v3_turn_pro_and_ordering_have_separate_material():
    stream = PlayerRandomV3(seed=7, player_key="p")
    assert stream.opening_draw() == _draw('["sport-rng.v3",7,"pro.open","p"]')
    assert stream.weekly_draw(-1) == _draw('["sport-rng.v3",7,"pro.week","p",-1]')
    assert stream.weekly_draw(0) == _draw('["sport-rng.v3",7,"pro.week","p",0]')
    assert stream.opening_token() == _digest('["sport-rng.v3",7,"nr.open","p"]')
    assert stream.entry_token(0) == _digest('["sport-rng.v3",7,"nr.entry","p",0]')


def test_perception_has_distinct_persistent_and_weekly_inputs():
    stream = PlayerRandomV3(seed=0, player_key="hráč")
    assert stream.level_digest() == _digest('["sport-rng.v3",0,"self.level","hráč"]')
    assert stream.group_digest("a") == _digest('["sport-rng.v3",0,"self.group","hráč","a"]')
    assert stream.attribute_digest("a") == _digest('["sport-rng.v3",0,"self.attribute","hráč","a"]')
    assert stream.weekly_digest(2) == _digest('["sport-rng.v3",0,"self.week","hráč",2]')


@pytest.mark.parametrize("width", [52, 61])
def test_extended_horizon_and_evaluation_order_leave_earlier_weeks_intact(width):
    stream = PlayerRandomV3(seed=2**63 - 1, player_key="p")
    early = stream.weekly_draw(_week(width, 2).ordinal)
    stream.weekly_draw(3)
    stream.level_digest()
    assert early == stream.weekly_draw(_week(width, 27).ordinal)
    assert early != PlayerRandomV3(seed=1, player_key="p").weekly_draw(2)
    assert early != PlayerRandomV3(seed=2**63 - 1, player_key="q").weekly_draw(2)


@pytest.mark.parametrize("field", [
    "run_id", "branch_id", "revision_id", "command_id", "display_name", "entry_result_format",
    "checkpoint", "preview_fingerprint", "platform", "python_runtime", "season_count",
])
def test_technical_context_is_not_an_accepted_keyword(field):
    with pytest.raises(TypeError):
        PlayerRandomV3(seed=7, player_key="p", **{field: "other"})


@pytest.mark.parametrize("seed", [True, -1, 2**63, 1.0, "7"])
def test_seed_requires_a_native_integer(seed):
    with pytest.raises(ValueError):
        PlayerRandomV3(seed=seed, player_key="p")


def test_no_implicit_coercion_of_logical_inputs():
    with pytest.raises(ValueError):
        PlayerRandomV3(seed=1, player_key=" ")
    stream = PlayerRandomV3(seed=1, player_key="p")
    with pytest.raises(ValueError):
        stream.weekly_draw(False)
    with pytest.raises(ValueError):
        stream.attribute_digest("")


def test_warm_perception_keeps_week_types_and_backend_separate():
    from beta_engine.core import numerics_v3, sport_arithmetic
    from beta_engine.domain.players import turn_pro_perception as perception
    from beta_engine.domain.players.sport_rng_v3 import selected_stream

    player = PlayerRandomV3(seed=10, player_key="warm")
    stream = selected_stream("sport-rng.v3", 10, numerics_v3.VERSION)
    with sport_arithmetic.selected(stream):
        noise = perception._errors(player, (), 10, 1)
        for invalid in (True, 1.0):
            with pytest.raises(ValueError):
                perception._errors(player, (), 10, invalid)
    with sport_arithmetic.selected(None):
        assert perception._errors(player, (), 10, 1)[2] is not noise[2]
    with sport_arithmetic.selected(stream):
        assert perception._errors(player, (), 10, 1) == noise
