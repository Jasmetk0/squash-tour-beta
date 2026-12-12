"""Capture actual W61-to-W52 import behavior without approving calendar acceptance."""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import json
from pathlib import Path
import shutil
import sys
import time
import traceback

from tests.api.test_saved_revision_history_api import ApiServer, _request
from tools.release_calendar_checks import require
from tools.release_calendar_import_diagnostic import (
    CASES, CONFIGURATION, SCHEMA, SOURCE_FILES, TARGET, CapturedCase,
    acceptance_status, confirm_request, expected_input_bytes, read_signed_rows,
    source_document, validate_diagnostic,
)
from tools.release_evidence import (
    ROOT, artifact, environment, prepare_output, sha256_file, source_identity,
    utc_now, write_json,
)


class ImportCase:
    def __init__(self, path: Path, identity: str):
        self.path, self.identity = path, identity
        path.mkdir()
        self.input = path / "input.json"
        self.input.write_bytes(expected_input_bytes())
        self.original_input = sha256_file(self.input)
        self.database = path / "run.db"
        self.http: list[dict] = []
        self.snapshots: dict = {}
        self.instance = 0
        self.saved = False
        self.status = "running"
        self.error = None
        self.observed = None

    @contextmanager
    def application(self):
        self.instance += 1
        server = ApiServer(database_url=f"sqlite:///{self.database}")
        server.app.state.season_calendar_registry_path = self.input
        self.server = server
        try:
            with server:
                yield
        finally:
            runtime = getattr(server.app.state, "runtime", None)
            if runtime is not None:
                runtime.repository._engine.dispose()

    def request(self, label: str, specification: tuple) -> tuple[int, dict]:
        method, path, body, allowed = specification
        record = {
            "id": label, "method": method, "path": path, "request": body,
            "application_instance": self.instance, "base_url": self.server.base_url,
            "started_at_utc": utc_now(), "status": None, "response": None,
        }
        self.http.append(record)
        started = time.monotonic()
        try:
            status, response = _request(method, self.server.base_url + path, body)
            record.update(status=status, response=response)
            require(status in allowed, f"Unexpected HTTP {status} at {label}")
            return status, response
        except Exception as error:
            record["error"] = type(error).__name__ + ": " + str(error)
            raise
        finally:
            record.update(finished_at_utc=utc_now(), elapsed_seconds=time.monotonic() - started)
            write_json(self.path / "http.json", self.http)

    def create(self) -> None:
        clock = {key: value for key, value in TARGET.to_metadata().items() if key != "schema_version"}
        _, run = self.request("create", (
            "POST", "/run-containers", {"display_name": self.identity, "calendar": clock}, {201},
        ))
        self.scope = (run["run_id"], run["viewer_branch_id"])
        self.run_path = "/run-containers/" + self.scope[0]
        self.branch_path = self.run_path + "/branches/" + self.scope[1]
        self.packages = "/admin/runs/" + self.scope[0] + "/branches/" + self.scope[1] + "/packages"
        self.source_path = self.packages + "/source-calendar/2000-2001"

    def snapshot(self, phase: str) -> None:
        paths = {
            "run": self.run_path, "draft": self.branch_path + "/working-draft",
            "history": self.branch_path + "/saved-revisions", "packages": self.packages,
        }
        value = {
            key: self.request(phase + ":" + key, ("GET", path, None, {200}))[1]
            for key, path in paths.items()
        }
        value["saved_rows"] = read_signed_rows(self.database, self.scope)
        self.snapshots[phase] = value
        write_json(self.path / "snapshots.json", self.snapshots)

    def import_source(self) -> None:
        status, preview = self.request("preview", (
            "POST", self.source_path + "/preview", None, {200, 409},
        ))
        self.snapshot("after_preview")
        if status != 200:
            return
        status, applied = self.request("confirm", (
            "POST", self.source_path + "/confirm", confirm_request(preview, self.identity), {200, 409},
        ))
        self.snapshot("after_confirm")
        if status != 200:
            return
        status, _ = self.request("explicit_save", (
            "POST", self.branch_path + "/working-draft/save",
            {"expected_draft_version": applied["draft_version"]}, {201, 409},
        ))
        self.saved = status == 201
        self.snapshot("after_save")

    def run(self) -> None:
        try:
            with self.application():
                self.create()
                self.snapshot("before")
                self.import_source()
            if self.saved:
                with self.application():
                    self.snapshot("reopened")
            require(sha256_file(self.input) == self.original_input, "Disposable input changed")
            capture = {
                "http": self.http, "snapshots": self.snapshots,
                "source_document": source_document(self.input).model_dump(mode="json"),
            }
            self.observed = CapturedCase(self.identity, capture).validate()
            write_json(self.path / "observations.json", self.observed)
            self.status = "completed"
        except (Exception, KeyboardInterrupt) as error:
            self.status = "failed"
            self.error = type(error).__name__ + ": " + str(error)
            (self.path / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")

    def entry(self, output: Path) -> dict:
        names = {
            "input": "input.json", "http": "http.json", "snapshots": "snapshots.json",
            "observations": "observations.json", "database": "run.db",
        }
        return {
            "diagnostic_status": self.status, "error": self.error,
            "source_before_sha256": self.original_input,
            "source_after_sha256": sha256_file(self.input) if self.input.is_file() else None,
            "evidence": {
                key: artifact(output, self.path / name)
                for key, name in names.items() if (self.path / name).is_file()
            },
        }


def copied_sources(output: Path) -> list[dict]:
    references = []
    for name in SOURCE_FILES:
        source, target = ROOT / name, output / "source" / name
        require(source.is_file() and not source.is_symlink(), "Invalid source dependency: " + name)
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
        references.append({"source_path": name, "artifact": artifact(output, target)})
    return references


def execute(sha: str, output: Path) -> int:
    started = time.monotonic()
    report = {
        "schema_version": SCHEMA, "tested_sha": sha,
        "diagnostic_status": "running", "acceptance_status": "blocked",
        "release_approved": False, "error": None,
        "exit_code_scope": "diagnostic_collection_not_behavior_pass_or_release_approval",
        "source_before": source_identity(sha), "source_after": None,
        "configuration": CONFIGURATION, "started_at_utc": utc_now(),
        "finished_at_utc": None, "checkout_root": str(ROOT), "execution_root": str(output),
        "command": {"argv": list(sys.orig_argv), "cwd": str(ROOT), "returncode": None},
        "environment": environment("Disposable HTTP Calendar import diagnostic; Windows reference remains pending"),
        "source_files": [], "cases": {}, "artifacts": [],
    }
    write_json(output / "result.json", report)
    try:
        report["source_files"] = copied_sources(output)
        (output / "cases").mkdir()
        observations = {}
        for identity in CASES:
            case = ImportCase(output / "cases" / identity, identity)
            case.run()
            report["cases"][identity] = case.entry(output)
            if case.status == "completed":
                observations[identity] = case.observed
            write_json(output / "result.json", report)
        require(len(observations) == len(CASES), "A diagnostic case did not complete; inspect retained captures")
        report["acceptance_status"] = acceptance_status(observations)
        report["source_after"] = source_identity(sha)
        report["diagnostic_status"] = "completed"
        report["command"]["returncode"] = 0
    except (Exception, KeyboardInterrupt) as error:
        report.update(diagnostic_status="failed", error=type(error).__name__ + ": " + str(error))
        report["command"]["returncode"] = 1
        (output / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
    report.update(finished_at_utc=utc_now(), elapsed_seconds=time.monotonic() - started)
    report["artifacts"] = [
        artifact(output, path) for path in sorted(output.rglob("*"))
        if path.is_file() and path != output / "result.json"
    ]
    write_json(output / "result.json", report)
    if report["diagnostic_status"] == "completed":
        try:
            verified = validate_diagnostic(output / "result.json", sha)
            report["verified_observations"] = verified["verified_observations"]
        except Exception as error:
            report.update(diagnostic_status="failed", error=type(error).__name__ + ": " + str(error))
            report["command"]["returncode"] = 1
        write_json(output / "result.json", report)
    print(json.dumps({key: report.get(key) for key in (
        "schema_version", "tested_sha", "diagnostic_status", "acceptance_status",
        "release_approved", "command", "environment", "cases", "verified_observations", "error",
    )}, indent=2))
    return report["command"]["returncode"]


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    require(__debug__, "Diagnostic requires active assertions")
    require(args.output.is_absolute(), "Use an absolute fresh output directory")
    source_identity(args.expected_sha)
    return execute(args.expected_sha, prepare_output(args.output))


if __name__ == "__main__":
    raise SystemExit(main())
