"""Checks for the short fixture probe without a compiled extension or simulation."""

from copy import deepcopy
import os
from types import SimpleNamespace

import pytest

from tools.gen2_perf_lab import match_dispatch as probe


def _results():
    return [{"rally_log": {"events": [{"winner": i}]},
             "timeline_log": {"events": [{"score": i}]},
             "stamina_log": {"transitions": [{"after": i}]}} for i in range(6)]


@pytest.mark.parametrize(("name", "key"), [
    ("rally_log", "events"), ("timeline_log", "events"), ("stamina_log", "transitions"),
])
def test_probe_commits_to_every_event(name, key):
    rows = _results()
    expected = probe._witness(rows)
    changed = deepcopy(rows)
    changed[5][name][key][0]["extra"] = True
    assert probe._witness(changed)["digest"] != expected["digest"]
    changed[5][name][key].clear()
    with pytest.raises(RuntimeError, match="logs"):
        probe._witness(changed)


def test_failed_dispatch_restores_source_and_flag(monkeypatch):
    stream = probe.selected_stream(probe.VERSION, 803, probe.numerics_v3.VERSION)
    old = probe.match_rng_source.get()
    monkeypatch.setenv(probe.FLAG, "verify")
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "off")
    monkeypatch.setenv("SQUASH_GEN2_NATIVE", "0")
    native = SimpleNamespace(match_rng_v3=object())
    with pytest.raises(RuntimeError, match="unavailable"):
        probe._time([], stream, native, {})
    assert probe.match_rng_source.get() is old
    assert os.environ[probe.FLAG] == "verify"


def test_repetition_drift_fails_even_with_same_log_counts(monkeypatch):
    stream = probe.selected_stream(probe.VERSION, 803, probe.numerics_v3.VERSION)
    rows = _results()
    expected = probe._witness(rows)
    monkeypatch.setenv("SQUASH_GEN2_CPP_CANONICAL", "off")
    monkeypatch.setattr(probe.bench, "production_match", lambda i: rows[i])
    cases = [(i,) for i in range(6)]
    assert set(probe._time(cases, stream, None, expected)) == {"cpu_ns", "elapsed_ns"}
    rows[0]["rally_log"]["events"][0]["winner"] = 1
    with pytest.raises(RuntimeError, match="output"):
        probe._time(cases, stream, None, expected)
