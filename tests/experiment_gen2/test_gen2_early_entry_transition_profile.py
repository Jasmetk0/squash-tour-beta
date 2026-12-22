"""Contracts for the isolated early phase profiler, without a career or DB."""
import pytest
from tools.profile_gen2_early_entry_transition import Ledger, bucket_for, location


def test_season_stage_buckets_are_disjoint():
    assert bucket_for(60, "season-transition", {}) == "S0/season-transition"
    assert bucket_for(61, "resolve-live-entry", {"stage": "draw"}) == "S1/entry/draw"
    assert bucket_for(65, "resolve-live-entry", {"stage": "decide"}) == "S1/entry/decide"
    assert bucket_for(65, "transition", None) == "S1/transition"
    assert bucket_for(65, "next-slot", None) is None
    with pytest.raises(RuntimeError):
        bucket_for(65, "resolve-live-entry", {"stage": "unknown"})


def test_nested_calls_are_not_double_counted_and_return_value_is_preserved():
    ledger = Ledger()
    def leaf():
        return sum(range(30))
    def outer():
        return ledger.call("nested", leaf)
    assert ledger.call("entry", outer) == 435
    assert ledger.call("entry", outer) == 435
    report = ledger.report()
    assert set(report) == {"entry"}
    assert report["entry"]["calls"] == 2
    assert report["entry"]["summed_self_s"] > 0
    assert any("leaf" in row["function"] for row in report["entry"]["top_inclusive"])
    assert report["entry"]["profiled_wall_s"] > 0


def test_profile_state_is_released_after_exception():
    ledger = Ledger()
    def error():
        raise ValueError("fixture")
    with pytest.raises(ValueError):
        ledger.call("entry", error)
    assert not ledger.active
    assert ledger.call("transition", lambda: 7) == 7
    assert ledger.report()["transition"]["calls"] == 1


def test_location_strips_external_directory_names():
    assert location("/private/host-name/secret.py", 10, "example") == "secret.py:10(example)"
