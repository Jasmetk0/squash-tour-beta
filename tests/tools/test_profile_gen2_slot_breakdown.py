"""Deterministic profiling accounting; no double-counted inclusive phases."""
import pytest

from tools.profile_gen2_slot_breakdown import ExclusiveTimes


def test_nested_exclusive_partition_and_count():
    now = [0.0]
    profiler = ExclusiveTimes(wall=lambda: now[0], cpu=lambda: now[0] * 0.5)
    profiler.enabled = True
    with profiler.measure("command other"):
        now[0] += 3
        with profiler.measure("execute other"):
            now[0] += 2
            with profiler.measure("MatchEngine"):
                now[0] += 5
            now[0] += 1
        now[0] += 4
    report = profiler.report()
    assert report["commands"] == 1
    assert report["total_wall_s"] == 15
    assert report["total_cpu_s"] == 7.5
    assert {k: row["wall_s"] for k, row in report["exclusive"].items()} == {
        "command other": 7, "execute other": 3, "MatchEngine": 5,
    }


def test_disabled_and_exception_restore_stack():
    now = [0.0]
    profiler = ExclusiveTimes(wall=lambda: now[0], cpu=lambda: now[0])
    with profiler.measure("ignored"):
        now[0] += 2
    assert profiler.report()["commands"] == 0
    profiler.enabled = True
    with pytest.raises(ValueError):
        with profiler.measure("outer"):
            with profiler.measure("failure"):
                now[0] += 5
                raise ValueError("failure")
    assert profiler.report()["exclusive"]["failure"]["wall_s"] == 5
    assert not profiler.stack
