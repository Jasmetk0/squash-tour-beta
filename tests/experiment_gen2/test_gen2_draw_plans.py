"""Draw plans kept across commands answer only for completely equal current inputs."""

import pytest
from pydantic import BaseModel

from beta_engine.domain.tournaments import inspection_inputs as inputs
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime, _checked_plans

pytestmark = pytest.mark.pr_critical


class Binding(BaseModel, frozen=True):
    event: dict[str, list[float | None]]


class Draw(BaseModel, frozen=True):
    players: list[str]


class Plan(BaseModel, frozen=True):
    rows: list[str]


class Source:
    def __init__(self):
        self.builds = 0

    def build(self, draw):
        self.builds += 1
        return Plan(rows=[*draw.players])


def plan(memo, binding, draw, source):
    with inputs.inspection_inputs(draw_plans=memo):
        return inputs.verified_plan(binding, draw, source.build)


@pytest.mark.parametrize("verify", (False, True))
def test_equal_inputs_share_one_plan_across_commands(verify):
    memo, source = inputs.DrawPlans(verify=verify), Source()
    binding, draw = Binding(event={"q": [1.0]}), Draw(players=["a", "b"])
    first = plan(memo, binding, draw, source)
    again = plan(memo, binding.model_copy(deep=True), draw.model_copy(deep=True), source)
    assert again is first and (memo.hits, memo.misses) == (1, 1) and source.builds == 1 + verify


@pytest.mark.parametrize("change", (
    lambda binding, draw: binding.event["q"].append(1.0),
    lambda binding, draw: binding.event["q"].__setitem__(0, float("nan")),
    lambda binding, draw: binding.event.update(r=[]),
    lambda binding, draw: draw.players.reverse(),
))
def test_changed_inputs_are_built_again(change):
    memo, source = inputs.DrawPlans(), Source()
    binding, draw = Binding(event={"q": [None]}), Draw(players=["a", "b"])
    plan(memo, binding, draw, source)
    change(binding, draw)
    assert plan(memo, binding, draw, source) == Plan(rows=draw.players)
    assert memo.hits == 0 and source.builds == 2


def test_a_changed_plan_is_never_returned():
    memo, source = inputs.DrawPlans(), Source()
    binding, draw = Binding(event={}), Draw(players=["a", "b"])
    first = plan(memo, binding, draw, source)
    first.rows.append("intruder")
    again = plan(memo, binding, draw, source)
    assert again.rows == ["a", "b"] and again is not first and source.builds == 2
    assert plan(memo, binding, draw, source) is again


def test_verification_failures_and_limits():
    memo, source = inputs.DrawPlans(verify=True, limit=2), Source()
    binding = Binding(event={})
    draws = [Draw(players=[str(index)]) for index in range(4)]
    for draw in draws:
        plan(memo, binding, draw, source)
    assert len(memo) == 2
    source.build = lambda draw: Plan(rows=["other"])
    with pytest.raises(ValueError, match="complete rebuild"):
        plan(memo, binding, draws[3], source)

    def broken(draw):
        raise ValueError("invalid Draw")

    source.build = broken
    for _ in range(2):
        with pytest.raises(ValueError, match="invalid Draw"):
            plan(memo, binding, draws[0], source)
    assert len(memo) == 2


def test_source_facts_are_reused_by_their_exact_text():
    memo, builds = inputs.DrawPlans(), []

    def facts(text, fingerprint="f"):
        with inputs.inspection_inputs(draw_plans=memo):
            return inputs.verified_feeder_source(
                text, fingerprint, lambda: builds.append(text) or (Plan(rows=[text]), "2030/31", 4, False, None))

    first = facts("a")
    assert facts("a") is first and first[1:] == ("2030/31", 4, False, None)
    assert facts("b")[0].rows == ["b"] and facts("a", "g") is not first and builds == ["a", "b", "a"]
    first[0].rows.append("intruder")
    assert facts("a")[0].rows == ["a"] and builds == ["a", "b", "a", "a"]
    memo.verify = True
    assert facts("a")[0].rows == ["a"] and len(builds) == 5


def test_the_switch_is_opt_in_and_never_used_by_a_replay(monkeypatch):
    rt = object.__new__(L5Runtime)
    rt._replay = False
    monkeypatch.delenv("SQUASH_GEN2_DRAW_PLAN_REUSE", raising=False)
    assert rt._draw_plans() is None
    monkeypatch.setenv("SQUASH_GEN2_DRAW_PLAN_REUSE", "1")
    memo = rt._draw_plans()
    assert memo is rt._draw_plans() and not memo.verify
    monkeypatch.setenv("SQUASH_GEN2_DRAW_PLAN_REUSE", "verify")
    assert rt._draw_plans().verify
    rt._replay = True
    assert rt._draw_plans() is None


def check(checked, binding, draw, source, **scope):
    with inputs.saved_load_inputs(checked_plans=checked), inputs.inspection_inputs(**scope):
        inputs.check_plan(binding, draw, source.build)


def test_a_known_content_is_checked_without_its_plan_also_in_a_later_load():
    checked, source = inputs.CheckedPlans(), Source()
    binding, draws = Binding(event={"q": [1.0]}), [Draw(players=[str(index)]) for index in range(300)]
    for _ in range(2):  # more than the plans one load may keep
        for draw in draws:
            check(checked, binding, draw.model_copy(deep=True), source)
    assert source.builds == 300 == len(checked) and (checked.hits, checked.misses) == (300, 300)
    # A caller that uses the plan still gets one that was built from its own input.
    with inputs.saved_load_inputs(checked_plans=checked):
        assert inputs.verified_plan(binding, draws[7], source.build) == Plan(rows=["7"])
    assert source.builds == 301


def test_a_load_without_the_memo_never_takes_it_from_a_load_around_it():
    checked, source = inputs.CheckedPlans(), Source()
    binding, draw = Binding(event={"q": [1.0]}), Draw(players=["1"])
    with inputs.saved_load_inputs(checked_plans=checked):
        inputs.check_plan(binding, draw, source.build)
        with inputs.saved_load_inputs():  # as a Replay started inside an ordinary load
            inputs.check_plan(binding, draw, source.build)
        assert source.builds == 2 and (checked.hits, checked.misses) == (0, 1)
        with inputs.inspection_inputs():  # a part of the same load
            inputs.check_plan(binding, draw, source.build)
    assert source.builds == 2 and checked.hits == 1


@pytest.mark.parametrize("change", (
    lambda binding, draw: binding.event["q"].append(1.0),
    lambda binding, draw: binding.event["q"].__setitem__(0, float("nan")),
    lambda binding, draw: binding.event.update(r=[]),
    lambda binding, draw: draw.players.reverse(),
))
def test_a_changed_content_is_checked_again_and_refused(change):
    checked, source = inputs.CheckedPlans(), Source()
    binding, draw = Binding(event={"q": [1.0]}), Draw(players=["a", "b"])
    check(checked, binding, draw, source)
    change(binding, draw)

    def refuse(_draw):
        raise ValueError("differs from its exact Saved feeder plan")

    source.build = refuse
    for _ in range(2):  # a failure is never kept
        with pytest.raises(ValueError, match="exact Saved feeder plan"):
            check(checked, binding, draw, source)
    assert len(checked) == 1 and checked.hits == 0


def test_a_content_that_changes_while_its_plan_is_built_is_not_kept():
    checked, source = inputs.CheckedPlans(), Source()
    binding, draw = Binding(event={}), Draw(players=["a"])

    def build(current):
        current.players.append("b")
        return Plan(rows=current.players)

    source.build = build
    check(checked, binding, draw, source)
    assert not len(checked)


def test_verification_builds_every_known_plan_and_the_memo_is_bounded():
    checked, source = inputs.CheckedPlans(verify=True, limit=2), Source()
    binding, draws = Binding(event={}), [Draw(players=[str(index)]) for index in range(3)]
    for draw in (*draws, draws[2]):
        check(checked, binding, draw, source)
    assert len(checked) == 2 and checked.hits == 1
    with pytest.raises(ZeroDivisionError):
        with inputs.saved_load_inputs(checked_plans=checked):
            inputs.check_plan(binding, draws[2], lambda _draw: 1 / 0)
    # Without the memo, or outside of a load, every check builds.
    before = source.builds
    inputs.check_plan(binding, draws[2], source.build)
    assert source.builds == before + 1


def test_only_a_load_with_the_switch_knows_checked_contents(monkeypatch):
    rt = object.__new__(L5Runtime)
    rt._replay = False
    monkeypatch.delenv("SQUASH_GEN2_DRAW_PLAN_REUSE", raising=False)
    assert _checked_plans(rt) is None
    for value in ("0", "yes"):
        monkeypatch.setenv("SQUASH_GEN2_DRAW_PLAN_REUSE", value)
        assert _checked_plans(rt) is None
    monkeypatch.setenv("SQUASH_GEN2_DRAW_PLAN_REUSE", "1")
    known, other = _checked_plans(rt), object.__new__(L5Runtime)
    other._replay = False
    assert known is _checked_plans(other) is _checked_plans(rt) and not known.verify
    rt._replay = True
    assert _checked_plans(rt) is None
    monkeypatch.setenv("SQUASH_GEN2_DRAW_PLAN_REUSE", "verify")
    assert _checked_plans(other).verify and _checked_plans(other) is not known
