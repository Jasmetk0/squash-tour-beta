"""Inject faults into disposable Fast CI execution evidence."""

from __future__ import annotations

import json
from collections import Counter
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest

from tools.pytest_telemetry import (
    PytestTelemetry,
    reviewed_input,
    skip_reason,
)
from tools.verify_critical_matrix import (
    COUNTRY_HISTORY,
    HOST_COMPONENTS,
    PLAN_SCHEMA,
    MIN_CRITICAL,
    NATIVE_PORTFOLIO_REQUIRED,
    PLANNED_SKIPS,
    REQUIRED_CRITICAL,
    REVIEWED_SUBTESTS,
    WITNESS,
    CriticalRun,
    Proof,
    check_collection,
    check_plan,
    critical_witness,
    decode_record,
    environment,
    main,
    ordered_node_digest,
    read_events,
    verify,
    verify_collection_reference,
)

ROOT = Path(__file__).resolve().parents[2]
RUN = "49381009552"
HEAD = "a" * 40
PROOF = Proof("b" * 40, "c" * 40, 2, "d" * 64)
CASE = "tests/api/test_saved_v2_http.py::test_stale_concurrent_save_is_rejected_and_writes_no_nodes"
JUNCTION = "tests/application/test_codeql_security_boundaries.py::test_package_evidence_rejects_real_windows_junction"


def subtest_reports(node):
    for key in sorted(REVIEWED_SUBTESTS.get(node, ())):
        yield {"kind": "subtest", "node_id": node, "outcome": "passed",
               "xfail": False, "reviewed_input": key}


def reports(node):
    phase, reason = PLANNED_SKIPS.get(node, (None, None))
    phases = ("setup", "teardown") if phase == "setup" else ("setup", "call", "teardown")
    for name in phases:
        if name == "call":
            yield from subtest_reports(node)
        yield {
            "kind": "phase", "phase": name, "node_id": node, "xfail": False,
            "outcome": "skipped" if name == phase else "passed",
            "skip_reason": reason if name == phase else None,
        }


def write_trace(path, summary, rows):
    data = b"".join((json.dumps(row) + "\n").encode() for row in rows)
    summary["events_sha256"] = sha256(data).hexdigest()
    summary["phase_outcomes"] = dict(Counter(
        f"{row['phase']}:{row['outcome']}" for row in rows if row["kind"] == "phase"
    ))
    (path / "events.jsonl").write_bytes(data)
    (path / "summary.json").write_text(json.dumps(summary))


class Reports:
    """Synthetic two-shard replay with a fixed audited roster."""

    def __init__(self, root, roster=REQUIRED_CRITICAL):
        self.root = root
        api = sorted(node for node in roster if node.startswith("tests/api/"))
        other = sorted(set(roster) - set(api))
        self.counts = [len(api), len(other)]
        self.digests = [ordered_node_digest(api), ordered_node_digest(other)]

    def write(self, partition, nodes, attempt=1):
        audit = partition is None
        label = "collection" if audit else f"shard-{partition}"
        path = self.root / f"pytest-{label}-attempt-{attempt}"
        path.mkdir()
        summary = {
            "schema_version": PLAN_SCHEMA, "pr_head_sha": HEAD, "exit_code": 0,
            "mode": "collection" if audit else "execution", "partition": partition,
            "partitions": 2, "selected_cases": len(nodes), "time_to_first_failure_seconds": None,
            "partition_counts": self.counts, "partition_node_sha256": self.digests,
            "cases_with_teardown_report": 0 if audit else len(nodes),
            "ci": {"sha": PROOF.checkout, "run_id": RUN, "run_attempt": str(attempt),
                   "event_name": "pull_request", "workflow": "Fast CI",
                   "job": "backend-preflight" if audit else "backend-critical-shards"},
            "identity": {"checkout_sha": PROOF.checkout, "pr_base_sha": PROOF.base,
                         "lock_sha256": PROOF.lock, "installed_sha256": "e" * 64,
                         "settings_sha256": "f" * 64, "sqlite": "3.40.1",
                         "implementation": "CPython", "optimization": 0,
                         "host": {key: "1" * 64 for key in HOST_COMPONENTS}},
            "os": "Linux", "arch": "x86_64", "python": "3.11.18",
            "pytest": "9.2.0", "runner_image": "20261129.15.1",
        }
        rows = [{"kind": "selection", "node_ids": nodes}]
        if not audit:
            rows.extend(row for node in nodes for row in reports(node))
        write_trace(path, summary, rows)
        return path


@pytest.fixture
def matrix(tmp_path, monkeypatch):
    # Keep every named case in this tiny disposable replay, without emitting
    # another 15,400 synthetic phases for each independent fault mutation.
    monkeypatch.setattr("tools.verify_critical_matrix.MIN_CRITICAL", len(REQUIRED_CRITICAL))
    monkeypatch.setattr("tools.verify_critical_matrix.critical_witness", lambda: REQUIRED_CRITICAL)
    api = sorted(node for node in REQUIRED_CRITICAL if node.startswith("tests/api/"))
    other = sorted(REQUIRED_CRITICAL - set(api))
    output = Reports(tmp_path)
    output.write(None, api + other)
    output.write(0, api)
    output.write(1, other, attempt=1)
    return output.write(1, other, attempt=2)


def run_matrix(root):
    return CriticalRun(RUN, HEAD, PROOF).verify(root, [0, 1])


def load(path):
    summary = json.loads((path / "summary.json").read_bytes())
    return summary, [json.loads(row) for row in (path / "events.jsonl").read_bytes().splitlines()]


def test_retry_retains_matching_partitions_without_falling_back_to_schema_one(matrix):
    results = run_matrix(matrix.parent)
    assert set(results) == REQUIRED_CRITICAL
    assert {node for node, status in results.items() if status == "skipped"} == PLANNED_SKIPS.keys()
    with pytest.raises(ValueError, match="schema_version"):
        verify(matrix.parent, RUN, HEAD, [0, 1])


@pytest.mark.parametrize("parent, field, values", [
    ("test_new_scale_rejects_false_precision_and_non_numbers", "value",
     (0, 10.1, 7.41, True, "7.4", float("nan"), float("inf"))),
    ("test_linear_v3_preserves_legacy_v2_and_derives_exact_evidence", "year",
     (1990, 1991, 1992, 1995, 1999, 2000, 1954, 2050)),
    ("test_both_builders_roundtrip_complete_history_and_preserve_base", "world_id",
     ("fifa_earth", "atp_earth")),
])
def test_nested_inputs_use_only_the_reviewed_parent_and_pytest_representations(parent, field, values):
    node = COUNTRY_HISTORY + parent
    expected = {f"{field}={value!r}" for value in values}
    assert REVIEWED_SUBTESTS[node] == expected

    def captured(args, source=node):
        return reviewed_input(SimpleNamespace(nodeid=source, context=SimpleNamespace(kwargs=args)))

    assert {captured({field: repr(v)}) for v in values} == expected
    assert captured({field: repr(values[0])}, "another::test") is None
    assert captured({field: repr(values[0]), "path": "/private/source"}) is None
    assert captured({field: "/private/source"}) is None
    assert captured({field: 0}) is None
    assert captured({}) is None
    assert reviewed_input(SimpleNamespace(nodeid=node)) is None


@pytest.mark.parametrize("node", sorted(REVIEWED_SUBTESTS))
def test_reviewed_subtests_can_reorder_and_gain_passing_inputs(matrix, node):
    summary, rows = load(matrix)
    positions = [i for i, row in enumerate(rows) if row.get("node_id") == node and row["kind"] == "subtest"]
    start, stop = positions[0], positions[-1] + 1
    rows[start:stop] = [{**rows[start], "reviewed_input": None}, *reversed(rows[start:stop])]
    write_trace(matrix, summary, rows)
    assert run_matrix(matrix.parent)[node] == "passed"


def corrupt_subtest(rows, node, damage):
    inputs = [row for row in rows if row.get("node_id") == node and row["kind"] == "subtest"]
    if damage == "drop":
        rows.remove(inputs[0])
    elif damage == "drop all":
        rows[:] = [row for row in rows if row not in inputs]
    else:
        inputs[0]["reviewed_input"] = bad_nested_value(damage, inputs, rows)


def bad_nested_value(damage, inputs, rows):
    if damage == "replacement":
        return None
    if damage == "duplicate":
        return inputs[1]["reviewed_input"]
    if damage == "other parent":
        return next(row["reviewed_input"] for row in rows
                    if row["kind"] == "subtest" and row["node_id"] != inputs[0]["node_id"])
    assert damage == "type"
    return [inputs[0]["reviewed_input"]]


@pytest.mark.parametrize("node", sorted(REVIEWED_SUBTESTS))
@pytest.mark.parametrize("damage", ["drop", "drop all", "replacement", "duplicate", "other parent", "type"])
def test_rehashed_nested_loss_or_replacement_is_rejected(matrix, node, damage):
    summary, rows = load(matrix)
    corrupt_subtest(rows, node, damage)
    write_trace(matrix, summary, rows)
    with pytest.raises(ValueError, match="reviewed nested input"):
        run_matrix(matrix.parent)


def test_critical_minimum_is_independent_of_named_sentinels():
    assert MIN_CRITICAL == 5159
    with pytest.raises(ValueError, match="minimum"):
        check_collection(REQUIRED_CRITICAL)
    sample = critical_witness() | NATIVE_PORTFOLIO_REQUIRED | {"demo::added"}
    check_collection(sample)
    with pytest.raises(ValueError, match="Missing"):
        check_collection(sample - {CASE})
    warm = "tests/api/test_saved_v2_digest_reuse_http.py::test_warm_tour_reads_do_not_materialize_every_historical_payload"
    with pytest.raises(ValueError, match="Missing"):
        check_collection((sample - {warm}) | {"unrelated::test_replacement"})


def test_full_reviewed_witness_accepts_additions_and_rejects_a_same_count_replacement(tmp_path):
    original = critical_witness()
    assert len(original) == 5159
    assert REQUIRED_CRITICAL - NATIVE_PORTFOLIO_REQUIRED <= original
    assert NATIVE_PORTFOLIO_REQUIRED.isdisjoint(original)
    roster = original | NATIVE_PORTFOLIO_REQUIRED | {"tests/tools/test_example.py::test_new"}
    check_collection(roster)
    api = sorted(node for node in roster if node.startswith("tests/api/"))
    other = sorted(roster - set(api))
    output = Reports(tmp_path, roster)
    audit = output.write(None, api + other)
    shard = output.write(0, api)
    output.write(1, other)
    assert set(run_matrix(tmp_path)) == roster

    lost = "tests/api/test_calendar_global_slots.py::test_successful_global_save_seeds_next_checkpoint_decode[False]"
    assert lost in original - REQUIRED_CRITICAL
    for path in (audit, shard):
        summary, rows = load(path)
        changed = json.loads(json.dumps(rows).replace(lost, "tests/api/test_example.py::test_unrelated"))
        write_trace(path, summary, changed)
    with pytest.raises(ValueError, match="Missing IDs from the reviewed critical witness") as error:
        run_matrix(tmp_path)
    assert f"- {lost}" in str(error.value)


@pytest.mark.parametrize("sentinel", sorted(NATIVE_PORTFOLIO_REQUIRED))
def test_native_portfolio_sentinel_cannot_be_replaced_by_an_unrelated_case(sentinel):
    effective = critical_witness() | NATIVE_PORTFOLIO_REQUIRED
    assert sentinel not in critical_witness()
    with pytest.raises(ValueError, match="Missing required critical cases") as error:
        check_collection((effective - {sentinel}) | {"unrelated::test_replacement"})
    assert sentinel in str(error.value)


@pytest.mark.parametrize("sentinel", sorted(NATIVE_PORTFOLIO_REQUIRED))
def test_native_portfolio_critical_execution_cannot_count_a_skip(matrix, sentinel):
    shard = matrix.parent / "pytest-shard-0-attempt-1"
    summary, rows = load(shard)
    row = next(row for row in rows
               if row.get("node_id") == sentinel and row.get("phase") == "call")
    row.update(outcome="skipped", skip_reason="bounded_tmpfs")
    write_trace(shard, summary, rows)
    with pytest.raises(ValueError, match="Unplanned skip") as error:
        run_matrix(matrix.parent)
    assert sentinel in str(error.value)


@pytest.mark.parametrize("schema_version", [2, 3])
def test_archived_roster_without_new_product_sentinels_is_not_live_evidence(tmp_path, monkeypatch, schema_version):
    roster = REQUIRED_CRITICAL - NATIVE_PORTFOLIO_REQUIRED
    monkeypatch.setattr("tools.verify_critical_matrix.MIN_CRITICAL", len(roster))
    monkeypatch.setattr("tools.verify_critical_matrix.critical_witness", lambda: roster)
    api = sorted(node for node in roster if node.startswith("tests/api/"))
    other = sorted(roster - set(api))
    output = Reports(tmp_path, roster)
    paths = (output.write(None, api + other), output.write(0, api), output.write(1, other, attempt=2))
    with pytest.raises(ValueError, match="Missing required critical cases"):
        run_matrix(tmp_path)
    for path in paths:
        summary, rows = load(path)
        summary["schema_version"] = schema_version
        del summary["partition_node_sha256"]
        if schema_version == 2:
            del summary["identity"]["host"]
        write_trace(path, summary, rows)
    archived = Proof(PROOF.base, PROOF.checkout, PROOF.attempt, PROOF.lock, schema_version=schema_version)
    assert set(CriticalRun(RUN, HEAD, archived).verify(tmp_path, [0, 1])) == roster
    with pytest.raises(ValueError, match="schema_version"):
        run_matrix(tmp_path)


def test_replacing_the_witness_alone_cannot_authorize_retirement(tmp_path, monkeypatch):
    changed = tmp_path / "different.json"
    record = json.loads(WITNESS.read_text())
    record["node_ids"].pop()
    changed.write_text(json.dumps(record, indent=2) + "\n")
    monkeypatch.setattr("tools.verify_critical_matrix.WITNESS", changed)
    with pytest.raises(ValueError, match="witness SHA-256"):
        critical_witness()


def test_a_genuine_execution_can_replace_a_conditional_skip(matrix):
    summary, rows = load(matrix)
    target = next(row for row in rows if row.get("skip_reason") == "bounded_tmpfs")
    target.update(outcome="passed", skip_reason=None)
    write_trace(matrix, summary, rows)
    assert run_matrix(matrix.parent)[target["node_id"]] == "passed"


@pytest.mark.parametrize("source, message, expected", [
    ("tests/application/test_codeql_security_boundaries.py", "requires an actual Windows junction", "windows_junction"),
    ("tests/support/fault_kit.py", "cannot mount a bounded tmpfs here (needs root): /private/path", "bounded_tmpfs"),
    ("tests/support/other.py", "cannot mount a bounded tmpfs here (needs root): /private/path", "unplanned"),
    ("copy/tests/support/fault_kit.py", "cannot mount a bounded tmpfs here (needs root): /private/path", "unplanned"),
    ("tests/support/fault_kit.py", "not enough time", "unplanned"),
])
def test_skip_causes_are_bounded_and_do_not_publish_paths(source, message, expected):
    report = SimpleNamespace(skipped=True, longrepr=(source, 42, f"Skipped: {message}"))
    assert skip_reason(report) == expected


@pytest.mark.parametrize("name", ["03", "3", "retry"])
def test_ambiguous_or_future_attempt_is_not_accepted(matrix, name):
    matrix.rename(matrix.parent / f"pytest-shard-1-attempt-{name}")
    with pytest.raises(ValueError):
        run_matrix(matrix.parent)


def test_unrequested_extra_partition_cannot_hide_overlap(matrix):
    Reports(matrix.parent).write(2, [CASE])
    with pytest.raises(ValueError, match="outside"):
        run_matrix(matrix.parent)


def repartition_one_api_case(matrix, node):
    root = matrix.parent
    inputs = (root / "pytest-shard-0-attempt-1", matrix)
    parts = {path: load(path)[1][0]["node_ids"] for path in inputs}
    parts[inputs[0]].remove(node)
    parts[matrix].insert(0, node)
    counts = [len(nodes) for nodes in parts.values()]
    for path in (*inputs, root / "pytest-collection-attempt-1"):
        summary, rows = load(path)
        summary["partition_counts"] = counts
        summary["partition_node_sha256"] = [ordered_node_digest(nodes) for nodes in parts.values()]
        if path in inputs:
            nodes = parts[path]
            summary["cases_with_teardown_report"] = summary["selected_cases"] = len(nodes)
            rows = [{"kind": "selection", "node_ids": nodes}, *(row for node in nodes for row in reports(node))]
        write_trace(path, summary, rows)


def test_a_split_module_with_all_original_nodes_is_rejected(matrix):
    repartition_one_api_case(matrix, CASE)
    with pytest.raises(ValueError, match="Module split"):
        run_matrix(matrix.parent)


@pytest.mark.parametrize("source_matches", [True, False])
def test_only_exact_source_pinned_closure_split_can_pass_the_full_matrix(matrix, monkeypatch, source_matches):
    from tools import critical_split_policy as policy

    module, cases = next(iter(policy.REVIEWED_SPLIT_CASES.items()))
    monkeypatch.setattr(policy, "reviewed_split_source_matches", lambda name: name == module and source_matches)
    repartition_one_api_case(matrix, sorted(cases)[0])
    if source_matches:
        assert set(run_matrix(matrix.parent)) == REQUIRED_CRITICAL
    else:
        with pytest.raises(ValueError, match="Module split"):
            run_matrix(matrix.parent)


def test_extra_or_missing_closure_case_disables_split(monkeypatch):
    from tools import critical_split_policy as policy

    module, cases = next(iter(policy.REVIEWED_SPLIT_CASES.items()))
    monkeypatch.setattr(policy, "reviewed_split_source_matches", lambda name: name == module)
    assert policy.approved_split_modules(cases) == {module}
    assert not policy.approved_split_modules([sorted(cases)[0]])
    assert not policy.approved_split_modules([*cases, module + "::test_extra"])


@pytest.mark.parametrize("section, field, value", [
    ("ci", "sha", HEAD), ("ci", "run_attempt", "1"), ("ci", "run_id", "23"),
    ("ci", "event_name", "workflow_dispatch"), ("ci", "job", "backend-preflight"),
    ("identity", "checkout_sha", HEAD), ("identity", "pr_base_sha", HEAD),
    ("identity", "lock_sha256", "0" * 64), ("identity", "installed_sha256", "0" * 64),
    ("identity", "settings_sha256", "0" * 64), ("identity", "sqlite", "3.41.0"),
    ("identity", "optimization", 1), ("identity", "implementation", "PyPy"),
    (None, "pr_head_sha", PROOF.base), (None, "schema_version", 1),
    (None, "schema_version", 2), (None, "schema_version", 3), (None, "schema_version", 4), (None, "partition", True),
    (None, "partition_node_sha256", [None, None]), (None, "partition_node_sha256", ["b" * 64, "d" * 64]),
    (None, "exit_code", False), (None, "python", "3.11.17"), (None, "pytest", "8.0.0"),
    (None, "runner_image", None), (None, "runner_image", "different"), (None, "os", "Windows"),
    (None, "arch", "aarch64"), (None, "events_sha256", "0" * 64), (None, "phase_outcomes", {}),
    (None, "module_measurements", {}), (None, "module_measurements", None),
    (None, "partition_counts", [0, 0]), (None, "partition_counts", [False, True]),
])
def test_bad_latest_artifact_cannot_reuse_old_success(matrix, section, field, value):
    summary, _ = load(matrix)
    (summary[section] if section else summary)[field] = value
    (matrix / "summary.json").write_text(json.dumps(summary))
    with pytest.raises(ValueError):
        run_matrix(matrix.parent)


def qualify(matrix, **kwargs):
    current, _ = load(matrix)
    return verify_collection_reference(
        matrix.parent, CriticalRun(RUN, HEAD, PROOF), kwargs.get("current", current),
        kwargs.get("partition", 1), kwargs.get("partitions", 2),
        qualify_kernel=kwargs.get("qualify_kernel"),
    )


def test_shard_qualifies_against_retained_collection_on_partial_retry(matrix):
    reference = qualify(matrix)
    assert reference.name == "pytest-collection-attempt-1"
    assert reference.counts == tuple(Reports(matrix.parent).counts)
    assert reference.digests == tuple(Reports(matrix.parent).digests)
    current, _ = load(matrix)
    current["runner_image"] = "20261214.36.1"
    assert qualify(matrix, current=current) == reference


@pytest.mark.parametrize("component", HOST_COMPONENTS)
def test_shard_reports_exact_host_drift_before_pytest(matrix, component):
    current, _ = load(matrix)
    current["identity"]["host"][component] = "2" * 64
    with pytest.raises(ValueError, match=rf"before pytest: host\.{component}"):
        qualify(matrix, current=current)


@pytest.mark.parametrize("field", ["installed_sha256", "settings_sha256", "checkout_sha", "lock_sha256"])
def test_shard_does_not_run_on_wrong_checkout_or_environment(matrix, field):
    current, _ = load(matrix)
    current["identity"][field] = "0" * len(current["identity"][field])
    with pytest.raises(ValueError):
        qualify(matrix, current=current)


@pytest.mark.parametrize("damage", ["future", "wrong run", "wrong schema", "tampered stream"])
def test_shard_never_falls_back_to_an_older_collection(matrix, damage):
    old = matrix.parent / "pytest-collection-attempt-1"
    _, rows = load(old)
    attempt = 3 if damage == "future" else 2
    latest_path = Reports(matrix.parent).write(None, rows[0]["node_ids"], attempt=attempt)
    summary, trace = load(latest_path)
    if damage == "wrong run":
        summary["ci"]["run_id"] = "9"
    elif damage == "wrong schema":
        summary["schema_version"] = 2
    write_trace(latest_path, summary, trace)
    if damage == "tampered stream":
        (latest_path / "events.jsonl").write_bytes(b"{}\n")
    with pytest.raises(ValueError):
        qualify(matrix)


@pytest.mark.parametrize("partition,partitions", [(2, 2), (1, 3), (True, 2), (1, False)])
def test_shard_requires_the_actual_active_partition_plan(matrix, partition, partitions):
    with pytest.raises(ValueError):
        qualify(matrix, partition=partition, partitions=partitions)


def test_qualified_different_images_can_share_one_execution_matrix(matrix):
    summary, rows = load(matrix)
    summary["runner_image"] = "20261214.36.1"
    write_trace(matrix, summary, rows)
    assert set(run_matrix(matrix.parent)) == REQUIRED_CRITICAL


@pytest.mark.parametrize("damage", ["missing", "extra", "type", "digest", *HOST_COMPONENTS])
def test_same_image_cannot_hide_host_drift_or_incomplete_qualification(matrix, damage):
    summary, rows = load(matrix)
    host = summary["identity"]["host"]
    if damage == "missing":
        del host["native_tools"]
    elif damage == "extra":
        host["unreviewed"] = "2" * 64
    elif damage == "type":
        summary["identity"]["host"] = []
    elif damage == "digest":
        host["platform"] = "latest"
    else:
        host[damage] = "2" * 64
    write_trace(matrix, summary, rows)
    with pytest.raises(ValueError, match="host qualification|Different execution environment"):
        run_matrix(matrix.parent)


def test_archived_v2_keeps_exact_image_and_cannot_satisfy_live_v5(matrix):
    legacy = Proof(PROOF.base, PROOF.checkout, PROOF.attempt, PROOF.lock, schema_version=2)
    for path in matrix.parent.glob("pytest-*-attempt-*"):
        summary, rows = load(path)
        summary["schema_version"] = 2
        del summary["identity"]["host"]
        del summary["partition_node_sha256"]
        write_trace(path, summary, rows)
    assert set(CriticalRun(RUN, HEAD, legacy).verify(matrix.parent, [0, 1])) == REQUIRED_CRITICAL
    with pytest.raises(ValueError, match="schema_version"):
        run_matrix(matrix.parent)
    summary, rows = load(matrix)
    summary["runner_image"] = "20261214.36.1"
    write_trace(matrix, summary, rows)
    with pytest.raises(ValueError, match="Different execution environment"):
        CriticalRun(RUN, HEAD, legacy).verify(matrix.parent, [0, 1])


@pytest.mark.parametrize("partitions", [[], "01", {}, [True, 1], [0, 0], [1, 0], [1, 2], [0]])
def test_invalid_or_partial_plan_cannot_satisfy_gate(matrix, partitions):
    with pytest.raises(ValueError):
        CriticalRun(RUN, HEAD, PROOF).verify(matrix.parent, partitions)


@pytest.mark.parametrize("event", [
    {"kind": "collection_failure"}, {"kind": "collection_skip"}, {"kind": "unknown"},
    {"kind": "fixture_setup", "outcome": "failed", "xfail": True},
    {"kind": "subtest", "outcome": "failed"}, {"kind": "subtest", "outcome": "skipped"},
    {"kind": "subtest", "outcome": "passed", "xfail": True},
    {"kind": "subtest", "outcome": "passed", "node_id": "unselected"},
])
def test_even_consistently_rehashed_faults_are_rejected(matrix, event):
    summary, rows = load(matrix)
    rows.append({"node_id": JUNCTION, "xfail": False, **event})
    write_trace(matrix, summary, rows)
    with pytest.raises(ValueError):
        run_matrix(matrix.parent)


@pytest.mark.parametrize("change", [
    {"xfail": True}, {"outcome": "skipped", "xfail": True},
    {"outcome": "skipped", "skip_reason": "bounded_tmpfs"},
    {"outcome": "passed", "skip_reason": "bounded_tmpfs"},
])
def test_unplanned_skip_xfail_or_xpass_is_not_a_pass(matrix, change):
    summary, rows = load(matrix)
    next(row for row in rows if row.get("phase") == "call").update(change)
    write_trace(matrix, summary, rows)
    with pytest.raises(ValueError):
        run_matrix(matrix.parent)


def junction_report(rows):
    return next(row for row in rows if row.get("node_id") == JUNCTION)


def corrupt_skip(rows, change):
    skipped = junction_report(rows)
    match change:
        case "wrong reason":
            skipped["skip_reason"] = "bounded_tmpfs"
        case "wrong phase":
            rows.insert(rows.index(skipped), {**skipped, "outcome": "passed", "skip_reason": None})
            skipped["phase"] = "call"
        case "missing phase":
            rows.remove(skipped)
        case "order":
            rows[0]["node_ids"].reverse()
        case _:
            raise AssertionError(change)


@pytest.mark.parametrize("change", ["wrong reason", "wrong phase", "missing phase", "same count deletion", "order"])
def test_planned_skips_and_required_contracts_cannot_silently_change(matrix, change):
    root = matrix.parent
    if change == "same count deletion":
        for path in (root / "pytest-collection-attempt-1", root / "pytest-shard-0-attempt-1"):
            summary, rows = load(path)
            assert CASE in rows[0]["node_ids"]
            write_trace(path, summary, json.loads(json.dumps(rows).replace(CASE, "other::case")))
    else:
        summary, rows = load(matrix)
        corrupt_skip(rows, change)
        write_trace(matrix, summary, rows)
    with pytest.raises(ValueError):
        run_matrix(root)


@pytest.mark.parametrize("record", [
    '{"outcome":"failed","outcome":"passed"}',
    '{"xfail":true,"xfail":false}',
    '{"kind":"collection_failure","kind":"selection"}',
    '{"identity":{"checkout_sha":"old","checkout_sha":"new"}}',
    '{"exit_code":1,"exit_code":0}',
    '{"phase_outcomes":{"call:passed":1,"call:passed":1}}',
    '{"seconds":NaN}', '{"seconds":Infinity}', '{"seconds":-Infinity}', '[]',
])
def test_ambiguous_evidence_is_never_accepted(record):
    with pytest.raises(ValueError):
        decode_record(record)


def test_a_boolean_cannot_stand_in_for_one_pass(tmp_path):
    path = Reports(tmp_path, {CASE}).write(0, [CASE])
    summary, _ = load(path)
    summary["phase_outcomes"]["call:passed"] = True
    with pytest.raises(ValueError, match="integer phase counts"):
        read_events(path / "events.jsonl", summary, strict=True)


@pytest.mark.parametrize("invalid", [False, True, 0.0, -1, 2])
def test_non_integer_or_out_of_bounds_partition_cannot_select_another_count(invalid):
    with pytest.raises(ValueError, match="outside its reported partition plan"):
        check_plan({"partitions": 2, "partition_counts": [1, 1]}, invalid, 1)


@pytest.mark.parametrize("damage", ["none", "missing-latest-phases", "missing-collection", "audit-only"])
def test_backend_receipt_requires_complete_verified_execution(matrix, monkeypatch, damage):
    root = matrix.parent
    output = root / "github-output"
    monkeypatch.setattr("tools.verify_critical_matrix.checkout_proof", lambda *args: PROOF)
    args = [
        str(root), "--run", RUN, "--head", HEAD, "--base", PROOF.base,
        "--checkout", PROOF.checkout, "--attempt", str(PROOF.attempt),
        "--github-output", str(output),
    ]
    if damage == "audit-only":
        with pytest.raises(SystemExit) as error:
            main(args + ["--audit-only"])
        assert error.value.code == 2
    else:
        args += ["--partitions", "[0,1]"]
        if damage == "missing-latest-phases":
            (matrix / "events.jsonl").unlink()
            # Attempt 1 is complete, but cannot cover up a damaged latest attempt.
            with pytest.raises(FileNotFoundError):
                main(args)
        elif damage == "missing-collection":
            (root / "pytest-collection-attempt-1").rename(root / "absent-collection")
            with pytest.raises(ValueError, match="Missing telemetry"):
                main(args)
        else:
            main(args)
            digest = sha256((root / "results.json").read_bytes()).hexdigest()
            assert output.read_text() == (
                f"matrix_receipt={RUN}:{PROOF.attempt}:{PROOF.checkout}:{HEAD}:{PROOF.base}:{digest}\n"
            )
            return
    assert not output.exists()
    assert not (root / "results.json").exists()


def test_verified_matrix_without_published_results_cannot_emit_receipt(matrix, monkeypatch):
    """Both the owner proof and the newer receipt need the same outcomes bytes."""
    root = matrix.parent
    blocked = root / "results.json"
    blocked.mkdir()
    output = root / "github-output"
    output.write_text("unrelated=keep\n", encoding="utf-8")
    monkeypatch.setattr("tools.verify_critical_matrix.checkout_proof", lambda *args: PROOF)
    args = [
        str(root), "--run", RUN, "--head", HEAD, "--base", PROOF.base,
        "--checkout", PROOF.checkout, "--attempt", str(PROOF.attempt),
        "--github-output", str(output), "--partitions", "[0,1]",
    ]
    # The complete owner's execution matrix itself is accepted. A failed
    # publication is a different failure and must not emit receipt evidence.
    assert set(run_matrix(root)) == REQUIRED_CRITICAL
    with pytest.raises(IsADirectoryError):
        main(args)
    assert blocked.is_dir()
    assert output.read_text(encoding="utf-8") == "unrelated=keep\n"


def test_same_size_whole_module_swap_cannot_pass_as_audited_shards(tmp_path, monkeypatch):
    nodes = REQUIRED_CRITICAL | {"tests/api/partition_a.py::test_a", "tests/domain/partition_b.py::test_b"}
    monkeypatch.setattr("tools.verify_critical_matrix.MIN_CRITICAL", len(nodes))
    monkeypatch.setattr("tools.verify_critical_matrix.critical_witness", lambda: nodes)
    roster = sorted(nodes)
    api = [node for node in roster if node.startswith("tests/api/")]
    other = [node for node in roster if node not in api]
    output = Reports(tmp_path, roster)
    output.write(None, roster)
    output.write(0, sorted((set(api) - {"tests/api/partition_a.py::test_a"}) | {"tests/domain/partition_b.py::test_b"}))
    output.write(1, sorted((set(other) - {"tests/domain/partition_b.py::test_b"}) | {"tests/api/partition_a.py::test_a"}))
    with pytest.raises(ValueError, match="ordered partition digest"):
        run_matrix(tmp_path)


def test_archived_v3_has_host_proof_but_cannot_satisfy_live_v5(matrix):
    legacy = Proof(PROOF.base, PROOF.checkout, PROOF.attempt, PROOF.lock, schema_version=3)
    for path in matrix.parent.glob("pytest-*-attempt-*"):
        summary, rows = load(path)
        summary["schema_version"] = 3
        del summary["partition_node_sha256"]
        write_trace(path, summary, rows)
    assert set(CriticalRun(RUN, HEAD, legacy).verify(matrix.parent, [0, 1])) == REQUIRED_CRITICAL
    with pytest.raises(ValueError, match="schema_version"):
        run_matrix(matrix.parent)
    current, _ = load(matrix)
    with pytest.raises(ValueError, match="live schema-5"):
        verify_collection_reference(matrix.parent, CriticalRun(RUN, HEAD, legacy), current, 1, 2)


@pytest.mark.parametrize("image", [
    "unknown", " ", "20261129.15", "20261129.15.1\n", "20261129.１５.1",
    "20261131.15.1", "20260229.1.1", "20261129.-1.1", "20261129..1",
])
def test_unanimous_invalid_runner_image_fails_live_v5_preflight_and_aggregate(matrix, image):
    for path in matrix.parent.glob("pytest-*-attempt-*"):
        summary, rows = load(path)
        summary["runner_image"] = image
        write_trace(path, summary, rows)
    collection, _ = load(matrix.parent / "pytest-collection-attempt-1")
    with pytest.raises(ValueError, match="runner image"):
        environment(collection)
    with pytest.raises(ValueError, match="runner image"):
        run_matrix(matrix.parent)


def configure_reviewed_pair(matrix):
    from tools.fast_ci_kernel_cohort import REVIEWED_PLATFORMS

    a, b = sorted(REVIEWED_PLATFORMS)
    for path in matrix.parent.glob("pytest-*-attempt-*"):
        summary, rows = load(path)
        summary["identity"]["host"]["platform"] = b if path == matrix else a
        write_trace(path, summary, rows)


def fixture_witness(reference, current, **context):
    """Use a synthetic exact JUnit stream at the verifier boundary only."""
    from xml.etree import ElementTree as ET
    from tools.fast_ci_kernel_cohort import WITNESS_CASES, expected_cases, make_receipt

    root = ET.Element("testsuites")
    suite = ET.SubElement(root, "testsuite", tests=str(len(WITNESS_CASES)),
                          errors="0", failures="0", skipped="0")
    for classname, name in sorted(expected_cases()):
        ET.SubElement(suite, "testcase", classname=classname, name=name)
    junit = ET.tostring(root)
    return make_receipt(reference, current, **context, junit=junit), junit


def attach_cohort_witness(matrix):
    result = qualify(matrix, qualify_kernel=fixture_witness)
    assert result.kernel_receipt is not None
    summary, rows = load(matrix)
    summary["kernel_cohort_receipt"] = result.kernel_receipt
    write_trace(matrix, summary, rows)
    (matrix / "kernel-witness.xml").write_bytes(result.kernel_junit)
    return result


def test_reviewed_kernel_pair_requires_same_shard_witness_and_complete_matrix(matrix):
    configure_reviewed_pair(matrix)
    with pytest.raises(ValueError, match="Different execution environment"):
        qualify(matrix)
    with pytest.raises(ValueError, match="Different execution environment"):
        run_matrix(matrix.parent)
    result = attach_cohort_witness(matrix)
    assert result.kernel_receipt["attempt"] == "2"
    assert result.kernel_receipt["partition"] == 1
    assert result.kernel_receipt["collection"] == "pytest-collection-attempt-1"
    assert set(run_matrix(matrix.parent)) == REQUIRED_CRITICAL


@pytest.mark.parametrize("damage", [
    "missing_receipt", "missing_report", "malformed_report", "alter_receipt",
    "wrong_attempt", "wrong_collection", "unreviewed_kernel", "native_drift", "same_platform",
])
def test_cohort_proof_cannot_allow_damaged_or_unreviewed_artifact(matrix, damage):
    configure_reviewed_pair(matrix)
    attach_cohort_witness(matrix)
    summary, rows = load(matrix)
    report = matrix / "kernel-witness.xml"
    if damage == "missing_receipt":
        del summary["kernel_cohort_receipt"]
    elif damage == "missing_report":
        report.unlink()
    elif damage == "malformed_report":
        report.write_bytes(b"<testsuites/>")
    elif damage == "alter_receipt":
        summary["kernel_cohort_receipt"]["junit_sha256"] = "0" * 64
    elif damage == "wrong_attempt":
        summary["kernel_cohort_receipt"]["attempt"] = "1"
    elif damage == "wrong_collection":
        old, old_rows = load(matrix.parent / "pytest-collection-attempt-1")
        path = Reports(matrix.parent).write(None, old_rows[0]["node_ids"], attempt=2)
        old["ci"]["run_attempt"] = "2"
        write_trace(path, old, old_rows)
    elif damage == "unreviewed_kernel":
        summary["identity"]["host"]["platform"] = "0" * 64
    elif damage == "native_drift":
        summary["identity"]["host"]["native_tools"] = "0" * 64
    elif damage == "same_platform":
        reference, _ = load(matrix.parent / "pytest-collection-attempt-1")
        summary["identity"]["host"]["platform"] = reference["identity"]["host"]["platform"]
    write_trace(matrix, summary, rows)
    with pytest.raises(ValueError):
        run_matrix(matrix.parent)


def test_same_host_never_calls_kernel_witness(matrix):
    def forbidden(*args, **kwargs):
        pytest.fail("A matching runner requires no cohort witness")
    result = qualify(matrix, qualify_kernel=forbidden)
    assert result.kernel_receipt is None and result.kernel_junit is None


def test_unreviewed_host_drift_is_rejected_before_witness(matrix):
    current, _ = load(matrix)
    current["identity"]["host"]["platform"] = "0" * 64
    def forbidden(*args, **kwargs):
        pytest.fail("Unknown platform must fail before the witness")
    with pytest.raises(ValueError, match="before pytest: host.platform"):
        qualify(matrix, current=current, qualify_kernel=forbidden)


def test_archived_v4_is_exact_host_only_and_never_accepted_as_live_v5(matrix):
    legacy = Proof(PROOF.base, PROOF.checkout, PROOF.attempt, PROOF.lock, schema_version=4)
    for path in matrix.parent.glob("pytest-*-attempt-*"):
        summary, rows = load(path)
        summary["schema_version"] = 4
        write_trace(path, summary, rows)
    assert set(CriticalRun(RUN, HEAD, legacy).verify(matrix.parent, [0, 1])) == REQUIRED_CRITICAL
    with pytest.raises(ValueError, match="schema_version"):
        run_matrix(matrix.parent)
    configure_reviewed_pair(matrix)
    with pytest.raises(ValueError, match="Different execution environment"):
        CriticalRun(RUN, HEAD, legacy).verify(matrix.parent, [0, 1])


def test_telemetry_publishes_exact_cohort_receipt_and_report(matrix, tmp_path, monkeypatch):
    from tools import fast_ci_kernel_cohort as cohort, pytest_telemetry as telemetry, verify_critical_matrix as verifier

    configure_reviewed_pair(matrix)
    current, _ = load(matrix)
    monkeypatch.setattr(telemetry, "fast_ci_identity", lambda: current["identity"])
    monkeypatch.setattr(telemetry.platform, "python_version", lambda: current["python"])
    monkeypatch.setattr(telemetry.platform, "system", lambda: current["os"])
    monkeypatch.setattr(telemetry.platform, "machine", lambda: current["arch"])
    monkeypatch.setattr(telemetry.pytest, "__version__", current["pytest"])
    monkeypatch.setattr(verifier, "checkout_proof", lambda *args: PROOF)
    monkeypatch.setattr(cohort, "run_witness", fixture_witness)
    for key, value in {
        "TEST_TELEMETRY_PR_HEAD": HEAD, "GITHUB_RUN_ID": RUN,
        "GITHUB_RUN_ATTEMPT": str(PROOF.attempt), "ImageVersion": current["runner_image"],
    }.items():
        monkeypatch.setenv(key, value)
    output = tmp_path / "live-shard"
    output.mkdir()
    writer = telemetry.PytestTelemetry(output, partition=1, partitions=2, audit=False)
    reference = writer.check_collection_reference(matrix.parent)
    assert writer.kernel_cohort_receipt == reference.kernel_receipt
    assert (output / "kernel-witness.xml").read_bytes() == reference.kernel_junit


def timed_trace(path):
    summary, rows = load(path)
    producer = PytestTelemetry(path, partition=summary["partition"], partitions=2, audit=summary["partition"] is None)
    producer.selected_nodeids = tuple(rows[0]["node_ids"])
    for index, row in enumerate(rows[1:], 1):
        row["seconds"] = 0.1 * index
        if row["kind"] == "phase":
            producer.node_seconds[row["node_id"]] += row["seconds"]
            if row["phase"] == "teardown":
                producer.torn_down.add(row["node_id"])
    summary["module_measurements"] = producer.module_measurements()
    return summary, rows


def test_timings_match_collection_and_execution_without_counting_nested_work_twice(matrix):
    for name in ("collection-attempt-1", "shard-0-attempt-1", "shard-1-attempt-2"):
        path = matrix.parent / f"pytest-{name}"
        summary, rows = timed_trace(path)
        if name.startswith("shard"):
            rows.insert(1, {"kind": "fixture_setup", "scope": "session", "owner_node_id": "",
                            "fixture": "seed", "seconds": 0.025})
        write_trace(path, summary, rows)
    assert set(run_matrix(matrix.parent)) == REQUIRED_CRITICAL


@pytest.mark.parametrize("index,value", [
    (0, True), (0, 0), (1, 0), (1, False), (2, -1), (2, True), (2, 0.0), (2, 0.01),
])
def test_module_counts_and_durations_must_match_the_trace(matrix, index, value):
    summary, rows = timed_trace(matrix)
    sample = next(iter(summary["module_measurements"].values()))
    sample[index] = value
    write_trace(matrix, summary, rows)
    with pytest.raises(ValueError, match="Inconsistent critical measurements"):
        run_matrix(matrix.parent)


@pytest.mark.parametrize("duration", [
    None, False, -0.5, "1.5", 0.5, pytest.param(10**400, id="not-representable-as-float"),
])
def test_rehashed_phase_duration_cannot_disagree_with_module_total(matrix, duration):
    summary, rows = timed_trace(matrix)
    rows[1]["seconds"] = duration
    write_trace(matrix, summary, rows)
    with pytest.raises(ValueError, match="event duration|critical measurements"):
        run_matrix(matrix.parent)
