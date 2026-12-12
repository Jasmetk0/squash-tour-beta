"""Synthetic baseline-validator contracts; these fixtures are not product execution."""
from __future__ import annotations

from copy import deepcopy
from pathlib import Path, PureWindowsPath
import shutil

import pytest

from tests.tools.test_release_browser_evidence import browser_report as make_browser_report
from tests.tools.w30_evidence_fixture import SHA, W30Fixture
from tools import release_calendar_baseline as baseline
from tools.release_evidence import ROOT, artifact, json_digest, sha256_file, write_json

pytestmark = pytest.mark.pr_critical
REMOTE = PureWindowsPath("D:/a/_temp/calendar-baseline")
CHECKOUT = PureWindowsPath("D:/a/squash-tour-beta/squash-tour-beta")
PYTHON = "D:\\a\\_temp\\calendar-venv\\Scripts\\python.exe"
NPM = "C:\\hostedtoolcache\\windows\\node\\22\\x64\\npm.cmd"


class BaselineFixture:
    def __init__(self, root: Path):
        self.root, self.path = root, root / "matrix.json"
        root.mkdir()
        for directory in ("w30", "manual-pair-browser", "standalone", "desktop"):
            (root / directory).mkdir()
        fixture = W30Fixture(root / "w30")
        for process in fixture.report["processes"]:
            process.update(platform="win32", termination_method="TerminateProcess",
                           returncode=1, database_path=str(REMOTE / "w30/acceptance.sqlite"))
        for event in fixture.report["restart_events"]:
            event["database_path"] = str(REMOTE / "w30/acceptance.sqlite")
        fixture.persist()
        self.w30 = fixture.report
        _, self.browser = make_browser_report.__wrapped__(root / "manual-pair-browser")
        write_json(root / "manual-pair-browser/result.json", self.browser)
        self.standalone = self.make_standalone()
        self.frontend, self.windows, self.desktop = self.make_builds()
        self.report = {
            "schema_version": "internal_pre_alpha_acceptance.v1",
            "source_valid": True, "source": self.source(), "source_after": self.source(),
            "catalog_sha256": sha256_file(baseline.CATALOG),
            "layer": "bootstrap_browser_diagnostic_and_w30",
            "layer_status": "blocked", "diagnostic_status": "completed",
            "finished_at_utc": "2030-01-01T01:00:00+00:00", "failure": None,
            "gate": {"release_approved": False, "evidence_status": "incomplete"},
            "selected_ids": list(baseline.BASELINE_IDS), "environment": {"system": "Windows"},
            "executions": self.commands(), "checks": [],
        }
        self.make_rows()
        self.persist()

    @staticmethod
    def source():
        return {"tested_sha": SHA, "tracked_and_untracked_source_clean": True}

    def write(self, name, value):
        write_json(self.root / name, value)
        return artifact(self.root, self.root / name)

    def make_standalone(self):
        target = self.root / "standalone"
        write_json(target / "input.json", {"synthetic_validator_contract": True})
        checks = {}
        for identity in baseline.STANDALONE_IDS:
            write_json(target / (identity + ".json"), {"synthetic_stage": identity})
            checks[identity] = {
                "status": "passed", "evidence": [artifact(target, target / (identity + ".json"))],
            }
        result = {
            "schema_version": "prealpha_standalone_evidence.v1",
            "tested_sha": SHA, "expected_sha": SHA, "status": "passed",
            "release_approved": False, "source_mode": "production_http_sqlite_process",
            "configuration": {"fixture_scope": "synthetic_validator_contract"},
            "identities": {"run_id": "standalone-run", "branch_id": "standalone-branch",
                           "saved_revision_id": "standalone-saved", "match_id": "standalone-match"},
            "input": artifact(target, target / "input.json"), "checks": checks,
        }
        write_json(target / "result.json", result)
        return result

    def make_builds(self):
        (self.root / "build-dependencies.txt").write_bytes(b"synthetic installed metadata\n")
        shutil.copyfile(ROOT / ".github/requirements/windows-preview-win-amd64.lock.txt",
                        self.root / "build-dependencies.lock.txt")
        metadata = {
            "source_commit": SHA,
            "dependency_fingerprint": sha256_file(self.root / "build-dependencies.txt"),
            "dependency_lock_fingerprint": sha256_file(self.root / "build-dependencies.lock.txt"),
        }
        manifest = [{"path": "synthetic-file", "sha256": "1" * 64, "bytes": 12}]
        frontend = {
            "tested_sha": SHA, "package_lock_sha256": sha256_file(ROOT / "web/package-lock.json"),
            "files": deepcopy(manifest),
        }
        windows = {"build": metadata, "files": deepcopy(manifest)}
        desktop = {
            "status": "passed", "build": deepcopy(metadata), "run_id": "desktop-run",
            "revision_path": "desktop-initial-revision", "config_sha256": "2" * 64,
        }
        self.write("frontend-build.json", frontend)
        self.write("windows-build.json", windows)
        self.write("desktop/result.json", desktop)
        for name in ("created-runs.json", "offline-backup-proof.json"):
            self.write("desktop/" + name, {"synthetic_validator_contract": True})
        for name in ("created-run.png", "restored-run.png"):
            (self.root / "desktop" / name).write_bytes(b"synthetic image contract")
        return frontend, windows, desktop

    def commands(self):
        # Independent literal caller recipe, matching the existing production wrappers.
        arguments = [
            [PYTHON, "-m", "tools.release_w30", "--expected-sha", SHA,
             "--output", str(REMOTE / "w30")],
            [NPM, "--prefix", "web", "ci", "--ignore-scripts"],
            [NPM, "--prefix", "web", "run", "build"],
            [PYTHON, "-m", "tools.desktop.build_preview"],
            [PYTHON, "-m", "playwright", "install", "chromium"],
            [PYTHON, "tools/desktop/acceptance.py", "--package", "dist/SquashEnginePreview",
             "--evidence", str(REMOTE / "desktop")],
            [PYTHON, "-m", "tools.release_standalone", "--expected-sha", SHA,
             "--output", str(REMOTE / "standalone")],
            [PYTHON, "-m", "tools.release_manual_pair_browser", "--expected-sha", SHA,
             "--output", str(REMOTE / "manual-pair-browser")],
        ]
        rows = []
        for identity, argv in zip(baseline.COMMAND_IDS, arguments, strict=True):
            log = self.root / (identity + ".log")
            log.write_bytes(b"Synthetic validator contract; no actual command executed.\n")
            rows.append({
                "id": identity, "argv": argv, "cwd": str(CHECKOUT), "status": "passed",
                "returncode": 0, "timed_out": False,
                "started_at_utc": "2030-01-01T00:00:00+00:00",
                "finished_at_utc": "2030-01-01T00:01:00+00:00",
                "environment_overrides": {
                    "PYTHONPATH": str(CHECKOUT / "src") + ";" + str(CHECKOUT),
                    "GITHUB_EVENT_NAME": "internal_release_acceptance", "PYTHONOPTIMIZE": "0",
                }, "log": artifact(self.root, log),
            })
        return rows

    def row(self, identity):
        return next(row for row in self.report["checks"] if row["id"] == identity)

    def add_row(self, identity, configuration, source, paths):
        self.report["checks"].append({
            "id": identity, "status": "blocked" if identity == "manual_pair_browser" else "passed",
            "candidate_sha": SHA, "tested_sha": SHA,
            "configuration": deepcopy(configuration), "configuration_sha256": json_digest(configuration),
            "input": source, "command_ids": list(baseline.ROW_COMMANDS[identity]),
            "evidence": [artifact(self.root, path) for path in paths],
        })

    def make_rows(self):
        self.add_row("build_frontend", {"target": "TypeScript/Vite production frontend"},
                     {"package_lock_sha256": self.frontend["package_lock_sha256"]},
                     [self.root / "frontend-build.json"])
        self.add_row("build_windows", self.windows["build"],
                     {"source_sha": SHA,
                      "dependency_lock_sha256": self.windows["build"]["dependency_lock_fingerprint"]},
                     [self.root / name for name in (
                         "windows-build.json", "build-dependencies.txt", "build-dependencies.lock.txt")])
        self.add_row("desktop_restart", self.desktop["build"],
                     {key: self.desktop[key] for key in ("run_id", "revision_path", "config_sha256")},
                     [self.root / "desktop" / name for name in (
                         "result.json", "created-runs.json", "offline-backup-proof.json",
                         "created-run.png", "restored-run.png")])
        target = self.root / "standalone"
        for identity in baseline.STANDALONE_IDS:
            self.add_row(identity, self.standalone["configuration"],
                         {**artifact(self.root, target / "input.json"), **self.standalone["identities"],
                          "source_mode": "production_http_sqlite_process"},
                         [target / "result.json", target / "input.json", target / (identity + ".json")])
        for identity, directory, child, mode in (
            ("w30", "w30", self.w30, "synthetic_w30_production_http_sqlite"),
            ("manual_pair_browser", "manual-pair-browser", self.browser, "chromium_production_http_sqlite"),
        ):
            target = self.root / directory
            source = {**artifact(self.root, target / child["input"]["path"]),
                      **child["identities"], "source_mode": mode}
            if identity == "w30":
                source["materialized"] = True
            self.add_row(identity, child["configuration"], source,
                         [target / "result.json", target / child["input"]["path"],
                          *(target / item["path"] for item in child["artifacts"].values())])
        self.row("manual_pair_browser")["observed_blocker"] = deepcopy(self.browser["blocker"])

    def rehash_rows(self):
        for row in self.report["checks"]:
            row["configuration_sha256"] = json_digest(row["configuration"])
            row["evidence"] = [
                artifact(self.root, Path(reference["path"])) for reference in row["evidence"]]
            if "path" in row["input"]:
                row["input"].update(artifact(self.root, Path(row["input"]["path"])))

    def persist(self):
        write_json(self.path, self.report)


@pytest.fixture
def candidate(tmp_path):
    return BaselineFixture(tmp_path / "downloaded-calendar-baseline")


def reject(candidate, message):
    candidate.persist()
    with pytest.raises(ValueError, match=message):
        baseline.validate_baseline(candidate.path, SHA)


def test_windows_evidence_revalidates_after_download_to_another_host_path(candidate, tmp_path):
    moved = tmp_path / "relocated" / "calendar-baseline"
    shutil.copytree(candidate.root, moved)
    result = baseline.validate_baseline(moved / "matrix.json", SHA)
    assert result["environment"]["system"] == "Windows"
    assert result["gate"]["release_approved"] is False
    assert {row["status"] for row in result["checks"]} == {"passed", "blocked"}


@pytest.mark.parametrize("index", [0, 6, 7])
def test_child_command_cannot_name_another_sha_while_borrowing_valid_evidence(candidate, index):
    candidate.report["executions"][index]["argv"][4] = "b" * 40
    reject(candidate, "exact arguments")


@pytest.mark.parametrize("index", [0, 5, 6, 7])
def test_command_output_cannot_point_to_another_attempt(candidate, index):
    candidate.report["executions"][index]["argv"][-1] = str(REMOTE.parent / "another-attempt")
    reject(candidate, "exact arguments")


def test_desktop_cannot_claim_another_package(candidate):
    candidate.report["executions"][5]["argv"][3] = "dist/AnotherPackage"
    reject(candidate, "exact arguments")


@pytest.mark.parametrize("identity", baseline.BASELINE_IDS)
def test_rows_cannot_borrow_a_different_successful_command(candidate, identity):
    candidate.row(identity)["command_ids"] = (
        ["02-npm-install"] if identity == "w30" else ["01-w30"])
    reject(candidate, "exact commands")


@pytest.mark.parametrize("change", ["cwd", "pythonpath", "python", "npm", "log"])
def test_same_sha_command_does_not_authorize_another_execution_context(candidate, change):
    row = candidate.report["executions"][3]
    if change == "cwd":
        row["cwd"] = "D:\\another-checkout"
    elif change == "pythonpath":
        row["environment_overrides"]["PYTHONPATH"] = "D:\\another-checkout\\src"
    elif change == "python":
        row["argv"][0] = "D:\\another-python\\python.exe"
    elif change == "npm":
        candidate.report["executions"][2]["argv"][0] = "C:\\another-node\\npm.cmd"
    else:
        row["log"] = deepcopy(candidate.report["executions"][0]["log"])
    reject(candidate, "different source|source environment|exact arguments|another command")


@pytest.mark.parametrize("identity", ["w30", "manual_pair_browser", "desktop_restart", "empty_run"])
def test_rehashed_row_cannot_change_actual_run_identity(candidate, identity):
    candidate.row(identity)["input"]["run_id"] = "foreign-run"
    reject(candidate, "input identity")


@pytest.mark.parametrize("identity", ["w30", "manual_pair_browser", "desktop_restart", "explicit_save"])
def test_valid_unrelated_file_cannot_replace_row_proof(candidate, identity):
    candidate.row(identity)["evidence"] = [artifact(candidate.root, candidate.root / "frontend-build.json")]
    reject(candidate, "exact raw evidence")


def test_frontend_lock_claim_cannot_be_rehashed_to_unreviewed_bytes(candidate):
    candidate.frontend["package_lock_sha256"] = "f" * 64
    candidate.write("frontend-build.json", candidate.frontend)
    candidate.row("build_frontend")["input"]["package_lock_sha256"] = "f" * 64
    candidate.rehash_rows()
    reject(candidate, "reviewed package lock")


def test_rehashed_windows_lock_still_must_be_the_reviewed_source(candidate):
    lock = candidate.root / "build-dependencies.lock.txt"
    lock.write_bytes(lock.read_bytes() + b"# unreviewed replacement\n")
    digest = sha256_file(lock)
    candidate.windows["build"]["dependency_lock_fingerprint"] = digest
    candidate.desktop["build"]["dependency_lock_fingerprint"] = digest
    candidate.write("windows-build.json", candidate.windows)
    candidate.write("desktop/result.json", candidate.desktop)
    for identity in ("build_windows", "desktop_restart"):
        candidate.row(identity)["configuration"]["dependency_lock_fingerprint"] = digest
    candidate.row("build_windows")["input"]["dependency_lock_sha256"] = digest
    candidate.rehash_rows()
    reject(candidate, "differs from reviewed source")


def test_desktop_result_cannot_come_from_another_build(candidate):
    candidate.desktop["build"]["another_build"] = True
    candidate.write("desktop/result.json", candidate.desktop)
    candidate.row("desktop_restart")["configuration"] = deepcopy(candidate.desktop["build"])
    candidate.rehash_rows()
    reject(candidate, "another Windows build")


def test_w30_windows_identity_must_agree_with_command_output(candidate):
    for process in candidate.w30["processes"]:
        process["database_path"] = str(REMOTE.parent / "another-baseline/w30/acceptance.sqlite")
    for event in candidate.w30["restart_events"]:
        event["database_path"] = str(REMOTE.parent / "another-baseline/w30/acceptance.sqlite")
    candidate.write("w30/result.json", candidate.w30)
    candidate.rehash_rows()
    reject(candidate, "exact arguments")


def test_raw_w30_validation_is_not_replaced_by_matrix_status_or_rehashed_files(candidate):
    candidate.w30["checks"]["historical_integrity"]["status"] = "failed"
    candidate.write("w30/result.json", candidate.w30)
    candidate.rehash_rows()
    reject(candidate, "stage did not pass")


@pytest.mark.parametrize("change", ["source", "approval", "selection", "catalog", "host"])
def test_baseline_envelope_remains_fail_closed(candidate, change):
    report = candidate.report
    if change == "source":
        report["source_after"]["tested_sha"] = "b" * 40
    elif change == "approval":
        report["gate"]["release_approved"] = True
    elif change == "selection":
        report["selected_ids"].append("w30")
    elif change == "catalog":
        report["catalog_sha256"] = "e" * 64
    else:
        report["environment"]["system"] = "Linux"
    candidate.persist()
    with pytest.raises(ValueError):
        baseline.validate_baseline(candidate.path, SHA)


@pytest.mark.parametrize("change", ["skip", "fail", "timeout"])
def test_failed_or_unexecuted_command_never_validates(candidate, change):
    command = candidate.report["executions"][4]
    if change == "skip":
        command["status"] = "skipped"
    elif change == "fail":
        command["returncode"] = 1
    else:
        command["timed_out"] = True
    reject(candidate, "failed or did not finish")
