"""Runner evidence is diagnostic, privacy bounded and never a speedup by itself."""
import json
import sys

import pytest

from tools import gen2_benchmark_runner as runner
from tools.measure_gen2_runner_reference import compare, digest_identity

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]


def _snapshot(cpu=1.0, hardware=None, stat=None):
    return {"hardware": hardware or {"cpu_models":["synthetic"]},
            "anchors": {name: {"median_wall_s":cpu, "median_cpu_s":cpu}
                        for name in ("python", "zlib", "sqlite")},
            "cgroup_cpu_before":stat, "cgroup_cpu_after":stat}


def test_cgroup_limits_use_tightest_known_ancestor(tmp_path):
    parent = tmp_path / "parent"
    child = parent / "child"
    child.mkdir(parents=True)
    (parent / "cpu.max").write_text("200000 100000")
    (child / "cpu.max").write_text("max 100000")
    (parent / "memory.max").write_text("max")
    (child / "memory.max").write_text("1048576")
    assert runner._limits((child, parent)) == (2.0, 1048576)
    assert runner._limits(()) == (None, None)


def test_same_job_probe_spread_and_throttling_are_reported():
    before = _snapshot(stat={"nr_throttled":2, "throttled_usec":100})
    after = _snapshot(cpu=1.2, stat={"nr_throttled":7, "throttled_usec":300})
    out = runner.assess_runner([{"runner_before":before, "runner_after":after}])
    assert out["hardware_metadata_consistent"] is True
    assert out["probe_spread_pct"]["python"]["median_wall_s"] == pytest.approx(20)
    assert "python_probe_drift" in out["flags"]
    assert "zlib_probe_drift" in out["flags"]
    assert "sqlite_probe_drift" not in out["flags"]
    assert out["cgroup_cpu_deltas"] == [{"nr_throttled":5, "throttled_usec":200}]


def test_missing_or_changed_metadata_does_not_claim_stability():
    report = runner.assess_runner([{"runner_before":_snapshot(), "runner_after":{}}])
    assert report["hardware_metadata_consistent"] is None
    assert "missing_hardware" in report["flags"]
    assert "python_probe_missing" in report["flags"]
    report = runner.assess_runner([{"runner_before":_snapshot(),
                                   "runner_after":_snapshot(hardware={"cpu_models":["other"]})}])
    assert report["hardware_metadata_consistent"] is False
    assert "hardware_metadata_changed" in report["flags"]


def test_safe_probe_cannot_leak_exception_paths(monkeypatch):
    def fail(_):
        raise OSError("private-machine-path")
    monkeypatch.setattr(runner, "probe", fail)
    assert runner.safe_probe() == {"schema":runner.SCHEMA, "error_type":"OSError"}


def test_real_bounded_probe_has_repeat_samples_and_no_directory(tmp_path):
    report = runner.probe(tmp_path)
    assert report["schema"] == runner.SCHEMA
    assert report["hardware"]["python"]
    assert str(tmp_path) not in json.dumps(report)
    for result in report["anchors"].values():
        assert len(result["samples"]) == runner.REPEATS
        assert result["median_wall_s"] > 0
        assert result["median_cpu_s"] > 0
    assert not list(tmp_path.iterdir())


def _reference(sample, wall, identity="same"):
    metrics = {k:wall for k in ("season1_wall_s", "total_wall_s", "slot_commands_s",
                                "child_process_wall_s", "child_process_cpu_s",
                                "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")}
    return dict(schema="gen2.runner_reference.v1", sample=sample, tested_sha="same-source",
                workload={"matches":458}, identity_digest=identity, metrics=metrics)


def test_cross_runner_spread_is_not_a_speedup():
    result = compare([_reference("2", 125), _reference("1", 100)])
    assert result["between_runner_spread"]["total_wall_s"]["spread_pct"] == 25
    assert "not an engine optimization" in result["interpretation"]


@pytest.mark.parametrize("key", ["tested_sha", "identity_digest", "workload"])
def test_cross_runner_comparison_refuses_nonidentical_inputs(key):
    a, b = _reference("1", 100), _reference("2", 120)
    b[key] = "different"
    with pytest.raises(RuntimeError, match=key):
        compare([a,b])


def test_identity_digest_does_not_depend_on_mapping_insertion_order():
    assert digest_identity({"a":1, "b":[2,3]}) == digest_identity({"b":[2,3], "a":1})
    assert digest_identity({"a":1}) != digest_identity({"a":2})


def test_early_counterbalanced_order_reports_all_legs_and_arm_medians(tmp_path, monkeypatch):
    from tools import measure_gen2_feeder_source_reuse_20261222 as measure

    expected = iter([("A", 10), ("B", 9), ("B", 11), ("A", 14)])
    fields = ("topology_builds", "topology_build_s", "slot_topology_build_s",
              "slot_commands_s", "season1_wall_s", "total_wall_s", "total_cpu_s",
              "s1_entry_s", "s1_draw_s", "s1_slot_s", "s1_confirm_s", "s1_transition_s",
              "cold_reopen_s", "audit_checkpoint_s", "peak_rss_mb")

    def leg(path, sha, label):
        want, wall = next(expected)
        assert label == want
        values = {k:wall for k in fields}
        values.update(label=label, slot_commands=42,
                      slot_topology_builds=100 if label=="A" else 60,
                      runner_before=_snapshot(), runner_after=_snapshot())
        return {"identity":{"same":1}, "metrics":values}

    monkeypatch.setattr(measure, "leg", leg)
    output = tmp_path / "out.json"
    monkeypatch.setattr(sys, "argv", ["measure", "--base", str(tmp_path), "--candidate", str(tmp_path),
                                     "--base-sha", "a", "--candidate-sha", "b", "--order", "ABBA",
                                     "--output", str(output)])
    measure.main()
    out = json.loads(output.read_text())
    assert out["order"] == "ABBA" and len(out["legs"]) == 4
    assert out["comparison"]["total_wall_s"]["baseline"] == 12
    assert out["comparison"]["total_wall_s"]["candidate"] == 10
    assert out["comparison"]["total_wall_s"]["change_pct"] == pytest.approx(-100/6)
