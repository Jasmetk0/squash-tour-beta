from collections import Counter
from types import SimpleNamespace

from tools.run_pr_critical_shard import CriticalPartition, assign_modules, shared_consumers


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
    plan = assign_modules(modules, 2, measured=measured)
    assert plan == ({"tests/b.py", "tests/a.py"}, {"tests/c.py", "tests/d.py"})
    assert set().union(*plan) == set(modules)
    assert sum(map(len, plan)) == len(modules)

    # A prior measurement for fewer cases must not hide a changed module.
    modules["tests/a.py"] = 11
    assert assign_modules(modules, 2, measured=measured) == (
        {"tests/a.py", "tests/d.py"}, {"tests/b.py", "tests/c.py"},
    )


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
    plan = assign_modules(modules, 3, measured=measured, consumers=groups)
    assert plan == (set("abcd"), {"x"}, {"y"})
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


def test_followup_consumers_join_only_at_a_profitable_complete_case_count():
    modules = Counter({"eight": 2, "scored": 2, "other": 1})
    prices = {"eight": (2, 362.701), "scored": (2, 256.328), "other": (1, 600)}
    items = [SimpleNamespace(nodeid=f"{path}::week[{width}]", fixturenames=["saved_followup_week_two"])
             for path in ("eight", "scored") for width in (52, 80)]
    groups = shared_consumers(items)
    assert groups["saved_followup_week_two"] == {"eight", "scored"}
    assert assign_modules(modules, 2, measured=prices, consumers=groups) == (
        {"eight", "scored"}, {"other"},
    )
    plan = assign_modules(modules, 3, measured=prices, consumers=groups)
    assert all(len(batch) == 1 for batch in plan)
    modules["scored"] = 1
    assert assign_modules(modules, 3, measured=prices, consumers=groups) == (
        {"other"}, {"eight"}, {"scored"},
    )
