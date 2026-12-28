"""Small deterministic tests for recovery-only serialization diagnostics."""

import json
from pathlib import Path

import pytest

from beta_engine.domain.matches.rallies import RallyEvent
from beta_engine.experiment_gen2.native_encoding import LocalWriter, active_writer
from tools.bench_gen2_recovery import _EncodingProbe


def test_revalidation_is_observed_without_bypassing_integrity():
    path = Path(__file__).parents[1] / "domain/fixtures/calendar_knockout_v1.json"
    raw = json.loads(path.read_text(encoding="utf-8"))
    row = raw["state"]["matches"][0]["result"]["rally_log"]["events"][0]
    probe = _EncodingProbe()
    first, later = {}, {}
    original = vars(RallyEvent)["_event_hash"]
    with active_writer(None):
        with probe.phase("fresh", first):
            for _ in range(2):
                assert RallyEvent.model_validate(row).event_hash == row["event_hash"]
        with probe.phase("inspect", later):
            RallyEvent.model_validate(row)
        with pytest.raises(ValueError):
            with probe.phase("interrupted", {}):
                RallyEvent.model_validate({**row, "event_hash": "0" * 64})
    assert vars(RallyEvent)["_event_hash"] is original
    assert first["encoding"]["hashes"]["rally"] == {
        "calls": 2, "same_phase": 1, "earlier_phase": 0, "evictions": 0,
    }
    assert later["encoding"]["hashes"]["rally"]["earlier_phase"] == 1
    assert later["encoding"]["hashes"]["timeline"]["calls"] == 0


def test_writer_misses_and_eviction_are_separate():
    probe = _EncodingProbe(limit=2)
    sample = {}
    instance = LocalWriter(lambda value: value, False, {})
    original = LocalWriter.__call__, LocalWriter.model
    with probe.phase("test", sample):
        assert instance.model(object()) is None
        assert instance(None) is None
        assert instance(b"abc") == b"abc"
    assert (LocalWriter.__call__, LocalWriter.model) == original
    assert sample["encoding"]["writers"] == {
        "model": {"attempts": 1, "misses": 1, "bytes": 0},
        "generic": {"attempts": 2, "misses": 1, "bytes": 3},
    }
    counts = sample["encoding"]["hashes"]["stamina"]
    for key in ("a", "b", "a", "c", "b"):
        probe.observe("test", "stamina", key, counts)
    assert counts == {"calls": 5, "same_phase": 1, "earlier_phase": 0, "evictions": 2}
    assert list(probe.recent["stamina"]) == ["c", "b"]
