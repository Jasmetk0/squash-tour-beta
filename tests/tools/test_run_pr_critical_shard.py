from collections import Counter
from types import SimpleNamespace

from tools.run_pr_critical_shard import CriticalPartition, assign_modules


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
