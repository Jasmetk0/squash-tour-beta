"""The warmup, CPU sample and heap sample must not inherit each other's timer."""

import gc
import json
from types import SimpleNamespace
import weakref

import pytest


def test_scenario_restores_simulate_between_passes(monkeypatch):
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


def test_repeat_releases_previous_output(monkeypatch):
    from scripts import benchmark_match_engine as bench

    class Output(list):
        pass

    seen = []

    def make():
        assert not seen or seen[-1]() is None
        row = Output()
        seen.append(weakref.ref(row))
        return row

    monkeypatch.setattr(bench, "edge_case_outputs", make)
    bench.run_scenario("cases", 2)
    assert len(seen) == 2


def test_profile_boundaries():
    from scripts.profile_match_engine_phases import _classify

    def frame(path, name="call", caller=None):
        code = SimpleNamespace(co_filename="/lab/" + path, co_name=name)
        return SimpleNamespace(f_code=code, f_back=caller)

    script = "scripts/benchmark_match_engine.py"
    assert _classify(frame(script, "digest")) == "benchmark fingerprint"
    caller = frame(script, "production_match")
    assert _classify(frame("pydantic/main.py", "model_dump", caller)) == "match result dump"
    caller = frame("beta_engine/domain/matches/rallies.py", "_event_hash")
    assert _classify(frame("pydantic/main.py", "model_dump", caller)) == "rally event: hash"
    assert _classify(frame("beta_engine/experiment_gen2/model_encoding.py")) == "native model encoding"
    assert _classify(frame("beta_engine/core/numerics_v3.py")) == "sport arithmetic"


def test_profile_restores_state_on_errors(monkeypatch):
    from scripts import profile_match_engine_phases as phases

    old = object()
    state = {"handler": old, "timer": 0}

    def signal(kind, handler):
        previous = state["handler"]
        state["handler"] = handler
        return previous

    def arm(kind, interval, repeat=0):
        state["timer"] = interval
        if interval:
            raise RuntimeError("arm failed")

    fake = SimpleNamespace(ITIMER_PROF=1, SIGPROF=2, signal=signal, getsignal=lambda _: old,
                           getitimer=lambda _: (0, 0), setitimer=arm)
    monkeypatch.setattr(phases, "signal", fake)
    monkeypatch.setattr(phases, "tracemalloc", SimpleNamespace(is_tracing=lambda: False))
    before = list(gc.callbacks)
    with pytest.raises(RuntimeError, match="arm failed"):
        with phases.PhaseSampler(0.01, False):
            pytest.fail("unreachable")
    assert state == {"handler": old, "timer": 0}
    assert gc.callbacks == before
    fake.getitimer = lambda _: (0.25, 0.25)
    with pytest.raises(RuntimeError, match="fresh process"):
        with phases.PhaseSampler(0.01, False):
            pytest.fail("foreign timer was replaced")


def test_profile_rejects_drift_and_reports_heap_only_phases(monkeypatch, capsys):
    from scripts import benchmark_match_engine as bench
    from scripts import profile_match_engine_phases as phases

    report = {"fingerprint": "a" * 64, "engine_calls_last": 1}
    probe = phases.PhaseSampler(0.001, False)
    with pytest.raises(RuntimeError, match="No samples"):
        phases._check_pass(report, report, probe)
    probe.samples["cpu"] = 1
    for field in ("fingerprint", "engine_calls_last"):
        with pytest.raises(RuntimeError, match="differs"):
            phases._check_pass(report, {**report, field: None}, probe)

    def start(self):
        if self.allocations:
            self.samples["heap"] = 1
            self.heap_rise["heap"] = 2**20
        else:
            self.samples["cpu"] = 2
            self.gc_runs["gc"] = 1
        return self

    monkeypatch.setattr(phases.PhaseSampler, "__enter__", start)
    monkeypatch.setattr(phases.PhaseSampler, "__exit__", lambda *args: None)
    monkeypatch.setattr(bench, "run_scenario", lambda *_: report)
    monkeypatch.setattr(phases, "_writer_info", lambda: {"active": False})
    phases.main(["single", "--json"])
    data = json.loads(capsys.readouterr().out)
    rows = {r["phase"]: r for r in data["phases"]}
    assert data["samples"] == 2 and data["heap_samples"] == 1
    assert rows["heap"]["sampled_heap_rise_mib"] == 1
    assert rows["gc"]["gc_runs"] == 1 and rows["gc"]["cpu_samples"] == 0
