"""Focused authority tests for release evidence; no production simulation runs."""
from __future__ import annotations

from datetime import datetime
import hashlib
import json
from pathlib import Path
import subprocess
import sys

import pytest

from tools.release_evidence import (
    CommandSpec,
    artifact,
    gate_state,
    prepare_output,
    run_command,
    source_identity,
    validate_sha,
    validate_standalone,
)

pytestmark = pytest.mark.pr_critical

SHA = "a" * 40
OTHER_SHA = "b" * 40
CHECKS = (
    "empty_run", "manual_players", "standalone_match",
    "explicit_save", "process_restart", "historical_integrity",
)


def write_report(path: Path, report: dict) -> None:
    path.write_text(json.dumps(report), encoding="utf-8")


@pytest.fixture
def standalone_report(tmp_path):
    payload = b'{"fixture":"two-manual-players","seed":41}\n'
    input_path = tmp_path / "input.json"
    input_path.write_bytes(payload)
    report = {
        "schema_version": "prealpha_standalone_evidence.v1",
        "tested_sha": SHA,
        "status": "passed",
        "checks": {key: {"status": "passed"} for key in CHECKS},
        "configuration": {"seed": 41, "weeks_per_season": 61},
        "identities": {
            "run_id": "test-run", "branch_id": "test-branch",
            "saved_revision_id": "test-saved",
        },
        "input": {
            "path": input_path.name,
            "sha256": hashlib.sha256(payload).hexdigest(),
        },
    }
    path = tmp_path / "standalone.json"
    write_report(path, report)
    return path, report


@pytest.fixture
def git_source(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    subprocess.run(["git", "init", "-q"], cwd=root, check=True, capture_output=True)
    (root / "input.txt").write_text("original\n", encoding="utf-8")
    subprocess.run(
        ["git", "add", "input.txt"], cwd=root, check=True, capture_output=True
    )
    subprocess.run(
        [
            "git", "-c", "user.name=Acceptance test",
            "-c", "user.email=acceptance-test@example.invalid",
            "-c", "commit.gpgsign=false", "commit", "-qm", "Fixture",
        ],
        cwd=root, check=True, capture_output=True,
    )
    sha = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=root, text=True
    ).strip()
    return root, sha


def make_symlink(link: Path, target: Path, *, directory: bool = False) -> None:
    try:
        link.symlink_to(target, target_is_directory=directory)
    except (OSError, NotImplementedError) as exc:
        pytest.skip(f"This host does not permit symlink creation: {type(exc).__name__}")


def test_validate_sha_accepts_only_the_exact_clean_full_pin():
    validate_sha(SHA, SHA)


@pytest.mark.parametrize("expected", [
    "", "buuk", "a" * 7, "a" * 39, "a" * 41,
    "A" * 40, "g" * 40, SHA + "\n",
])
def test_validate_sha_rejects_noncanonical_pins(expected):
    with pytest.raises(ValueError, match="exact full checkout SHA"):
        validate_sha(expected, expected)


@pytest.mark.parametrize("actual", [OTHER_SHA, "a" * 7, "", SHA + "\n"])
def test_validate_sha_rejects_a_foreign_or_incomplete_checkout(actual):
    with pytest.raises(ValueError, match="exact full checkout SHA"):
        validate_sha(SHA, actual)


@pytest.mark.parametrize("dirty", [" M input.txt\n", "?? injected.py\n"])
def test_validate_sha_rejects_tracked_and_untracked_changes(dirty):
    with pytest.raises(ValueError, match="clean tracked and untracked source"):
        validate_sha(SHA, SHA, dirty)


def test_source_identity_reads_actual_git_identity(git_source):
    root, sha = git_source
    assert source_identity(sha, root) == {
        "tested_sha": sha,
        "tracked_and_untracked_source_clean": True,
    }
    with pytest.raises(ValueError, match="exact full checkout SHA"):
        source_identity(OTHER_SHA, root)


@pytest.mark.parametrize("change", ["tracked", "untracked"])
def test_rechecking_source_catches_changes_after_an_initial_pass(git_source, change):
    root, sha = git_source
    source_identity(sha, root)
    filename = "input.txt" if change == "tracked" else "unexpected.py"
    (root / filename).write_text("changed after acceptance started\n", encoding="utf-8")
    with pytest.raises(ValueError, match="clean tracked and untracked source"):
        source_identity(sha, root)


def test_prepare_output_creates_an_exclusive_directory_outside_checkout(tmp_path):
    root = tmp_path / "source"
    root.mkdir()
    output = prepare_output(tmp_path / "evidence", root)
    assert output == (tmp_path / "evidence").resolve()
    assert output.is_dir()
    assert list(output.iterdir()) == []


@pytest.mark.parametrize("stale", [False, True])
def test_prepare_output_never_reuses_a_previous_attempt(tmp_path, stale):
    root = tmp_path / "source"
    root.mkdir()
    output = tmp_path / "evidence"
    output.mkdir()
    if stale:
        (output / "standalone.json").write_text(
            '{"status":"passed"}', encoding="utf-8"
        )
    with pytest.raises(FileExistsError):
        prepare_output(output, root)
    assert (output / "standalone.json").exists() is stale


@pytest.mark.parametrize("subdirectory", ["", "evidence", "nested/../evidence"])
def test_prepare_output_rejects_source_checkout_locations(tmp_path, subdirectory):
    root = tmp_path / "source"
    root.mkdir()
    with pytest.raises(ValueError, match="outside the source checkout"):
        prepare_output(root / subdirectory, root)


def test_artifact_records_the_actual_file_bytes(tmp_path):
    payload = b"actual evidence\x00\n"
    (tmp_path / "report.bin").write_bytes(payload)
    assert artifact(tmp_path, Path("report.bin")) == {
        "path": "report.bin",
        "sha256": hashlib.sha256(payload).hexdigest(),
        "bytes": len(payload),
    }


@pytest.mark.parametrize("relative", [True, False])
def test_artifact_rejects_paths_escaping_its_evidence_root(tmp_path, relative):
    root = tmp_path / "evidence"
    root.mkdir()
    outside = tmp_path / "outside.json"
    outside.write_text("external", encoding="utf-8")
    path = Path("../outside.json") if relative else outside
    with pytest.raises(ValueError, match="Missing or escaping"):
        artifact(root, path)


@pytest.mark.parametrize("path", [Path("missing.json"), Path(".")])
def test_artifact_requires_an_existing_regular_file(tmp_path, path):
    with pytest.raises(ValueError, match="Missing or escaping"):
        artifact(tmp_path, path)


@pytest.mark.parametrize("directory", [False, True])
def test_artifact_rejects_even_in_root_symlink_targets(tmp_path, directory):
    target = tmp_path / "real"
    if directory:
        target.mkdir()
        (target / "report.json").write_text("evidence", encoding="utf-8")
    else:
        target.write_text("evidence", encoding="utf-8")
    link = tmp_path / "link"
    make_symlink(link, target, directory=directory)
    path = link / "report.json" if directory else link
    with pytest.raises(ValueError, match="Symlink"):
        artifact(tmp_path, path)


def execute_child(tmp_path, code, *, timeout=10, overrides=None):
    evidence = tmp_path / "command-evidence"
    evidence.mkdir(exist_ok=True)
    spec = CommandSpec(
        [sys.executable, "-u", "-c", code],
        cwd=tmp_path, label="child", timeout=timeout, env_overrides=overrides,
    )
    record = run_command(spec, evidence=evidence)
    return record, evidence

def test_nonzero_process_exit_overrides_a_printed_passing_result(tmp_path):
    record, evidence = execute_child(
        tmp_path,
        'import sys; print(\'{"status":"passed"}\'); sys.exit(7)',
    )
    assert record["status"] == "failed"
    assert record["returncode"] == 7
    assert record["timed_out"] is False
    log = evidence / record["log"]["path"]
    assert '"status":"passed"' in log.read_text(encoding="utf-8")
    assert record["log"]["sha256"] == hashlib.sha256(log.read_bytes()).hexdigest()


def test_process_gets_acceptance_environment_and_captures_both_streams(
    tmp_path, monkeypatch
):
    monkeypatch.setenv("GITHUB_EVENT_NAME", "pull_request")
    overrides = {"GITHUB_EVENT_NAME": "prealpha_release_acceptance"}
    record, evidence = execute_child(
        tmp_path,
        'import os, sys; print(os.environ["GITHUB_EVENT_NAME"]); '
        'print("stderr evidence", file=sys.stderr)',
        overrides=overrides,
    )
    assert record["status"] == "passed"
    assert record["returncode"] == 0
    assert record["environment_overrides"] == overrides
    assert record["cwd"] == str(tmp_path)
    assert record["argv"][:3] == [sys.executable, "-u", "-c"]
    assert record["timeout_seconds"] == 10
    assert record["elapsed_seconds"] >= 0
    assert datetime.fromisoformat(record["started_at_utc"]).tzinfo is not None
    assert datetime.fromisoformat(record["finished_at_utc"]).tzinfo is not None
    text = (evidence / record["log"]["path"]).read_text(encoding="utf-8")
    assert "prealpha_release_acceptance" in text
    assert "stderr evidence" in text
    assert "pull_request" not in text


def test_command_timeout_is_a_failure_with_retained_log(tmp_path):
    record, evidence = execute_child(
        tmp_path, 'import time; print("started", flush=True); time.sleep(30)',
        timeout=1,
    )
    assert record["status"] == "failed"
    assert record["timed_out"] is True
    assert record["returncode"] is not None
    assert "timeout" in record["error"]
    assert (evidence / record["log"]["path"]).is_file()


def test_missing_executable_is_a_recorded_failure(tmp_path):
    spec = CommandSpec(
        [str(tmp_path / "does-not-exist")],
        cwd=tmp_path, label="missing", timeout=1,
    )
    record = run_command(spec, evidence=tmp_path)
    assert record["status"] == "failed"
    assert record["returncode"] is None
    assert "FileNotFoundError" in record["error"]
    assert record["log"]["path"] == "missing.log"


def test_repeated_command_label_cannot_reuse_old_successful_output(tmp_path):
    first, evidence = execute_child(tmp_path, 'print("old success")')
    assert first["status"] == "passed"
    marker = tmp_path / "second-command-executed"
    spec = CommandSpec(
        [
            sys.executable, "-c",
            "import pathlib, sys; pathlib.Path(sys.argv[1]).touch()", str(marker),
        ],
        cwd=tmp_path, label="child", timeout=10,
    )
    second = run_command(spec, evidence=evidence)
    assert second["status"] == "failed"
    assert "FileExistsError" in second["error"]
    assert not marker.exists()


@pytest.mark.parametrize("label,timeout", [
    ("../escape", 1), ("", 1), ("UPPER", 1), ("valid", 0), ("valid", -1),
])
def test_invalid_command_controls_never_start_a_child(tmp_path, label, timeout):
    with pytest.raises(ValueError, match="Invalid command"):
        spec = CommandSpec(
            [sys.executable, "-c", "raise RuntimeError('must not execute')"],
            cwd=tmp_path, label=label, timeout=timeout,
        )
        run_command(spec, evidence=tmp_path)
    assert list(tmp_path.iterdir()) == []


def test_valid_standalone_report_binds_all_stages_source_and_input(standalone_report):
    path, report = standalone_report
    assert validate_standalone(path, SHA, CHECKS) == report


@pytest.mark.parametrize("field,value", [
    ("tested_sha", OTHER_SHA),
    ("schema_version", "other.v1"),
    ("status", "skipped"),
    ("status", "failed"),
])
def test_standalone_rejects_a_foreign_or_unsuccessful_report(
    standalone_report, field, value
):
    path, report = standalone_report
    report[field] = value
    write_report(path, report)
    with pytest.raises(ValueError):
        validate_standalone(path, SHA, CHECKS)


@pytest.mark.parametrize("field", [
    "tested_sha", "checks", "input", "configuration", "identities",
])
def test_standalone_rejects_missing_required_evidence(standalone_report, field):
    path, report = standalone_report
    report.pop(field)
    write_report(path, report)
    with pytest.raises(ValueError):
        validate_standalone(path, SHA, CHECKS)


@pytest.mark.parametrize("status", ["pending", "skipped", "blocked", "failed", "running"])
def test_top_level_pass_cannot_hide_a_nonpassing_required_stage(
    standalone_report, status
):
    path, report = standalone_report
    report["checks"]["process_restart"]["status"] = status
    write_report(path, report)
    with pytest.raises(ValueError, match="every required stage"):
        validate_standalone(path, SHA, CHECKS)


def test_top_level_pass_cannot_hide_an_absent_required_stage(standalone_report):
    path, report = standalone_report
    report["checks"].pop("historical_integrity")
    write_report(path, report)
    with pytest.raises(ValueError, match="every required stage"):
        validate_standalone(path, SHA, CHECKS)


def test_standalone_rejects_changed_input_bytes_after_success(standalone_report):
    path, report = standalone_report
    (path.parent / report["input"]["path"]).write_text(
        "different fixture", encoding="utf-8"
    )
    with pytest.raises(ValueError, match="recorded bytes"):
        validate_standalone(path, SHA, CHECKS)


def test_standalone_rejects_a_forged_input_hash(standalone_report):
    path, report = standalone_report
    report["input"]["sha256"] = "0" * 64
    write_report(path, report)
    with pytest.raises(ValueError, match="recorded bytes"):
        validate_standalone(path, SHA, CHECKS)


def test_standalone_rejects_missing_input_file(standalone_report):
    path, report = standalone_report
    (path.parent / report["input"]["path"]).unlink()
    with pytest.raises(ValueError, match="Missing or escaping"):
        validate_standalone(path, SHA, CHECKS)


@pytest.mark.parametrize("status", [
    "pending", "running", "skipped", "blocked", "failed",
])
def test_gate_keeps_every_nonpassing_required_case_outstanding(status):
    rows = [
        {"id": "completed", "required": True, "status": "passed"},
        {"id": "still-required", "required": True, "status": status},
        {"id": "optional", "required": False, "status": "pending"},
    ]
    state = gate_state(rows)
    assert state["evidence_status"] == "incomplete"
    assert state["outstanding_required_checks"] == ["still-required"]
    assert state["release_approved"] is False
    assert state["owner_decision_required"] is True


def test_all_passing_evidence_still_cannot_approve_a_release():
    rows = [
        {"id": name, "required": True, "status": "passed"}
        for name in ("build", "standalone", "history")
    ]
    state = gate_state(rows)
    assert state["evidence_status"] == "complete"
    assert state["outstanding_required_checks"] == []
    assert state["release_approved"] is False
    assert state["owner_decision_required"] is True
    assert state["external_release_clearance"] == "not_assessed"


def test_invalid_source_prevents_complete_evidence_even_when_all_cases_pass():
    state = gate_state(
        [{"id": "standalone", "required": True, "status": "passed"}],
        source_valid=False,
    )
    assert state["evidence_status"] == "invalid_source"
    assert state["release_approved"] is False


def test_empty_catalog_cannot_claim_complete_evidence():
    state = gate_state([])
    assert state["evidence_status"] == "incomplete"
    assert state["outstanding_required_checks"] == ["missing_release_catalog"]
    assert state["release_approved"] is False
