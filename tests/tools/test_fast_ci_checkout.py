"""Require a clean PR merge, matching environment and real pytest execution."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tools.pytest_telemetry import (
    EXTERNAL_INPUTS,
    fast_ci_identity,
    host_qualification,
    platform_diagnostic,
)
from tools.verify_critical_matrix import (
    CriticalRun,
    HOST_COMPONENTS,
    PLAN_SCHEMA,
    valid_digest,
    Proof,
    attempt_number,
    check_plan,
    checkout_proof,
    outcome,
    ordered_node_digest,
    read_events,
)

ROOT = Path(__file__).resolve().parents[2]
PROOF = Proof("b" * 40, "c" * 40, 2, "d" * 64)


def load(path):
    summary = json.loads((path / "summary.json").read_bytes())
    return summary, [json.loads(row) for row in (path / "events.jsonl").read_bytes().splitlines()]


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


def run_partition(head, directory, leak=False, *, reference=None):
    command = [sys.executable, str(ROOT / "tools/run_pr_critical_shard.py"), "--partition", "0",
               "--partitions", "1", "--telemetry-dir", str(directory)]
    if reference is not None:
        command.extend(("--collection-reference", str(reference)))
    return subprocess.run(
        command,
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
    assert summary["schema_version"] == PLAN_SCHEMA
    if sys.platform.startswith("linux"):
        host = summary["identity"]["host"]
        assert set(host) == set(HOST_COMPONENTS)
        assert all(valid_digest(value) for value in host.values())
    assert summary["identity"]["lock_sha256"] == checkout_proof(head, base, merge, 1).lock
    assert any(row["kind"] == "fixture_setup" for row in rows)
    nodes, phases = read_events(directory / "events.jsonl", summary, strict=True)
    assert nodes == ["test_example.py::test_sample"]
    assert summary["partition_node_sha256"] == [ordered_node_digest(nodes)]
    check_plan(summary, 0, len(nodes))
    assert outcome(nodes[0], phases[nodes[0]]) == "passed"
    if leak:
        assert result.returncode != 0 and summary["exit_code"] is None
        assert "GLOBAL_SLOT_PREPARED_DATABASE" in result.stderr
        assert "/private/source" not in result.stderr
    else:
        assert result.returncode == summary["exit_code"] == 0, result.stderr


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux host proof only")
def test_missing_collection_stops_real_partition_before_any_pytest_event(checkout, tmp_path, monkeypatch):
    head, *_ = checkout
    monkeypatch.setenv("GITHUB_RUN_ID", "123")
    monkeypatch.setenv("GITHUB_RUN_ATTEMPT", "2")
    directory = tmp_path / "report"
    reference = tmp_path / "missing-reference"
    reference.mkdir()
    result = run_partition(head, directory, reference=reference)
    summary, rows = load(directory)
    assert result.returncode != 0 and summary["exit_code"] is None
    assert "Missing telemetry for collection" in result.stderr
    assert not rows and summary["selected_cases"] is None


def test_live_shard_cannot_omit_collection_reference(checkout, tmp_path, monkeypatch):
    head, *_ = checkout
    monkeypatch.setenv("GITHUB_JOB", "backend-critical-shards")
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    result = run_partition(head, tmp_path / "no-report")
    assert result.returncode != 0
    assert "Live critical shards require --collection-reference" in result.stderr
    assert not (tmp_path / "no-report").exists()


@pytest.mark.parametrize("variable", [
    "BETA_ENGINE_NEW_RUN_SAVED_STORAGE", "SQUASH_ENGINE_MODE", "SQUASH_GEN2_SERIAL_RESULT_BYTES",
    "G2_K27", "PYTHONHASHSEED", "PYTHONPATH", "PYTEST_ADDOPTS", "CXXFLAGS", "TZ",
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


@pytest.mark.parametrize("attempt", [True, 1.0, 0, -1, None])
def test_invalid_attempt_cannot_authenticate_a_checkout(attempt):
    with pytest.raises(ValueError, match="invalid PR identity"):
        checkout_proof("a" * 40, "b" * 40, "c" * 40, attempt)


@pytest.mark.parametrize("invalid", ["", "0", "01", "+1", "-1", " 1", "1 ", "1\n", "1_0", "１", True, 1])
def test_strict_identity_rejects_ambiguous_run_and_attempt_ids(invalid):
    with pytest.raises(ValueError, match="canonical positive"):
        CriticalRun(invalid, "a" * 40, PROOF)
    with pytest.raises(ValueError, match="canonical positive"):
        attempt_number(invalid)
    assert attempt_number("11") == 11


def test_a_directly_constructed_proof_must_also_have_a_real_identity():
    with pytest.raises(ValueError, match="proof identity"):
        Proof(PROOF.base, PROOF.checkout, True, PROOF.lock)
    with pytest.raises(ValueError, match="proof identity"):
        Proof(PROOF.base, "stale", 1, PROOF.lock)
    with pytest.raises(ValueError, match="lock digest"):
        Proof(PROOF.base, PROOF.checkout, 1, "a" * 63)
    with pytest.raises(ValueError, match="PR head digest"):
        CriticalRun("1", "a" * 39, PROOF)


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="Linux host proof only")
def test_real_host_manifest_is_stable_without_disclosing_paths(capsys):
    first = host_qualification()
    assert set(first) == set(HOST_COMPONENTS)
    assert all(valid_digest(value) for value in first.values())
    assert host_qualification(report_platform=True) == first
    line = capsys.readouterr().out.strip()
    assert line.startswith("PYTEST_HOST_PLATFORM ")
    diagnostic = json.loads(line.removeprefix("PYTEST_HOST_PLATFORM "))
    assert diagnostic["platform"] == first["platform"]
    assert set(diagnostic["components"]) == {
        "distribution", "kernel", "architecture", "libc", "byteorder", "privilege",
    }
    assert all(valid_digest(value) for value in diagnostic["components"].values())


def test_platform_diagnostic_localizes_a_change_without_raw_values():
    first = {"distribution": ["ubuntu", "26.04"], "kernel": "example-kernel-a",
             "architecture": "x86_64", "libc": ["glibc", "example"], "byteorder": "little",
             "privilege": False}
    before = platform_diagnostic(first)
    after = platform_diagnostic({**first, "kernel": "example-kernel-b"})
    assert before["platform"] != after["platform"]
    assert {key for key, value in before["components"].items()
            if value != after["components"][key]} == {"kernel"}
    assert "example-kernel" not in json.dumps(before)


def test_leaked_image_cannot_replace_the_original_runner_receipt(checkout, tmp_path, monkeypatch):
    head, *_ = checkout
    monkeypatch.setenv("ImageVersion", "20261129.15.1")
    monkeypatch.setenv("CHANGE_SETTING", "ImageVersion")
    directory = tmp_path / "report"
    result = run_partition(head, directory)
    summary, _ = load(directory)
    assert summary["runner_image"] == "20261129.15.1"
    assert result.returncode != 0 and summary["exit_code"] is None
    assert "Critical test environment changed during pytest" in result.stderr
    assert "private-value" not in result.stdout + result.stderr
