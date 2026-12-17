"""Contract tests for the manually invoked scoped collection candidate."""

from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

import pytest

from tools import fast_ci_scoped_plan as scoped


@pytest.fixture
def sample(tmp_path, monkeypatch):
    root = tmp_path / "checkout"
    root.mkdir()
    (root / "tests").mkdir()
    tracked = frozenset({"tests/test_alpha.py", "tests/test_beta.py"})
    for module in tracked:
        (root / module).touch()
    monkeypatch.chdir(root)
    nodes = {
        "tests/test_alpha.py::test_order[1]", "tests/test_alpha.py::test_order[2]",
        "tests/test_beta.py::test_behavior",
    }

    def check_collection(actual):
        if not nodes.issubset(actual):
            raise ValueError("Missing frozen witness")

    monkeypatch.setattr(scoped, "check_collection", check_collection)
    identity = {"checkout": "a" * 40, "action": {"run": "12", "attempt": 1}}
    plan = {"schema": scoped.SCHEMA, "identity": identity.copy(),
            "shards": [{"nodes": sorted(nodes)[:2], "collection": "b" * 64},
                       {"nodes": sorted(nodes)[2:], "collection": "c" * 64}]}
    return tmp_path / "plan.json", plan, identity, tracked


def load(sample, checksum=None):
    path, _, identity, tracked = sample
    return scoped.read_plan(path, checksum or scoped.digest(path.read_bytes()),
                            identity=identity, partitions=2, tracked=tracked)


def test_scoped_plan_round_trip_checks_digest_and_never_replaces_plan(sample):
    path, plan, _, _ = sample
    checksum = scoped.write_plan(path, plan)
    assert load(sample, checksum) == plan
    with pytest.raises(FileExistsError):
        scoped.write_plan(path, plan)
    with pytest.raises(ValueError, match="size or checksum"):
        load(sample, "0" * 64)
    path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match="not canonical"):
        load(sample)



def test_partial_retry_can_use_only_the_explicit_successful_producer_attempt(sample):
    path, plan, identity, tracked = sample
    checksum = scoped.write_plan(path, plan)
    retry = {**identity, "action": {**identity["action"], "attempt": 2}}

    def read(bound_identity, producer=None):
        return scoped.read_plan(path, checksum, identity=bound_identity, partitions=2, tracked=tracked,
                                producer_attempt=producer)

    with pytest.raises(ValueError, match="different checkout, run, attempt or environment"):
        read(retry)
    assert read(retry, "1") == plan
    for invalid in ("01", "0", "3", "2"):
        with pytest.raises(ValueError):
            read(retry, invalid)
    with pytest.raises(ValueError, match="different checkout, run, attempt or environment"):
        read({**retry, "action": {**retry["action"], "run": "13"}}, "1")
    with pytest.raises(ValueError, match="Invalid producer attempt"):
        read({**retry, "action": None}, "1")


@pytest.mark.parametrize(("field", "value"), [
    ("checkout", "0" * 40), ("action", {"run": "99", "attempt": 1}),
    ("action", {"run": "12", "attempt": 2}), ("action", {"run": "12", "attempt": True}),
    ("settings", "new"), ("lock", "new"), ("image", "new"), ("installed", "new"),
])
def test_scoped_plan_cannot_cross_identity(sample, field, value):
    path, plan, _, _ = sample
    plan["identity"][field] = value
    checksum = scoped.write_plan(path, plan)
    with pytest.raises(ValueError, match="different checkout, run, attempt or environment"):
        load(sample, checksum)


@pytest.mark.parametrize(("change", "error"), [
    ("duplicate", "Duplicated"), ("split", "splits a pytest module"),
    ("absent", "Missing frozen witness"), ("untracked", "not a regular tracked"),
    ("symlink", "not a regular tracked"), ("path", "Non-canonical"),
    ("option", "Unexpected scoped test module path"),
])
def test_scoped_plan_checks_witness_whole_tracked_regular_modules(sample, change, error):
    path, plan, _, _ = sample
    nodes = plan["shards"][0]["nodes"]
    if change == "duplicate":
        nodes.append(nodes[0])
    elif change == "split":
        plan["shards"][1]["nodes"].append(nodes.pop())
    elif change == "absent":
        nodes.pop()
    elif change == "untracked":
        Path("tests/test_untracked.py").touch()
        nodes.append("tests/test_untracked.py::test_untracked")
    elif change == "symlink":
        # A tracked regular file cannot be substituted by a symlink.
        host = Path("tests/test_alpha.py")
        host.unlink()
        host.symlink_to("test_beta.py")
    elif change == "path":
        nodes.append("tests/nested/../test_alpha.py::test_order[3]")
    else:
        nodes.append("-any.py::test_any")
    checksum = scoped.write_plan(path, plan)
    with pytest.raises(ValueError, match=error):
        load(sample, checksum)


@pytest.mark.parametrize("difference", ["order", "marker", "fixture", "provider", "collection failure"])
def test_scoped_partition_rejects_changed_discovery_before_test_cases(difference):
    def item(name, fixtures=None, markers=("pr_critical",), provider=None):
        def seed():
            return 15

        fixtures = ["seed"] if fixtures is None else fixtures
        definitions = [SimpleNamespace(baseid=provider or "tests", scope="module", func=seed)]
        return SimpleNamespace(
            nodeid=f"tests/test_alpha.py::{name}", fixturenames=fixtures,
            _fixtureinfo=SimpleNamespace(name2fixturedefs={"seed": definitions}),
            iter_markers=lambda: [SimpleNamespace(name=marker) for marker in markers],
        )

    full = [item("test_one"), item("test_two")]
    plan = scoped.build_plan({"valid": True}, full, [{"tests/test_alpha.py"}])
    shard = scoped.ScopedPartition(plan, 0)
    shard.started = scoped.perf_counter()
    good = SimpleNamespace(items=full, testsfailed=0)
    shard.pytest_runtestloop(good)
    assert shard.checked
    shard.checked = False
    if difference == "order":
        changed = list(reversed(full))
    elif difference == "marker":
        changed = [item("test_one", markers=("pr_critical", "skipif")), full[1]]
    elif difference == "fixture":
        changed = [item("test_one", fixtures=[]), full[1]]
    elif difference == "provider":
        changed = [item("test_one", provider="tests/test_alpha.py"), full[1]]
    else:
        changed = full
    with pytest.raises(ValueError, match="differs from"):
        shard.pytest_runtestloop(SimpleNamespace(items=changed, testsfailed=int(difference == "collection failure")))
    assert not shard.checked


@pytest.mark.parametrize("selection_matches", [True, False])
def test_real_pytest_never_starts_fixture_if_scoped_collection_mismatches(tmp_path, selection_matches):
    # Exercise actual pluggy lifecycle and subprocess isolation, not only a
    # directly called hook with stand-in Items.
    module = tmp_path / "tests" / "test_sample.py"
    module.parent.mkdir()
    module.write_text(
        "from pathlib import Path\n"
        "import pytest\n"
        "@pytest.fixture\n"
        "def seed():\n"
        "    Path('fixture-started').touch()\n"
        "    return 17\n"
        "def test_synthetic(seed):\n"
        "    assert seed == 17\n",
        encoding="utf-8",
    )
    source = Path(scoped.__file__).resolve().parents[1]
    command = """
import sys
import pytest
sys.path.insert(0, sys.argv[1])
from tools.fast_ci_scoped_plan import ScopedPartition, collection_digest
from types import SimpleNamespace
class Observe:
    def pytest_collection_finish(self, session):
        self.items = session.items.copy()
observer = Observe()
args = ["tests/test_sample.py", "-p", "no:cacheprovider", "-q"]
assert pytest.main([*args, "--collect-only"], plugins=[observer]) == 0
[node] = [item.nodeid for item in observer.items]
selected = node if sys.argv[2] == "True" else node + "_mismatch"
plan = {"shards": [{"nodes": [selected], "collection": collection_digest(observer.items)}]}
sys.exit(pytest.main(args, plugins=[ScopedPartition(plan, 0)]))
"""
    result = subprocess.run([sys.executable, "-B", "-c", command, str(source), str(selection_matches)],
                            cwd=tmp_path, capture_output=True, text=True, timeout=30)
    assert (tmp_path / "fixture-started").exists() is selection_matches
    if selection_matches:
        assert result.returncode == 0, (result.stdout, result.stderr)
    else:
        assert result.returncode != 0
        assert "Scoped collection differs from the authoritative audit" in result.stdout
