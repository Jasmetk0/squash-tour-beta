"""Deterministic profiling accounting; no double-counted inclusive phases."""
import pytest

from tools import profile_gen2_slot_breakdown as profile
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


def test_wrapped_calls_partition_and_preserve_result():
    now = [0.0]
    profiler = ExclusiveTimes(wall=lambda: now[0], cpu=lambda: now[0])
    profiler.enabled = True

    def child(value):
        now[0] += 5
        return value

    wrapped = profiler.wrap("child", child)

    def root():
        now[0] += 2
        value = wrapped("sentinel")
        now[0] += 3
        return value

    assert profiler.wrap("root", root)() == "sentinel"
    report = profiler.report()
    assert report["commands"] == 1
    assert report["total_wall_s"] == 10
    assert report["exclusive"]["child"]["wall_s"] == 5
    assert report["exclusive"]["root"]["wall_s"] == 5


@pytest.mark.parametrize("key", ["calls", "bytes", "composed_slots", "reused_results"])
@pytest.mark.parametrize("bad", [None, 0, -1, True, "2"])
def test_profile_rejects_missing_or_invalid_native_evidence(key, bad):
    evidence = dict(calls=2, bytes=20, composed_slots=2, reused_results=8)
    evidence[key] = bad
    with pytest.raises(RuntimeError, match=key):
        profile.require_native_evidence(evidence)


def test_native_evidence_returns_required_counters_without_inventing_values():
    evidence = dict(calls=2, bytes=20, composed_slots=2, reused_results=8)
    assert profile.require_native_evidence({**evidence, "verified": 0}) == evidence


@pytest.mark.parametrize("key,bad", [
    ("SQUASH_GEN2_SLOT_WORKERS", "2"),
    ("BETA_ENGINE_MATCH_WORKERS", "1"),
    ("SQUASH_GEN2_MAX_READERS", "2"),
    ("SQUASH_GEN2_CPP_CANONICAL", "verify"),
    ("SQUASH_GEN2_SERIAL_RESULT_BYTES", "0"),
])
def test_conflicting_runtime_settings_fail_before_benchmark_configuration(monkeypatch, key, bad):
    for name in profile.PROFILE_ENV:
        monkeypatch.delenv(name, raising=False)

    def unexpected():
        pytest.fail("Benchmark configuration should not be called")

    monkeypatch.setattr(profile.bench, "configure_benchmark_runtime", unexpected)
    monkeypatch.setenv(key, bad)
    with pytest.raises(ValueError, match=key):
        profile.configure_profile_runtime()



def test_select_profile_environment_is_explicit_and_checks_before_mutation(monkeypatch):
    for name in profile.PROFILE_ENV:
        # Register a restoration even when the real variable was originally absent.
        monkeypatch.setenv(name, "temporary")
        monkeypatch.delenv(name)
    monkeypatch.setenv("SQUASH_GEN2_MAX_READERS", "2")
    with pytest.raises(ValueError, match="SQUASH_GEN2_MAX_READERS"):
        profile.select_profile_environment()
    assert "SQUASH_GEN2_SLOT_WORKERS" not in profile.os.environ
    monkeypatch.delenv("SQUASH_GEN2_MAX_READERS")
    profile.select_profile_environment()
    assert {name: profile.os.environ[name] for name in profile.PROFILE_ENV} == profile.PROFILE_ENV


def test_inspection_is_partitioned_inside_or_outside_without_double_counting():
    now = [0.0]
    inside = ExclusiveTimes(wall=lambda: now[0], cpu=lambda: now[0] * 0.5)
    outside = ExclusiveTimes(wall=lambda: now[0], cpu=lambda: now[0] * 0.5)
    outside.enabled = True

    def inspect():
        now[0] += 4
        return "observed"

    inspect = profile.split_slot_inspection(inside, outside, inspect)
    assert inspect() == "observed"
    inside.enabled = True
    with inside.measure("slot"):
        now[0] += 3
        assert inspect() == "observed"
        now[0] += 2
    inside.enabled = False
    assert inspect() == "observed"
    slot, other = inside.report(), outside.report()
    assert slot["commands"] == 1 and slot["total_wall_s"] == 9
    assert slot["exclusive"]["slot"]["wall_s"] == 5
    assert slot["exclusive"]["slot inspection inside command"]["wall_s"] == 4
    assert other["commands"] == 2 and other["total_wall_s"] == 8
    assert "slot inspection outside command" not in slot["exclusive"]


@pytest.mark.parametrize("missing", [
    "MatchEngine.simulate", "next schedule", "group resolved history",
    "tour view (inside next-slot)", "outside slot inspection",
])
def test_required_measurements_cannot_silently_disappear(missing):
    labels = ("MatchEngine.simulate", "next schedule", "group resolved history",
              "tour view (inside next-slot)")
    slots = {"exclusive": {label: {"calls": 1} for label in labels if label != missing}}
    outside = {"commands": 0 if missing == "outside slot inspection" else 1}
    with pytest.raises(RuntimeError, match="Missing exercised profile categories"):
        profile.require_observed_categories(slots, outside)


def test_required_measurements_accept_exercised_categories():
    labels = ("MatchEngine.simulate", "next schedule", "group resolved history",
              "tour view (inside next-slot)")
    profile.require_observed_categories(
        {"exclusive": {label: {"calls": 1} for label in labels}}, {"commands": 1},
    )
