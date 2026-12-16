"""Regression cases for offline cost evidence and complete critical discovery."""

import json
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools import critical_costs as costs
from tools.run_pr_critical_shard import (
    EARTH_AUDIT,
    REQUIRED_EARTH_CASES,
    SHARED_SETUP_SECONDS,
    CriticalPartition,
    matching_costs,
    module_ids_digest,
    read_weights,
)

pytestmark = pytest.mark.pr_critical


def test_default_collection_includes_tools_and_backend(pytestconfig):
    assert {"tests", "tools/tests"} <= set(pytestconfig.getini("testpaths"))


def test_audit_rejects_a_missing_root_and_each_same_count_earth_case_replacement():
    def audit(nodes):
        plugin = CriticalPartition(partition=0, partitions=1, audit=True)
        session = SimpleNamespace(items=[SimpleNamespace(nodeid=node) for node in nodes])
        plugin.pytest_collection_finish(session)
        return plugin.selection_size

    cases = [EARTH_AUDIT + "::" + case for case in sorted(REQUIRED_EARTH_CASES)]
    assert len(cases) == 17
    extra = EARTH_AUDIT + "::test_new_case"
    assert audit([extra, *reversed(cases)]) == 18
    with pytest.raises(RuntimeError, match="Missing reviewed tool cases"):
        audit(["tests/api/test_flow.py::test_restore"])
    for index in range(len(cases)):
        changed = cases.copy()
        changed[index] = extra
        with pytest.raises(RuntimeError, match="Missing reviewed tool cases"):
            audit(changed)


def planned():
    nodes = [EARTH_AUDIT + "::" + case for case in sorted(REQUIRED_EARTH_CASES)]
    runner = CriticalPartition(partition=0, partitions=1, audit=True)
    runner.pytest_collection_finish(SimpleNamespace(items=[SimpleNamespace(nodeid=n) for n in nodes]))
    return runner


@pytest.mark.parametrize("damage", ["remove", "order", "rename", "replace"])
def test_a_late_collection_hook_cannot_change_a_published_plan(damage):
    runner = planned()
    items = runner.session.items
    runner.pytest_runtestloop(runner.session)
    if damage == "remove":
        items.pop()
    elif damage == "order":
        items.reverse()
    elif damage == "rename":
        items[-1].nodeid = EARTH_AUDIT + "::test_substituted"
    else:
        items[-1] = SimpleNamespace(nodeid=items[-1].nodeid)
    with pytest.raises(RuntimeError, match="after planning"):
        runner.pytest_runtestloop(runner.session)
    with pytest.raises(RuntimeError, match="after planning"):
        runner.checked_result(pytest.ExitCode.OK, None)


def test_partial_or_mismatched_selection_cannot_publish_even_if_items_are_restored(tmp_path):
    runner = planned()
    event = {"kind": "selection", "node_ids": runner.planned_ids}
    path = tmp_path / "events.jsonl"
    path.write_text(json.dumps(event) + "\n", encoding="utf-8")
    assert runner.checked_result(pytest.ExitCode.OK, tmp_path) == 0
    assert runner.checked_result(pytest.ExitCode.NO_TESTS_COLLECTED, tmp_path) == 5
    for bad in ([], [event, event], [event | {"node_ids": runner.planned_ids[::-1]}]):
        path.write_text("".join(json.dumps(row) + "\n" for row in bad), encoding="utf-8")
        with pytest.raises(RuntimeError, match="Recorded selection"):
            runner.checked_result(pytest.ExitCode.OK, tmp_path)


def test_empty_partition_and_missing_planner_are_distinct():
    runner = CriticalPartition(partition=1, partitions=2, audit=False)
    with pytest.raises(RuntimeError, match="did not receive"):
        runner.checked_result(pytest.ExitCode.OK, None)
    assert runner.checked_result(pytest.ExitCode.TESTS_FAILED, None) == 1
    hook = SimpleNamespace(pytest_deselected=lambda **_: None)
    session = SimpleNamespace(items=[SimpleNamespace(nodeid="a::x")], config=SimpleNamespace(hook=hook))
    runner.pytest_collection_finish(session)
    assert runner.selection_size == 1 and not session.items
    assert runner.checked_result(pytest.ExitCode.NO_TESTS_COLLECTED, None) == 0


def test_planned_item_must_start_once_in_the_same_order():
    hook = SimpleNamespace(pytest_deselected=lambda **_: None)
    items = [SimpleNamespace(nodeid="a::one"), SimpleNamespace(nodeid="a::two")]
    session = SimpleNamespace(items=items, config=SimpleNamespace(hook=hook))
    runner = CriticalPartition(partition=0, partitions=1, audit=False)
    runner.pytest_collection_finish(session)
    runner.pytest_runtestloop(session)
    with pytest.raises(RuntimeError, match="Incomplete critical"):
        runner.checked_result(pytest.ExitCode.OK, None)
    with pytest.raises(RuntimeError, match="planned items"):
        runner.pytest_runtest_protocol(items[1])
    items[0].nodeid = "a::replacement"
    with pytest.raises(RuntimeError, match="planned IDs"):
        runner.pytest_runtest_protocol(items[0])
    items[0].nodeid = "a::one"
    for item in items:
        runner.pytest_runtest_protocol(item)
    with pytest.raises(RuntimeError, match="Incomplete critical"):
        runner.checked_result(pytest.ExitCode.OK, None)
    with pytest.raises(RuntimeError, match="teardown order"):
        runner.pytest_runtest_logreport(SimpleNamespace(when="teardown", nodeid="a::two"))
    for item in items:
        runner.pytest_runtest_logreport(SimpleNamespace(when="call", nodeid=item.nodeid))
        runner.pytest_runtest_logreport(SimpleNamespace(when="teardown", nodeid=item.nodeid))
    assert runner.checked_result(pytest.ExitCode.OK, None) == 0
    with pytest.raises(RuntimeError, match="planned items"):
        runner.pytest_runtest_protocol(items[-1])


def test_duplicate_ids_and_no_original_collection_are_failures():
    hook = SimpleNamespace(pytest_deselected=lambda **_: None)
    session = SimpleNamespace(items=[], config=SimpleNamespace(hook=hook))
    runner = CriticalPartition(partition=0, partitions=1, audit=False)
    runner.pytest_collection_finish(session)
    with pytest.raises(RuntimeError, match="Empty original"):
        runner.checked_result(pytest.ExitCode.NO_TESTS_COLLECTED, None)
    session.items.extend([SimpleNamespace(nodeid="a::one")] * 2)
    with pytest.raises(RuntimeError, match="Duplicate critical"):
        runner.pytest_collection_finish(session)


def test_reviewed_cost_hints_round_trip(tmp_path):
    hints = {"tests/api.py": (2, 1.125, module_ids_digest(["tests/api.py::test[ž]", "tests/api.py::test[0]"]))}
    path = tmp_path / "weights.json"
    costs.write_hints(path, [{"run": 123}], hints)
    assert read_weights(path) == hints


@pytest.mark.parametrize("value", [
    [True, 1, "1" * 64], [0, 1, "1" * 64], [1, False, "1" * 64],
    [1, float("nan"), "1" * 64], [1, float("inf"), "1" * 64],
    [1, 1, ["a"] * 64], [1, 0, "1" * 64], [1, 1, "xyz"], [1, 1, "q" * 64],
])
def test_bad_hint_is_an_error(tmp_path, value):
    path = tmp_path / "weights.json"
    path.write_text(json.dumps({"schema_version": 2, "measurements": {"file": value}}), encoding="utf-8")
    with pytest.raises(ValueError):
        read_weights(path)


@pytest.mark.parametrize("version, fields", [("2.0", "valid"), ("2", "empty"), ("2", "duplicate")])
def test_bad_structure_does_not_silently_change_calibration(tmp_path, version, fields):
    path = tmp_path / "weights.json"
    entry = '"a":' + json.dumps([1, 1, "a" * 64])
    data = {"valid": entry, "empty": "", "duplicate": entry + "," + entry}
    path.write_text('{"schema_version":' + version + ',"measurements":{' + data[fields] + '}}', encoding="utf-8")
    with pytest.raises(ValueError):
        read_weights(path)


def test_same_count_different_node_or_order_falls_back_without_removing_cases():
    nodes = ["a::test[1]", "a::test[2]"]
    hints = {"a": (2, 500.0, module_ids_digest(nodes))}
    assert matching_costs({"a": nodes}, hints) == {"a": (2, 500.0)}
    assert not matching_costs({"a": nodes[::-1]}, hints)
    changed = ["a::test[1]", "a::test[3]"]
    assert not matching_costs({"a": changed}, hints)
    original = changed + ["b::test", "c::test"]
    shards = []
    for index in range(2):
        plugin = CriticalPartition(partition=index, partitions=2, audit=False, weights=hints)
        session = SimpleNamespace(
            items=[SimpleNamespace(nodeid=n) for n in original],
            config=SimpleNamespace(hook=SimpleNamespace(pytest_deselected=lambda **_: None)),
        )
        plugin.pytest_collection_finish(session)
        shards.append([item.nodeid for item in session.items])
    assert shards == [changed, original[2:]]


def fixture(name="prepared_slots", elapsed=2):
    return {"kind": "fixture_setup", "scope": "session", "seconds": elapsed,
            "fixture": f"tests/api/conftest.py:31::{name}"}


def report(phase="setup", elapsed=3):
    return {"kind": "phase", "phase": phase, "node_id": "a::test", "seconds": elapsed}


def test_only_outer_session_setup_is_charged():
    events = [fixture("prepared_slots_w52", 1.99), fixture(), report(), report("call", 5)]
    totals, charges = costs.shard_costs(
        events, {"phase_seconds": {"setup": 3, "call": 5}}, {"prepared_slots": {"a"}},
    )
    assert totals == {"a": 8}
    assert charges == {"prepared_slots": ("a", 2)}


@pytest.mark.parametrize("events", [
    [fixture(), fixture(), report()], [fixture(), report("call")],
    [fixture(elapsed=4), report()], [fixture(elapsed=-1), report()],
    [fixture(elapsed=float("nan")), report()], [fixture(), report(elapsed=6)],
    [report()], [report(), fixture()], [fixture() | {"scope": "function"}, report()],
    [fixture() | {"fixture": "other.py:1::prepared_slots"}, report()],
    [fixture(), report() | {"node_id": "other::case"}],
])
def test_unattributable_setup_or_corrupted_times_do_not_become_weights(events):
    with pytest.raises(ValueError):
        costs.shard_costs(events, {"phase_seconds": {"setup": 3}}, {"prepared_slots": {"a"}})


def test_training_uses_matching_case_identities_and_never_charges_a_shared_seed_twice():
    groups = {"prepared_slots": {"a", "b"}}
    reference = costs.Capture(
        {"a": costs.Module(2, "aa", 0, 52), "b": costs.Module(1, "bb", 1, 56),
         "c": costs.Module(1, "cc", 1, 100)}, {"prepared_slots": [("a", 42), ("b", 41)]},
    )
    other = costs.Capture(
        {"a": costs.Module(2, "aa", 0, 55), "b": costs.Module(1, "different", 0, 99)},
        {"prepared_slots": [("a", 41)]},
    )
    hints = costs.calibrate(reference, [reference, other], groups)
    charge = SHARED_SETUP_SECONDS["prepared_slots"]
    assert hints == {"a": (2, 12 + charge, "aa"), "b": (1, 15 + charge, "bb"), "c": (1, 100, "cc")}
    assert costs.observed_load(reference)["phases_s"] == 208
    assert costs.replay(reference, 2, hints, groups) == {
        "cases": 4, "matched": 3, "phases_s": 166.5, "maximum_s": 100,
        "loads_s": [100, 66.5], "stddev_s": 16.75,
    }


def telemetry(root, label, nodes, partition=None):
    path = root / f"pytest-{label}-attempt-1"
    path.mkdir()
    execution = partition is not None
    phases = {"setup": 1, "call": 2, "teardown": 3} if execution else {}
    summary = {
        "schema_version": 1, "pr_head_sha": "a" * 40, "partition": partition,
        "partitions": 2, "selected_cases": len(nodes), "exit_code": 0,
        "mode": "execution" if execution else "collection",
        "ci": {"run_id": "11", "run_attempt": "1", "sha": "b" * 40},
        "cases_with_teardown_report": len(nodes) if execution else 0,
        "phase_seconds": phases, "python": "3.11.18",
    }
    rows = [{"kind": "selection", "node_ids": nodes}]
    for phase, value in phases.items():
        rows.append(dict(report(phase, value), node_id=nodes[0], outcome="passed", xfail=False))
    (path / "summary.json").write_text(json.dumps(summary), encoding="utf-8")
    (path / "events.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    return path


def archive(root: Path):
    results = {"test.py::one": "passed", "other.py::two": "passed"}
    telemetry(root, "collection", list(results))
    first = telemetry(root, "shard-0", ["test.py::one"], 0)
    telemetry(root, "shard-1", ["other.py::two"], 1)
    output = root / "critical-results-attempt-1"
    output.mkdir()
    raw = json.dumps(results, sort_keys=True, separators=(",", ":")).encode()
    (output / "results.json").write_bytes(raw)
    pin = {
        "run": 11, "attempt": 1, "head": "a" * 40, "checkout": "b" * 40, "shards": 2,
        "environment": {"python": "3.11.18"}, "results_sha256": sha256(raw).hexdigest(),
        "input_sha256": costs.capture_digest(root),
    }
    return first / "events.jsonl", pin


def inflate_call(events):
    original = events.read_text(encoding="utf-8")
    assert '"seconds": 2' in original
    events.write_text(original.replace('"seconds": 2', '"seconds": 20'), encoding="utf-8")


@pytest.mark.parametrize("fault", ["wrong_checkout", "environment", "head", "attempt", "timing", "missing", "extra", "result"])
def test_changed_or_partial_telemetry_cannot_calibrate(tmp_path, fault):
    events, pin = archive(tmp_path)
    assert costs.read_capture(tmp_path, pin, {}).exclusive() == {"test.py": 6, "other.py": 6}
    inject = {
        "wrong_checkout": lambda: pin.update(checkout="c" * 40),
        "environment": lambda: pin["environment"].update(python="3.11.16"),
        "head": lambda: pin.update(head="d" * 40),
        "attempt": lambda: pin.update(attempt=2),
        "timing": lambda: inflate_call(events),
        "missing": events.unlink,
        "extra": (tmp_path / "pytest-shard-1-attempt-2").mkdir,
        "result": lambda: pin.update(results_sha256="0" * 64),
    }
    inject[fault]()
    with pytest.raises(ValueError):
        costs.read_capture(tmp_path, pin, {})


def test_retained_forecast_rejects_replaced_case_ids_setup_and_same_total_costs(tmp_path):
    modules = {"a": costs.Module(2, "aa", 0, 5), "b": costs.Module(1, "bb", 0, 4)}
    data = costs.Capture(modules, {"prepared_slots": [["a", 3]]})
    samples, replay = tmp_path / "module-samples.jsonl", tmp_path / "replay.json"
    costs.write_samples(samples, {11: data})
    replay.write_text(json.dumps({11: {"setups": data.setups, "observed": costs.observed_load(data)}}), encoding="utf-8")
    keys = {p.name: sha256(p.read_bytes()).hexdigest() for p in (samples, replay)}
    study = {"captures": [{"run": 11}], "retained_sha256": keys}
    assert costs.replay_samples(tmp_path, study) == {11: data}
    for path, old, new in [
        (samples, b'"aa"', b'"cc"'), (samples, b'"cases":2', b'"cases":1'),
        (samples, b'[0,5]', b'[0,4]'), (replay, b'["a", 3]', b'["a", 2]'),
    ]:
        original = path.read_bytes()
        assert old in original
        if old == b'[0,5]':
            path.write_bytes(original.replace(new, old).replace(old, new, 1))
        else:
            path.write_bytes(original.replace(old, new))
        with pytest.raises(ValueError, match="Unreviewed retained"):
            costs.replay_samples(tmp_path, study)
        path.write_bytes(original)


def test_training_and_reference_are_unambiguous_before_reading_any_archive(tmp_path):
    study = {"captures": [{"run": 1}, {"run": 2}], "training": [1], "reference": 2}
    costs.validate_sources(study)
    for partial in (
        {"captures": []}, {"captures": [{"run": 1}, {"run": 1}]}, {"captures": [{"run": True}]},
        {"training": []}, {"training": [1, 1]}, {"training": [False]}, {"training": [1.0]},
        {"training": "1"}, {"training": [0]}, {"training": [3]},
        {"reference": True}, {"reference": 1.0}, {"reference": -1}, {"reference": 3},
    ):
        for samples in (True, False):
            with pytest.raises(ValueError):
                costs.load_captures(SimpleNamespace(root=tmp_path, samples=samples), study | partial, {})
