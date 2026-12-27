from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools import run_pr_critical_shard as planner
from tools.run_pr_critical_shard import (
    CriticalPartition, REVIEWED_SPLIT_CASES, assign_modules, placement_units, shared_consumers,
)


def test_partition_plan_is_deterministic_disjoint_and_keeps_modules_whole():
    modules = Counter({"tests/heavy.py": 50, "tests/light.py": 1, "tests/mid.py": 10, "tests/other.py": 3})
    plan = assign_modules(modules, 3)
    assert plan == assign_modules(Counter(dict(reversed(list(modules.items())))), 3)
    assert set().union(*plan) == set(modules)
    assert sum(map(len, plan)) == len(modules)
    assert {"tests/heavy.py"} in plan
    assert assign_modules(Counter({"tests/only.py": 2}), 3) == ({"tests/only.py"}, set(), set())


def test_each_pytest_partition_emits_only_its_original_items():
    nodeids = ["tests/a.py::test_a[1]", "tests/a.py::test_a[2]", "tests/b.py::test_b"]
    combined = []
    for partition in range(2):
        deselected = []
        hook = SimpleNamespace(pytest_deselected=lambda *, items: deselected.extend(items))
        items = [SimpleNamespace(nodeid=nodeid) for nodeid in nodeids]
        session = SimpleNamespace(items=items, config=SimpleNamespace(hook=hook))
        runner = CriticalPartition(partition=partition, partitions=2, audit=False)
        runner.pytest_collection_finish(session)
        assert runner.selection_size == len(nodeids)
        combined.extend(item.nodeid for item in session.items)
        assert sorted(item.nodeid for item in [*session.items, *deselected]) == sorted(nodeids)
    assert sorted(combined) == sorted(nodeids)


def test_measured_cost_balances_modules_and_preserves_every_case():
    modules = Counter({"tests/a.py": 10, "tests/b.py": 1, "tests/c.py": 1, "tests/d.py": 1})
    measured = {"tests/a.py": (10, 0.1), "tests/b.py": (1, 8.0), "tests/c.py": (1, 7.0)}
    loads = []
    plan = assign_modules(modules, 2, measured=measured, estimated_loads=loads)
    assert plan == ({"tests/b.py", "tests/a.py"}, {"tests/c.py", "tests/d.py"})
    assert loads == pytest.approx([8.1, 8.0])
    assert set().union(*plan) == set(modules)
    assert sum(map(len, plan)) == len(modules)

    # A prior measurement for fewer cases must not hide a changed module.
    modules["tests/a.py"] = 11
    assert assign_modules(modules, 2, measured=measured) == (
        {"tests/a.py", "tests/d.py"}, {"tests/b.py", "tests/c.py"},
    )


def test_ordinary_template_timings_keep_the_heavy_seed_module_whole():
    path = Path(planner.__file__).with_name("fast_ci_observed_module_seconds.json")
    weights = json.loads(path.read_text(encoding="utf-8"))
    observed = weights["ordinary_template_calibration"]
    measurements = weights["measurements"]
    sources = observed["sources"]
    assert len({s["run"] for s in sources}) == len(sources) == 2
    modules = Counter()
    for module, samples in observed["observations"].items():
        count, estimate = measurements[module]
        assert type(count) is int and count > 0
        assert len(samples) == len(sources)
        assert all(type(index) is int and index >= 0 and seconds > 0 for index, seconds in samples)
        mean = sum(seconds for _, seconds in samples) / len(samples)
        assert estimate == pytest.approx(mean, abs=0.000501)
        modules[module] = count

    seed = "tests/api/test_gen2_ordinary_template_seed_execution.py"
    assert modules[seed] == 44
    assert seed not in REVIEWED_SPLIT_CASES
    # In a smaller synthetic matrix, the other modules must not queue behind
    # the long-running seed family. Case counts still drive the fallback.
    loads = []
    plan = assign_modules(modules, 3, measured=measurements, estimated_loads=loads)
    assert plan[0] == {seed}
    assert loads[0] == measurements[seed][1]
    assert set().union(*plan) == set(modules)
    assert sum(map(len, plan)) == len(modules)
    modules[seed] += 1
    assign_modules(modules, 1, measured=measurements, estimated_loads=loads)
    others = sum(measurements[module][1] for module in modules if module != seed)
    assert loads == pytest.approx([others + modules[seed]])


def test_measured_session_seeds_share_a_runner_without_combining_unrelated_modules():
    items = [
        SimpleNamespace(nodeid=f"{path}::case", fixturenames=["prepared", "storage_fault_seed"])
        for path in ("a", "b", "c", "d")
    ]
    items.append(SimpleNamespace(nodeid="other::case", fixturenames=["prepared"]))
    groups = shared_consumers(items)
    assert groups["storage_fault_seed"] == set("abcd")
    assert groups["prepared_slots"] == set()
    modules = Counter("abcdxy")
    measured = {path: (1, 80 if path in "abcd" else 190) for path in modules}
    loads = []
    plan = assign_modules(modules, 3, measured=measured, consumers=groups, estimated_loads=loads)
    assert {frozenset(group) for group in plan} == {frozenset("abcd"), frozenset("x"), frozenset("y")}
    from tools.run_pr_critical_shard import SHARED_SETUP_SECONDS
    by_group = dict(zip(map(frozenset, plan), loads, strict=True))
    assert by_group == pytest.approx({
        frozenset("abcd"): 320 - 3 * SHARED_SETUP_SECONDS["storage_fault_seed"],
        frozenset("x"): 190, frozenset("y"): 190,
    })
    assert plan == assign_modules(
        Counter("yxdcba"), 3, measured=measured, consumers=shared_consumers(reversed(items)),
    )


def test_oversized_or_overlapping_fixture_groups_never_drop_or_repeat_modules():
    modules = Counter("abcd")
    measured = {path: (1, 100) for path in modules}
    overlap = {"prepared_slots": set("ab"), "storage_fault_seed": set("bcd")}
    assert assign_modules(modules, 2, measured=measured, consumers=overlap) == (
        set("ab"), set("cd"),
    )
    separated = assign_modules(modules, 4, measured=measured, consumers=overlap)
    assert separated == ({"a"}, {"b"}, {"c"}, {"d"})


def test_partial_fixture_selection_preserves_the_original_items_and_order():
    paths = ["b", "a", "a", "c", "d"]
    items = [
        SimpleNamespace(nodeid=f"{path}::case{number}", fixturenames=["prepared_slots"] if path in "ab" else [])
        for number, path in enumerate(paths)
    ]
    measured = {path: (count, 70) for path, count in Counter(paths).items()}
    output = []
    for partition in range(2):
        hook = SimpleNamespace(pytest_deselected=lambda **kwargs: None)
        session = SimpleNamespace(items=items.copy(), config=SimpleNamespace(hook=hook))
        runner = CriticalPartition(partition=partition, partitions=2, audit=False, measured=measured)
        runner.pytest_collection_finish(session)
        output.append(session.items)
    assert output == [items[:3], items[3:]]


def test_changed_case_count_prevents_obsolete_setup_discount():
    modules = Counter({"a": 90, "b": 1, "c": 1, "d": 1})
    prices = {path: (1, 80) for path in modules}
    groups = {"prepared_slots": {"a", "b"}}
    assert assign_modules(modules, 2, measured=prices, consumers=groups) == (
        {"a", "d"}, {"b", "c"},
    )


@pytest.mark.parametrize("damage", ["none", "same count different ID", "different order", "different plan"])
def test_reference_plan_is_checked_before_shard_deselection(damage):
    nodes = ["tests/a.py::test_a[1]", "tests/a.py::test_a[2]", "tests/b.py::test_b"]
    def session(ids, deselected):
        items = [SimpleNamespace(nodeid=node) for node in ids]
        hook = SimpleNamespace(pytest_deselected=lambda *, items: deselected.extend(items))
        return SimpleNamespace(items=items, config=SimpleNamespace(hook=hook))

    audited = CriticalPartition(partition=0, partitions=2, audit=True)
    audited.pytest_collection_finish(session(nodes, []))
    runner = CriticalPartition(partition=0, partitions=2, audit=False)
    digests = audited.partition_node_sha256.copy()
    if damage == "different plan":
        digests[0] = "0" * 64
    runner.require_collection_plan(audited.partition_counts, digests)
    changed = nodes.copy()
    if damage == "same count different ID":
        changed[0] = "tests/a.py::test_replacement"
    elif damage == "different order":
        changed[:2] = reversed(changed[:2])
    deselected = []
    actual = session(changed, deselected)
    if damage == "none":
        runner.pytest_collection_finish(actual)
        assert sorted(item.nodeid for item in [*actual.items, *deselected]) == sorted(nodes)
        assert runner.partition_node_sha256 == audited.partition_node_sha256
    else:
        with pytest.raises(ValueError, match="before test execution"):
            runner.pytest_collection_finish(actual)
        assert not deselected
        assert [item.nodeid for item in actual.items] == changed



def _reviewed_case_items():
    module, nodes = next(iter(REVIEWED_SPLIT_CASES.items()))
    return module, [
        SimpleNamespace(nodeid=node, fixturenames=["request", "tmp_path_factory", "tmp_path", "width"])
        for node in sorted(nodes)
    ]


def _session(items, deselected):
    hook = SimpleNamespace(pytest_deselected=lambda *, items: deselected.extend(items))
    return SimpleNamespace(items=items.copy(), config=SimpleNamespace(hook=hook))


def test_reviewed_isolated_cases_split_without_reordering_or_replacing_nodes(monkeypatch):
    monkeypatch.setattr(planner, "reviewed_split_source_matches", lambda module: True)
    module, items = _reviewed_case_items()
    ordinary = [SimpleNamespace(nodeid=f"tests/ordinary.py::test_case[{i}]") for i in range(2)]
    items = [items[0], ordinary[0], items[1], ordinary[1]]
    measured = {items[0].nodeid: (1, 458.475), items[2].nodeid: (1, 536.775),
                module: (2, 995.25), "tests/ordinary.py": (2, 3.0)}
    audited = CriticalPartition(partition=0, partitions=2, audit=True, measured=measured)
    audit_session = _session(items, [])
    audited.pytest_collection_finish(audit_session)
    assert audit_session.items == items
    combined = []
    for partition in range(2):
        deselected = []
        session = _session(items, deselected)
        runner = CriticalPartition(partition=partition, partitions=2, audit=False, measured=measured)
        runner.require_collection_plan(audited.partition_counts, audited.partition_node_sha256)
        runner.pytest_collection_finish(session)
        assert sum(item.nodeid.startswith(module + "::") for item in session.items) == 1
        assert session.items == [item for item in items if item in session.items]
        assert sorted(item.nodeid for item in [*session.items, *deselected]) == sorted(
            item.nodeid for item in items
        )
        combined.extend(item.nodeid for item in session.items)
    assert sorted(combined) == sorted(item.nodeid for item in items)


@pytest.mark.parametrize("damage", ["legacy", "unknown_fixture", "shared_seed", "missing_tmp_path",
                                   "missing_weight", "zero_weight", "changed_node", "extra_node",
                                   "partial_selection", "source_changed"])
def test_split_falls_back_to_whole_module_when_reviewed_assumptions_change(damage, monkeypatch):
    monkeypatch.setattr(planner, "reviewed_split_source_matches", lambda module: damage != "source_changed")
    module, items = _reviewed_case_items()
    measured = {item.nodeid: (1, 500.0) for item in items}
    if damage == "legacy":
        measured = None
    elif damage == "unknown_fixture":
        items[0].fixturenames.append("some_new_fixture")
    elif damage == "shared_seed":
        items[0].fixturenames.append("prepared_slots")
    elif damage == "missing_tmp_path":
        items[0].fixturenames.remove("tmp_path")
    elif damage == "missing_weight":
        measured.pop(items[0].nodeid)
    elif damage == "zero_weight":
        measured[items[0].nodeid] = (1, 0)
    elif damage == "changed_node":
        items[0].nodeid = module + "::test_unreviewed"
    elif damage == "extra_node":
        items.append(SimpleNamespace(nodeid=module + "::test_new", fixturenames=["tmp_path"]))
    elif damage == "partial_selection":
        items.pop()
    assert placement_units(items, measured) == {item.nodeid: module for item in items}



def test_split_source_pin_refuses_changed_or_missing_bytes(tmp_path, monkeypatch):
    module = str(tmp_path / "test_split.py")
    content = b"# exact reviewed source\n"
    monkeypatch.setattr(planner, "REVIEWED_SPLIT_SHA256", {module: sha256(content).hexdigest()})
    assert not planner.reviewed_split_source_matches(module)
    path = tmp_path / "test_split.py"
    path.write_bytes(content)
    assert planner.reviewed_split_source_matches(module)
    path.write_bytes(content + b"# changed\n")
    assert not planner.reviewed_split_source_matches(module)
