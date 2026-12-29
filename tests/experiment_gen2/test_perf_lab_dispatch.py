"""The match benchmark must fail on dispatch, result or log drift."""

import gc
import os

import pytest

from tools.gen2_perf_lab import match_dispatch as probe


@pytest.fixture(scope="module")
def match():
    *players, seed = probe.bench.match_set()[0]
    case = probe.bench._snapshot(probe.bench.context_for(*players), seed, None)
    return case, probe._play([case])[0]


@pytest.mark.parametrize(
    ("name", "key", "field"),
    [
        ("rally_log", "events", "event_hash"),
        ("timeline_log", "events", "event_hash"),
        ("stamina_log", "transitions", "transition_hash"),
    ],
)
def test_probe_commits_to_every_event(match, name, key, field):
    case, result = match
    expected = probe._witness([case], [result])
    log = getattr(result, name)
    rows = getattr(log, key)
    assert getattr(rows[-1], field) != "0" * 64
    last = rows[-1].model_copy(update={field: "0" * 64})
    changed = log.model_copy(update={key: (*rows[:-1], last)})
    with pytest.raises(RuntimeError, match="output"):
        probe._check_result([case], [result.model_copy(update={name: changed})], expected)
    empty = log.model_copy(update={key: ()})
    with pytest.raises(RuntimeError, match="logs"):
        probe._witness([case], [result.model_copy(update={name: empty})])


def test_count_and_owner_must_match(match):
    case, result = match
    with pytest.raises(RuntimeError, match="No"):
        probe._witness([], [])
    with pytest.raises(ValueError):
        probe._witness([case], [])
    with pytest.raises(RuntimeError, match="identity"):
        probe._witness([case], [result.model_copy(update={"match_id": "unexpected"})])


def test_failed_dispatch_restores_source_flags_and_gc(monkeypatch, match):
    _, result = match
    previous = probe.match_rng_source.get()
    enabled = gc.isenabled()
    monkeypatch.setenv(probe.FLAG, "verify")
    rows = probe.bench.match_set()[:1]
    monkeypatch.setattr(probe.bench, "match_set", lambda: rows)
    # This result looks valid but no request ever reached the configured v3 fixture source.
    monkeypatch.setattr(probe, "_play", lambda cases: [result])
    with pytest.raises(RuntimeError, match="fixture seed"):
        probe.trial("v3", "python", 1)
    assert probe.match_rng_source.get() is previous
    assert gc.isenabled() == enabled
    assert os.environ[probe.FLAG] == "verify"


@pytest.mark.parametrize("stream", ["legacy", "v3"])
def test_profile_pass_is_separate_and_verified(monkeypatch, stream):
    rows = probe.bench.match_set()[:1]
    monkeypatch.setattr(probe.bench, "match_set", lambda: rows)
    report = probe.trial(stream, "python", 1, profile=True)
    assert report["witness"]["matches"] == len(report["samples"]) == 1
    assert report["samples"][0]["wall_ns"] > 0
    assert report["samples"][0]["cpu_ns"] > 0
    assert report["peak_rss_kib"] > 0
    functions = {item["name"]: item["calls"] for item in report["profile"]["functions"]}
    assert functions["simulate"] == 1
    assert functions["_simulate_hidden_control_rally"] == report["witness"]["rallies"]
    assert functions["first_randoms"] > report["witness"]["rallies"]


@pytest.mark.parametrize("backend", ["rng", "native", "verify"])
def test_missing_native_cannot_be_reported_as_rng_or_verify(match, monkeypatch, backend):
    case, _ = match
    monkeypatch.setenv(probe.FLAG, "0")
    with probe.active_match_rng(), pytest.raises(RuntimeError, match="Missing"):
        probe._check_dispatch([case], None, None, backend)


def test_raw_rng_count_is_per_sample(monkeypatch):
    op, _ = probe.WORK["segment_batch"]
    monkeypatch.setattr(probe, "WORK", {"segment_batch": (op, 8)})
    report = probe.trial("v3", "python", 2, micro=True)
    assert not report["checked_against_reference"]
    assert report["rng"]["segment_batch"]["calls"] == 8
    assert len(report["rng"]["segment_batch"]["samples"]) == 2
