"""Draw plans kept across commands answer only for completely equal current inputs."""

import pytest
from pydantic import BaseModel

from beta_engine.domain.tournaments import inspection_inputs as inputs
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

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
