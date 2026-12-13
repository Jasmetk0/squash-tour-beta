"""Exercise the matrix verifier with pytest's telemetry event format."""

import json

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
