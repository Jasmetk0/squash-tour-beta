"""Exact child RNG float sequence, parent isolation and injected behavior."""
import pytest

from beta_engine.core import DeterministicRng, SeedScope
from beta_engine.core.rng import leaf_float_rng
from beta_engine.core.types import Seed


class CustomIdentity:
    def __str__(self):
        return "identity|ř"

    def __format__(self, _spec):
        return "not-the-seed-protocol"


@pytest.mark.pr_critical
@pytest.mark.parametrize("seed", [0, -17, 1, (1 << 64) - 1, (1 << 128) - 1, 1 << 320, Seed(441)])
@pytest.mark.parametrize("parts", [(), ("duration",), ("effort", 4), ("effort", CustomIdentity()), ("a", 9, "c")])
def test_leaf_consumes_exact_child_stream_without_advancing_parent(seed, parts):
    parent = DeterministicRng(seed)
    control = DeterministicRng(seed)
    for scope in SeedScope:
        expected = control.branch(scope, *parts)
        actual = leaf_float_rng(parent, scope, *parts)
        assert [actual.random().hex(), actual.uniform(-0.15, 0.15).hex(), actual.random().hex()] == [
            expected.random().hex(), expected.uniform(-0.15, 0.15).hex(), expected.random().hex()
        ]
    assert parent.random().hex() == control.random().hex()


@pytest.mark.pr_critical
def test_leaf_is_fresh_and_sibling_streams_do_not_share_state():
    rng = DeterministicRng(1203)
    a = leaf_float_rng(rng, SeedScope.MATCH, "duration")
    b = leaf_float_rng(rng, SeedScope.MATCH, "duration")
    c = leaf_float_rng(rng, SeedScope.MATCH, "closure")
    assert a.random() == b.random()
    assert a.random() == b.random()
    assert c.random() == rng.branch(SeedScope.MATCH, "closure").random()


@pytest.mark.pr_critical
def test_custom_rng_subclass_still_controls_its_children():
    sentinel = object()

    class Custom(DeterministicRng):
        def branch(self, scope, *parts):
            assert scope is SeedScope.MATCH and parts == ("closure",)
            return sentinel

    assert leaf_float_rng(Custom(23), SeedScope.MATCH, "closure") is sentinel


@pytest.mark.pr_critical
def test_custom_rng_adapter_still_controls_its_children():
    sentinel = object()

    class Adapter:
        def branch(self, scope, *parts):
            assert scope is SeedScope.MATCH and parts == ("closure",)
            return sentinel

    assert leaf_float_rng(Adapter(), SeedScope.MATCH, "closure") is sentinel


@pytest.mark.pr_critical
def test_overridden_branch_is_respected(monkeypatch):
    sentinel = object()
    monkeypatch.setattr(DeterministicRng, "branch", lambda self, scope, *parts: sentinel)
    assert leaf_float_rng(DeterministicRng(23), SeedScope.MATCH, "closure") is sentinel


@pytest.mark.pr_critical
def test_overridden_float_methods_are_respected(monkeypatch):
    monkeypatch.setattr(DeterministicRng, "random", lambda self: 0.125)
    monkeypatch.setattr(DeterministicRng, "uniform", lambda self, a, b: -0.125)
    actual = leaf_float_rng(DeterministicRng(23), SeedScope.MATCH, "closure")
    assert actual.random() == 0.125
    assert actual.uniform(-1, 1) == -0.125
