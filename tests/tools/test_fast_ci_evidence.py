"""Inject faults into disposable Fast CI checkout and execution evidence."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from collections import Counter
from fnmatch import fnmatchcase
from hashlib import sha256
from pathlib import Path
from types import SimpleNamespace

import pytest
import yaml

from tools.pytest_telemetry import (
    EXTERNAL_INPUTS,
    fast_ci_identity,
    reviewed_input,
    skip_reason,
)
from tools.verify_critical_matrix import (
    COUNTRY_HISTORY,
    MIN_CRITICAL,
    PLANNED_SKIPS,
    REQUIRED_CRITICAL,
    REVIEWED_SUBTESTS,
    WITNESS,
    CriticalRun,
    Proof,
    check_collection,
    check_plan,
    checkout_proof,
    critical_witness,
    decode_record,
    outcome,
    read_events,
    verify,
)

ROOT = Path(__file__).resolve().parents[2]
JOBS = yaml.load((ROOT / ".github/workflows/ci.yml").read_text(), Loader=yaml.BaseLoader)["jobs"]
GATE = JOBS["backend-tests"]
RUN = "49381009552"
HEAD = "a" * 40
PROOF = Proof("b" * 40, "c" * 40, 2, "d" * 64)
CASE = "tests/api/test_saved_v2_http.py::test_stale_concurrent_save_is_rejected_and_writes_no_nodes"
JUNCTION = "tests/application/test_codeql_security_boundaries.py::test_package_evidence_rejects_real_windows_junction"


def reports(node):
    phase, reason = PLANNED_SKIPS.get(node, (None, None))
    for name in ("setup", "call", "teardown"):
        if name == "call" and phase == "setup":
            continue
        if name == "call":
            for key in sorted(REVIEWED_SUBTESTS.get(node, ())):
                yield {"kind": "subtest", "node_id": node, "outcome": "passed",
                       "xfail": False, "reviewed_input": key}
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
        api_count = sum(node.startswith("tests/api/") for node in roster)
        self.counts = [api_count, len(roster) - api_count]

    def write(self, partition, nodes, attempt=1):
        audit = partition is None
        label = "collection" if audit else f"shard-{partition}"
        path = self.root / f"pytest-{label}-attempt-{attempt}"
        path.mkdir()
        summary = {
            "schema_version": 2, "pr_head_sha": HEAD, "exit_code": 0,
            "mode": "collection" if audit else "execution", "partition": partition,
            "partitions": 2, "selected_cases": len(nodes), "time_to_first_failure_seconds": None,
            "partition_counts": self.counts,
            "cases_with_teardown_report": 0 if audit else len(nodes),
            "ci": {"sha": PROOF.checkout, "run_id": RUN, "run_attempt": str(attempt),
                   "event_name": "pull_request", "workflow": "Fast CI",
                   "job": "backend-preflight" if audit else "backend-critical-shards"},
            "identity": {"checkout_sha": PROOF.checkout, "pr_base_sha": PROOF.base,
                         "lock_sha256": PROOF.lock, "installed_sha256": "e" * 64,
                         "settings_sha256": "f" * 64, "sqlite": "3.40.1",
                         "implementation": "CPython", "optimization": 0},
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
    sample = critical_witness() | {"demo::added"}
    check_collection(sample)
    with pytest.raises(ValueError, match="Missing"):
        check_collection(sample - {CASE})
    warm = "tests/api/test_saved_v2_digest_reuse_http.py::test_warm_tour_reads_do_not_materialize_every_historical_payload"
    with pytest.raises(ValueError, match="Missing"):
        check_collection((sample - {warm}) | {"unrelated::test_replacement"})


def test_full_reviewed_witness_accepts_additions_and_rejects_a_same_count_replacement(tmp_path):
    original = critical_witness()
    assert len(original) == 5159 and REQUIRED_CRITICAL <= original
    check_collection(original)
    roster = original | {"tests/tools/test_example.py::test_new"}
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


def test_a_split_module_with_all_original_nodes_is_rejected(matrix):
    root = matrix.parent
    inputs = (root / "pytest-shard-0-attempt-1", matrix)
    parts = {path: load(path)[1][0]["node_ids"] for path in inputs}
    parts[inputs[0]].remove(CASE)
    parts[matrix].insert(0, CASE)
    counts = [len(nodes) for nodes in parts.values()]
    for path in (*inputs, root / "pytest-collection-attempt-1"):
        summary, rows = load(path)
        summary["partition_counts"] = counts
        if path in inputs:
            nodes = parts[path]
            summary["cases_with_teardown_report"] = summary["selected_cases"] = len(nodes)
            rows = [{"kind": "selection", "node_ids": nodes}, *(row for node in nodes for row in reports(node))]
        write_trace(path, summary, rows)
    with pytest.raises(ValueError, match="Module split"):
        run_matrix(root)


@pytest.mark.parametrize("section, field, value", [
    ("ci", "sha", HEAD), ("ci", "run_attempt", "1"), ("ci", "run_id", "23"),
    ("ci", "event_name", "workflow_dispatch"), ("ci", "job", "backend-preflight"),
    ("identity", "checkout_sha", HEAD), ("identity", "pr_base_sha", HEAD),
    ("identity", "lock_sha256", "0" * 64), ("identity", "installed_sha256", "0" * 64),
    ("identity", "settings_sha256", "0" * 64), ("identity", "sqlite", "3.41.0"),
    ("identity", "optimization", 1), ("identity", "implementation", "PyPy"),
    (None, "pr_head_sha", PROOF.base), (None, "schema_version", 1), (None, "partition", True),
    (None, "exit_code", False), (None, "python", "3.11.17"), (None, "pytest", "8.0.0"),
    (None, "runner_image", None), (None, "runner_image", "different"), (None, "os", "Windows"),
    (None, "arch", "aarch64"), (None, "events_sha256", "0" * 64), (None, "phase_outcomes", {}),
    (None, "partition_counts", [0, 0]), (None, "partition_counts", [False, True]),
])
def test_bad_latest_artifact_cannot_reuse_old_success(matrix, section, field, value):
    summary, _ = load(matrix)
    (summary[section] if section else summary)[field] = value
    (matrix / "summary.json").write_text(json.dumps(summary))
    with pytest.raises(ValueError):
        run_matrix(matrix.parent)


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


def corrupt_skip(rows, change):
    skipped = next(row for row in rows if row.get("node_id") == JUNCTION)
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


@pytest.mark.parametrize("variable", [
    "GLOBAL_SLOT_PREPARED_DATABASE", "GLOBAL_SLOT_PREPARED_V2_DATABASE", "GLOBAL_SLOT_CALENDAR",
    "NATIVE_GROUP_CALENDAR", "SAVED_V2_RESTORE_FIXTURE_DIR", "SQUASH_LAB_FIXTURE_ROOT",
    "SQUASH_GEN1_DATABASE_URL", "G2_ATTEST_KEY", "G2_ATTEST_MANIFEST_OVERRIDE",
])
def test_external_inputs_are_rejected_only_in_the_critical_proof(monkeypatch, variable):
    monkeypatch.setenv("TEST_TELEMETRY_PR_BASE", PROOF.base)
    value = "80" if variable.endswith("CALENDAR") else "/private/source"
    monkeypatch.setenv(variable, value)
    with pytest.raises(ValueError, match=variable) as error:
        fast_ci_identity()
    assert value not in str(error.value)
    monkeypatch.delenv("TEST_TELEMETRY_PR_BASE")
    assert fast_ci_identity() is None


@pytest.fixture
def checkout(tmp_path, monkeypatch):
    for key in EXTERNAL_INPUTS:
        monkeypatch.delenv(key, raising=False)
    for key in ("GIT_DIR", "GIT_WORK_TREE", "GIT_COMMON_DIR", "GIT_INDEX_FILE", "GIT_OBJECT_DIRECTORY"):
        monkeypatch.delenv(key, raising=False)
    repo = tmp_path / "repo"
    repo.mkdir()
    monkeypatch.chdir(repo)

    def git(*args):
        return subprocess.check_output(
            ["git", "-c", "user.name=CI", "-c", "user.email=ci@example.invalid", *args],
            text=True,
        ).strip()

    git("init", "--quiet")
    lock = Path(".github/requirements/fast-ci-linux.lock.txt")
    lock.parent.mkdir(parents=True)
    lock.write_bytes((ROOT / lock).read_bytes())
    Path("test_example.py").write_text(
        "import os, pytest\n@pytest.fixture\ndef sample(): return 42\n"
        "@pytest.mark.pr_critical\ndef test_sample(sample):\n"
        "    assert sample == 42\n"
        "    if os.environ.get('LEAK_FIXTURE') == '1':\n"
        "        os.environ['GLOBAL_SLOT_PREPARED_DATABASE'] = '/private/source'\n"
        "    if key := os.environ.get('CHANGE_SETTING'):\n"
        "        os.environ[key] = 'private-value'\n"
        "        if os.environ.get('RESTORE_SETTING'):\n"
        "            del os.environ[key]\n"
        "if os.environ.get('SECOND_CASE'):\n"
        "    @pytest.mark.pr_critical\n"
        "    def test_second():\n"
        "        os.environ.pop(os.environ['CHANGE_SETTING'], None)\n"
    )
    git("add", "--", str(lock), "test_example.py")
    tree = git("write-tree")
    base = git("commit-tree", tree, "-m", "base")
    head = git("commit-tree", tree, "-m", "head")
    merge = git("commit-tree", tree, "-p", base, "-p", head, "-m", "candidate")
    git("update-ref", "HEAD", merge)
    # This is the boundary GitHub's default depth-one checkout presents.
    Path(".git/shallow").write_text(merge + "\n")
    monkeypatch.setenv("GITHUB_SHA", merge)
    monkeypatch.setenv("TEST_TELEMETRY_PR_BASE", base)
    return head, base, merge, lock


def run_partition(head, directory, leak=False):
    return subprocess.run(
        [sys.executable, str(ROOT / "tools/run_pr_critical_shard.py"), "--partition", "0",
         "--partitions", "1", "--telemetry-dir", str(directory)],
        check=False, timeout=60, capture_output=True, text=True,
        env={**os.environ, "TEST_TELEMETRY_PR_HEAD": head, "PYTHONDONTWRITEBYTECODE": "1",
             "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1", "PYTEST_ADDOPTS": "-p no:cacheprovider",
             "LEAK_FIXTURE": str(int(leak))},
    )


@pytest.mark.parametrize("leak", [False, True])
def test_real_partition_writes_consistent_strict_events(checkout, tmp_path, leak):
    head, base, merge, _ = checkout
    directory = tmp_path / "pytest-shard-0-attempt-1"
    result = run_partition(head, directory, leak)
    summary, rows = load(directory)
    assert summary["schema_version"] == 2
    assert summary["identity"]["lock_sha256"] == checkout_proof(head, base, merge, 1).lock
    assert any(row["kind"] == "fixture_setup" for row in rows)
    nodes, phases = read_events(directory / "events.jsonl", summary, strict=True)
    assert nodes == ["test_example.py::test_sample"]
    check_plan(summary, 0, len(nodes))
    assert outcome(nodes[0], phases[nodes[0]]) == "passed"
    if leak:
        assert result.returncode != 0 and summary["exit_code"] is None
        assert "GLOBAL_SLOT_PREPARED_DATABASE" in result.stderr
        assert "/private/source" not in result.stderr
    else:
        assert result.returncode == summary["exit_code"] == 0, result.stderr


@pytest.mark.parametrize("variable", [
    "BETA_ENGINE_NEW_RUN_SAVED_STORAGE", "SQUASH_ENGINE_MODE", "SQUASH_GEN2_SERIAL_RESULT_BYTES",
    "G2_K27", "PYTHONHASHSEED", "PYTHONPATH", "PYTEST_ADDOPTS",
])
def test_success_does_not_certify_an_environment_leak(checkout, tmp_path, variable, monkeypatch):
    head, *_ = checkout
    monkeypatch.setenv("CHANGE_SETTING", variable)
    directory = tmp_path / "report"
    result = run_partition(head, directory)
    summary, rows = load(directory)
    assert any(r["kind"] == "phase" and r["phase"] == "teardown" for r in rows)
    assert result.returncode != 0 and summary["exit_code"] is None
    assert "Critical test environment changed during pytest" in result.stderr
    assert "private-value" not in result.stderr


@pytest.mark.parametrize("restore", [True, False])
def test_another_case_cannot_cover_up_a_leak(checkout, tmp_path, restore, monkeypatch):
    head, *_ = checkout
    key = "BETA_ENGINE_NEW_RUN_SAVED_STORAGE"
    monkeypatch.delenv(key, raising=False)
    monkeypatch.setenv("CHANGE_SETTING", key)
    monkeypatch.setenv("SECOND_CASE", "1")
    if restore:
        monkeypatch.setenv("RESTORE_SETTING", "1")
    directory = tmp_path / "report"
    result = run_partition(head, directory)
    summary, rows = load(directory)
    ran_second = any(r.get("node_id") == "test_example.py::test_second" for r in rows)
    if restore:
        assert ran_second and result.returncode == summary["exit_code"] == 0
    else:
        assert not ran_second and result.returncode != 0
        assert "Critical test environment changed between cases" in result.stdout
        assert "private-value" not in result.stdout


def test_merge_proof_uses_real_git_and_rejects_branch_drift_and_dirty_inputs(checkout, monkeypatch):
    head, base, merge, lock = checkout
    proof = checkout_proof(head, base, merge, 1)
    settings_to_mutate = {"G2_L5": "1", "SQUASH_GEN2_CPP_CANONICAL": "verify",
                          "SQUASH_GEN2_SERIAL_RESULT_BYTES": "0", "PYTHONPATH": "/other/checkout/src"}
    for key in settings_to_mutate:
        monkeypatch.delenv(key, raising=False)
    identity = fast_ci_identity()
    assert identity["checkout_sha"] == merge
    assert identity["lock_sha256"] == proof.lock
    for key, value in settings_to_mutate.items():
        with monkeypatch.context() as settings:
            settings.setenv(key, value)
            assert fast_ci_identity()["settings_sha256"] != identity["settings_sha256"]
    stray = Path("pytest.ini")
    stray.write_text("[pytest]\naddopts = -k missing\n")
    with pytest.raises(ValueError, match="Untracked"):
        fast_ci_identity()
    stray.unlink()
    with pytest.raises(ValueError, match="merge"):
        checkout_proof(base, head, merge, 1)
    with pytest.raises(ValueError, match="checkout"):
        checkout_proof(head, base, head, 1)
    monkeypatch.setenv("GITHUB_SHA", base)
    with pytest.raises(ValueError, match="SHA"):
        fast_ci_identity()
    monkeypatch.setenv("GITHUB_SHA", merge)
    lock.write_bytes(b"pytest==0\n")
    with pytest.raises(subprocess.CalledProcessError):
        fast_ci_identity()


@pytest.mark.parametrize("flag", ["assume-unchanged", "skip-worktree"])
def test_hidden_or_missing_tracked_inputs_fail_even_when_git_diff_is_clean(checkout, flag):
    head, base, merge, _ = checkout
    path = Path("test_example.py")
    original = path.read_bytes()
    subprocess.run(["git", "update-index", f"--{flag}", "--", str(path)], check=True)
    path.write_text("def test_replacement(): pass\n")
    for missing in (False, True):
        if missing:
            path.unlink()
        subprocess.run(["git", "diff", "--exit-code", "--quiet", "HEAD", "--", "."], check=True)
        with pytest.raises(ValueError, match="complete Git index"):
            fast_ci_identity()
        # The aggregate verifier deliberately checks out only its own inputs.
        assert checkout_proof(head, base, merge, 1).checkout == merge
    path.write_bytes(original)
    subprocess.run(["git", "update-index", f"--no-{flag}", "--", str(path)], check=True)
    assert fast_ci_identity()["checkout_sha"] == merge


def step(job, **match):
    return next(s for s in JOBS[job]["steps"] if all(s.get(k) == v for k, v in match.items()))


def test_preflight_execution_and_aggregation_bind_the_same_event():
    for job, action in (("backend-preflight", "critical-plan"), ("backend-critical-shards", "critical-tests")):
        invocation = step(job, id=action)
        assert invocation["env"]["TEST_TELEMETRY_PR_HEAD"] == "${{ github.event.pull_request.head.sha }}"
        assert invocation["env"]["TEST_TELEMETRY_PR_BASE"] == "${{ github.event.pull_request.base.sha }}"
        assert any("tools/check_fast_ci_python_lock.py" in s.get("run", "") for s in JOBS[job]["steps"])
    audit = step("backend-preflight", id="critical-plan")["run"]
    assert "--audit-only" in audit
    final = step("backend-tests", name="Verify the exact critical node IDs and completed phases")["run"]
    for script in (audit, final):
        assert '--checkout "$GITHUB_SHA"' in script
        assert '--attempt "$GITHUB_RUN_ATTEMPT"' in script
        assert "--head" in script and "--base" in script
    assert '--partitions "$PARTITIONS"' in final
    sparse = next(s["with"]["sparse-checkout"] for s in GATE["steps"] if "sparse-checkout" in s.get("with", {}))
    assert WITNESS.relative_to(ROOT).as_posix() in sparse.splitlines()
    assert "needs.changes.result != 'success'" in GATE["if"]


@pytest.mark.parametrize("flag", ["", "null", "True", "unknown", "1"])
def test_malformed_critical_flag_cannot_be_a_successful_skip(flag):
    result = subprocess.run(
        ["bash", "-e", "-c", GATE["steps"][0]["run"]],
        check=False,
        env={"PREFLIGHT_RESULT": "success", "FOCUSED_RESULT": "skipped",
             "CRITICAL_NEEDED": flag, "CRITICAL_RESULT": "skipped"},
    )
    assert result.returncode != 0


def resolve(tmp_path, filters, count):
    command = step("changes", id="scope")["run"]
    out = tmp_path / "outputs"
    result = subprocess.run(
        ["bash", "-e", "-c", command],
        check=False,
        env={"PATH": os.environ["PATH"], "FILTER_OUTPUTS": json.dumps(filters),
             "GITHUB_OUTPUT": str(out), "GITHUB_SHA": PROOF.checkout, "CHANGED_FILES": count},
        text=True, capture_output=True,
    )
    if result.returncode:
        assert not out.exists()
        return None
    return dict(line.split("=") for line in out.read_text().splitlines())


def affected_count(paths, patterns):
    includes = [p for p in patterns if not p.startswith("!")]
    excludes = [p[1:] for p in patterns if p.startswith("!")]
    return sum(matches(path, includes) and not matches(path, excludes) for path in paths)


def matches(path, patterns):
    return any(fnmatchcase(path, pattern) for pattern in patterns)


def filters_for(*paths):
    # Exercise the simple globs used here. The pinned action runs on GitHub.
    rules = yaml.load(step("changes", id="filter")["with"]["filters"], Loader=yaml.BaseLoader)
    flags = {}
    for key, patterns in rules.items():
        selected = affected_count(paths, patterns)
        flags[key] = "true" if selected else "false"
        flags[f"{key}_count"] = str(selected)
    return flags


@pytest.mark.parametrize("path", [
    "pyproject.toml", ".github/requirements/fast-ci-linux.lock.txt", "tools/check_fast_ci_python_lock.py",
    "tools/saved_v2_impact.py", "tools/critical_costs.py", "tools/verify_critical_matrix.py",
    "tools/fast_ci_critical_witness.json",
    "tools/pytest_telemetry.py", "tools/tests/test_audit_earth_packages.py", "tools/audit_earth_packages.py",
    ".github/workflows/ci.yml", "tests/conftest.py", "tests/api/support.py", "tests/api/test_changed.py",
    ".gitignore",
    "src/beta_engine/unknown.py", "pytest.ini", "pytest.toml", "config/reference_packages/input.json",
    "tools/suite_inventory/evidence.py", "tools/audit_fax_native_playability.py",
    "tools/audit_native_signed_seasons.py", ".github/workflows/saved-v2-acceptance.yml",
    ".github/workflows/claude-native-readers-acceptance.yml", "scripts/admin_first_tournament_smoke.py",
    "scripts/admin_large_cohort_browser.py", "scripts/admin_world_country_checks.py", "web/package-lock.json",
    "web/acceptance/prealpha_shell_browser_smoke.py", "tests/application/test_earth_seed_progress.py",
])
def test_mixed_and_single_backend_changes_keep_all_critical_cases(path):
    for paths in ((path,), (path, "config/earth_research/input.json", "docs/note.md")):
        flags = filters_for(*paths)
        assert flags["backend"] == flags["backend_core"] == "true"
        assert int(flags["backend_count"]) + int(flags["outside_critical_count"]) == len(paths)


@pytest.mark.parametrize("path", ["docs/notes.md", "config/earth_research/input.json", "src/engine.py"])
def test_checked_filter_outputs_preserve_docs_focused_and_critical_paths(tmp_path, path):
    flags = filters_for(path)
    assert flags["backend_core"] == flags["backend"]
    assert flags["backend"] == ("false" if path == "docs/notes.md" else "true")
    result = resolve(tmp_path, flags, "1")
    assert result == {key: flags[key] for key in JOBS["changes"]["outputs"]}


def test_earth_keeps_explicit_validation_alongside_other_critical_consumers():
    focused = step("backend-preflight", name="Run focused Earth-data validation")
    assert focused["if"] == "needs.changes.outputs.earth_data == 'true'"
    assert "GITHUB_EVENT_NAME=earth_validation" in focused["run"]
    assert "tests/application/test_earth_seed_progress.py" in focused["run"]
    for path in ("tests/application/test_earth_seed_progress.py", "config/earth_research/atp_earth.json"):
        flags = filters_for(path)
        assert flags["earth_data"] == flags["backend_core"] == "true"


OWNERS = {
    "full_simulation_boundary_targets_browser": "prealpha-full-simulation-boundary-targets-browser",
    "saved_player_replay_browser_checks": "prealpha-saved-player-replay-browser",
    "saved_tour_calendar_browser_checks": "prealpha-saved-player-replay-browser",
    "edition_entry_timing_browser": "edition-entry-timing",
    "player_career_browser_acceptance": "claude-native-readers-acceptance",
    "season_archive_browser_acceptance": "claude-native-readers-acceptance",
    "follow_alerts_browser_acceptance": "claude-native-readers-acceptance",
}


def check_browser_owner(name, owner):
    path = f"scripts/{name}.py"
    workflow = yaml.load((ROOT / ".github/workflows" / f"{owner}.yml").read_text(), Loader=yaml.BaseLoader)
    assert "workflow_dispatch" in workflow["on"]
    assert any(fnmatchcase(path, p) for p in workflow["on"]["pull_request"]["paths"])
    assert_browser_command(workflow, owner, name, path)


def assert_browser_command(workflow, owner, name, path):
    commands = "\n".join(s.get("run", "") for job in workflow["jobs"].values() for s in job["steps"])
    if owner == "prealpha-saved-player-replay-browser":
        assert "python scripts/admin_first_tournament_smoke.py" in commands and "--saved-tour" in commands
        assert f"from {name} import" in (ROOT / "scripts/admin_first_tournament_smoke.py").read_text()
    elif owner == "claude-native-readers-acceptance":
        assert name.removesuffix("_browser_acceptance") in workflow["jobs"]["browser"]["strategy"]["matrix"]["script"]
        assert "scripts/${SCRIPT}_browser_acceptance.py" in commands
    else:
        assert f"python {path}" in commands


def test_every_exception_retains_its_dedicated_browser_gate():
    rules = yaml.load(step("changes", id="filter")["with"]["filters"], Loader=yaml.BaseLoader)
    exclusions = {p[1:] for p in rules["backend_core"] if p.startswith("!")}
    assert exclusions == {f"scripts/{name}.py" for name in OWNERS}
    for name, owner in OWNERS.items():
        check_browser_owner(name, owner)


@pytest.mark.parametrize("path", ["web/package.json", "web/src/main.ts", *(f"scripts/{key}.py" for key in OWNERS)])
def test_reviewed_noncritical_paths_do_not_trigger_unrelated_backend_jobs(tmp_path, path):
    flags = filters_for(path, "docs/note.md")
    result = resolve(tmp_path, flags, "2")
    assert result["backend"] == result["backend_core"] == "false"


@pytest.mark.parametrize("paths, count", [
    (["docs/only.md"], "2"),  # partial API response
    (["docs/new.md", "docs/old.md"], "1"),  # rename expanded to both paths
    (["unknown/helper.py"], "1"),
    (["unknown/helper.py", "docs/new.md"], "2"),
    (["unknown/helper.py", "config/earth_research/day.json"], "2"),
])
def test_unaccounted_changes_expand_the_matrix(tmp_path, paths, count):
    result = resolve(tmp_path, filters_for(*paths), count)
    assert result["backend"] == result["backend_core"] == result["frontend"] == "true"


@pytest.mark.parametrize("change", [
    {"all_paths_count": None}, {"all_paths_count": "0"}, {"all_paths": "false"},
    {"outside_critical_count": "0"}, {"outside_critical": "false"},
])
def test_all_false_or_incomplete_witness_never_suppresses_the_matrix(tmp_path, change):
    flags = {**filters_for("docs/demo.md"), **change, "docs_only": "false", "docs_only_count": "0"}
    assert resolve(tmp_path, flags, "1")["backend_core"] == "true"


@pytest.mark.parametrize("change", [
    {"backend_core": "null"}, {"backend": ""}, {"backend_core": "false"},
    {"backend_count": "0"}, {"backend_core_count": "2"}, {"frontend_count": None},
])
def test_failed_selector_cannot_publish_outputs(tmp_path, change):
    assert resolve(tmp_path, {**filters_for("pyproject.toml"), **change}, "1") is None


@pytest.mark.parametrize("count", ["", "?", "0", "3001"])
def test_unbounded_file_lists_expand_fast_ci(tmp_path, count):
    scope = resolve(tmp_path, filters_for("docs/notes.md"), count)
    assert scope["backend"] == scope["backend_core"] == scope["frontend"] == "true"
    assert scope["docs_only"] == "false"


def live_pair(row):
    state, ref, head, base, valid = row
    return pytest.param((state, ref, head, base), valid, id="-".join(map(str, row)))


@pytest.mark.parametrize("pair, valid", [live_pair(row) for row in (
    ("open", "buuk", HEAD, PROOF.base, True),
    ("open", "buuk", HEAD, PROOF.checkout, False),
    ("open", "buuk", PROOF.checkout, PROOF.base, False),
    ("open", "other", HEAD, PROOF.base, False),
    ("closed", "buuk", HEAD, PROOF.base, False),
    ("unavailable", "buuk", HEAD, PROOF.base, False),
)])
def test_stale_pair_or_lookup_failure_prevents_publication(pair, valid):
    state, ref, head, base = pair
    freshness = step("backend-tests", name="Require this PR head and the live base before publishing")
    changes = JOBS["changes"]["steps"]
    assert changes.index(step("changes", id="filter")) < changes.index(freshness) < changes.index(step("changes", id="scope"))
    assert GATE["steps"].index(freshness) < GATE["steps"].index(step("backend-tests", name="Publish per-case outcomes"))
    assert GATE["permissions"] == {"contents": "read", "pull-requests": "read"}
    fake = """
gh() {
  test "$STATE" != "unavailable" || return 1
  case "$2" in
    repos/test/project/pulls/42) printf '%s\\t%s\\t%s\\n' "$STATE" "$REF" "$CURRENT_HEAD" ;;
    repos/test/project/git/ref/heads/buuk) echo "$CURRENT_BASE" ;;
    *) return 1 ;;
  esac
}
"""
    result = subprocess.run(
        ["bash", "-eo", "pipefail", "-c", fake + freshness["run"]],
        check=False,
        env={"STATE": state, "REF": ref, "CURRENT_HEAD": head, "CURRENT_BASE": base, "PR_NUMBER": "42",
             "GITHUB_REPOSITORY": "test/project", "GITHUB_BASE_REF": "buuk", "HEAD_SHA": HEAD, "BASE_SHA": PROOF.base},
    )
    assert (result.returncode == 0) is valid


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


def test_selector_audit_covers_its_explicit_modules_and_telemetry_inputs():
    from tools.selector_collection import CONSUMERS, OUTCOME, PROVIDER, TOURNAMENT

    source = ROOT / ".github/workflows/test-suite-selector-audit.yml"
    spec = yaml.load(source.read_text(), Loader=yaml.BaseLoader)
    paths = spec["on"]["pull_request"]["paths"]
    required = {
        str(source.relative_to(ROOT).as_posix()), *CONSUMERS, OUTCOME, PROVIDER, TOURNAMENT,
        "tools/pytest_telemetry.py", "tools/selector_collection.py", "tools/verify_critical_matrix.py",
        "tools/fast_ci_critical_witness.json", "tools/tests/**", ".github/requirements/fast-ci-linux.lock.txt",
        "tests/conftest.py", "tests/api/conftest.py", "pyproject.toml",
    }
    assert required <= set(paths)
    assert len(set(paths)) == len(paths)
