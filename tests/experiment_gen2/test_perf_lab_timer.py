"""The warmup, CPU sample and heap sample must not inherit each other's timer."""

import pytest


def test_scenario_restores_simulate_between_passes(monkeypatch):
    pytest.importorskip("resource")
    from beta_engine.domain.matches import MatchEngine
    from scripts import benchmark_match_engine as bench

    def fake(self):
        return "sample"

    monkeypatch.setattr(MatchEngine, "simulate", fake)
    monkeypatch.setattr(bench, "edge_case_outputs", lambda: [MatchEngine.simulate(None)])
    for _ in range(2):
        report = bench.run_scenario("cases", 1)
        assert report["engine_calls_last"] == 1
        assert MatchEngine.simulate is fake

    def fail():
        raise RuntimeError("interrupted sample")

    monkeypatch.setattr(bench, "edge_case_outputs", fail)
    with pytest.raises(RuntimeError, match="interrupted sample"):
        bench.run_scenario("cases", 1)
    assert MatchEngine.simulate is fake
