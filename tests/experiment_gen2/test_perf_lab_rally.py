"""Tiny probes for the lab and its disposable rally_logit.patch checkout."""

import inspect

import pytest

from beta_engine.domain.matches import MatchEngine
from tests.domain.test_rally_control import _one_control_rally
from tools.gen2_perf_lab import rally_trial


def _without_precomputed(bound, key):
    def fallback(cls, **kwargs):
        kwargs.pop(key, None)
        return bound(**kwargs)

    return classmethod(fallback)


@pytest.mark.parametrize("probability", [0.0, 0.00000001, 0.5, 0.53, 0.99999999, 1.0])
def test_control_result_matches_recomputed_values(monkeypatch, probability):
    def sample():
        winner, trigger, attribution, trace, efforts = _one_control_rally(
            seed=803, base_probability_player_a=probability,
        )
        return (winner, trigger, attribution, trace.model_dump_json(),
                tuple(e.model_dump_json() for e in efforts)), len(trace.segments)

    original = MatchEngine._probability_logit
    calls = []

    def observe(cls, value):
        calls.append(value)
        return original(value)

    cached = "base_logit" in inspect.signature(MatchEngine._opening_control_state).parameters
    with monkeypatch.context() as probe:
        probe.setattr(MatchEngine, "_probability_logit", classmethod(observe))
        result, size = sample()
    assert calls == [probability] * (1 if cached else 2 + size)
    for name, key in (("_opening_control_state", "base_logit"),
                      ("_next_control_state", "base_drive"),
                      ("_terminal_control_probability", "base_logit")):
        monkeypatch.setattr(MatchEngine, name, _without_precomputed(getattr(MatchEngine, name), key))
    assert sample() == (result, size)


def test_observer_restores_original_after_failure(monkeypatch):
    before = vars(MatchEngine)["_probability_logit"]

    def fail():
        raise RuntimeError("interrupted")

    monkeypatch.setattr(rally_trial.dispatch.bench, "production_match", fail)
    with pytest.raises(RuntimeError, match="interrupted"):
        rally_trial._observe([()], "A")
    assert vars(MatchEngine)["_probability_logit"] is before
