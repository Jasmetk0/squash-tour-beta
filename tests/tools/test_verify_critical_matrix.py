"""Exercise the matrix verifier with pytest's telemetry event format."""

import json
import os
from pathlib import Path
import subprocess
import sys

import pytest

from tools.verify_critical_matrix import verify


def phase_events(node, omit_teardown):
    if node == "skip":
        phases = [("setup", "skipped")]
    else:
        phases = [("setup", "passed"), ("call", "passed")]
    if not omit_teardown:
        phases.append(("teardown", "passed"))
    return [
        {"kind": "phase", "phase": phase, "node_id": node, "outcome": result}
        for phase, result in phases
    ]


def artifact(root, index, nodes, **options):
    label = "collection" if index is None else f"shard-{index}"
    attempt = options.get("attempt", 1)
    path = root / f"pytest-{label}-attempt-{attempt}"
    path.mkdir()
    summary = {
        "schema_version": 1, "ci": {"run_id": "123"}, "pr_head_sha": options.get("head", "head"),
        "mode": "collection" if index is None else "execution", "partition": index,
        "partitions": 2, "exit_code": 0, "selected_cases": len(nodes),
        "cases_with_teardown_report": len(nodes),
    }
    (path / "summary.json").write_text(json.dumps(summary))
    rows = [{"kind": "selection", "node_ids": nodes}]
    if index is not None:
        for node in nodes:
            rows.extend(phase_events(node, options.get("omit_teardown", False)))
    (path / "events.jsonl").write_text("".join(json.dumps(row) + "\n" for row in rows))


def test_retry_retains_matching_successful_partition_and_setup_skip(tmp_path):
    artifact(tmp_path, None, ["a", "skip"])
    artifact(tmp_path, 0, ["a"])
    artifact(tmp_path, 1, ["skip"], omit_teardown=True)
    artifact(tmp_path, 1, ["skip"], attempt=2)
    assert verify(tmp_path, "123", "head", [0, 1]) == {"a": "passed", "skip": "skipped"}


@pytest.mark.parametrize("nodes, options", [
    (["a"], {}), (["b", "b"], {}), (["other"], {}), (["b"], {"head": "stale"}),
    (["b"], {"omit_teardown": True}), (None, {}),
])
def test_incomplete_or_foreign_evidence_fails(tmp_path, nodes, options):
    artifact(tmp_path, None, ["a", "b"])
    artifact(tmp_path, 0, ["a"])
    if nodes is not None:
        artifact(tmp_path, 1, nodes, **options)
    with pytest.raises(ValueError):
        verify(tmp_path, "123", "head", [0, 1])


def test_real_subtests_share_one_parent_outcome(tmp_path):
    (tmp_path / "test_nested.py").write_text("""
import unittest
import pytest


class Nested(unittest.TestCase):
    def test_examples(self):
        for number in range(3):
            with self.subTest(value=number):
                self.assertGreaterEqual(number, 0)


def test_skipped():
    pytest.skip("platform-specific test")
""", encoding="utf-8")
    script = """
import sys
from pathlib import Path
from tools.pytest_telemetry import PytestTelemetry

audit = sys.argv[1] == "collection"
args = ["-q", "test_nested.py"]
if audit:
    args.append("--collect-only")
path = Path("pytest-" + sys.argv[1] + "-attempt-1")
sys.exit(PytestTelemetry(path, partition=0, partitions=1, audit=audit).run(args, plugins=[]))
"""
    env = dict(os.environ, PYTHONPATH=str(Path(__file__).resolve().parents[2]),
               PYTEST_DISABLE_PLUGIN_AUTOLOAD="1", GITHUB_RUN_ID="123", TEST_TELEMETRY_PR_HEAD="head")
    for label in ("collection", "shard-0"):
        subprocess.run([sys.executable, "-c", script, label], cwd=tmp_path, env=env, check=True, timeout=30)
    assert verify(tmp_path, "123", "head", [0]) == {
        "test_nested.py::Nested::test_examples": "passed",
        "test_nested.py::test_skipped": "skipped",
    }
    if hasattr(pytest, "SubtestReport"):
        path = tmp_path / "pytest-shard-0-attempt-1" / "events.jsonl"
        events = [json.loads(line) for line in path.read_text().splitlines()]
        assert sum(event["kind"] == "subtest" for event in events) == 3
