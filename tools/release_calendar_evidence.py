"""Validate pinned calendar and Saved-history components before promoting matrix rows."""
from __future__ import annotations

from collections import Counter
import json
from pathlib import Path, PurePosixPath
import re

from tools.release_calendar_checks import (
    SQLITE_SIGNATURE, check_signature, checked_artifact, mapping, nonempty,
    read_json, relative_path, require, seconds, sequence, timestamp,
    validate_browser, validate_junit,
)
from tools.release_calendar_collection import validate_collection
from tools.release_calendar_exports import BROWSERS
from tools.release_calendar_plan import (
    ACCEPTANCE_EVENT, COLLECT_SECONDS, COMPONENTS, RESTART_SECONDS,
    build_argv, build_collect_argv, build_restart_argv,
)
from tools.release_calendar_retention import check_execution, check_manifest
from tools.release_calendar_world import check_pinned_world
from tools.release_evidence import ROOT, artifact, json_digest, sha256_file, validate_sha

SCHEMA = "prealpha_calendar_component.v1"
INPUT_SCHEMA = "prealpha_calendar_input.v1"
PYTHON_NAME = re.compile(r"python(?:[0-9]+(?:\.[0-9]+)*)?\Z")


def _absolute_recorded_path(value: object, reason: str) -> PurePosixPath:
    require(nonempty(value), reason)
    path = PurePosixPath(value)
    require(path.is_absolute() and ".." not in path.parts
            and path.as_posix() == value, reason)
    return path


def _source(value: object, sha: str) -> None:
    value = mapping(value, "Missing source identity")
    validate_sha(sha, value.get("tested_sha"))
    require(value.get("tracked_and_untracked_source_clean") is True,
            "Calendar evidence source is not clean")


class CalendarEvidence:
    def __init__(self, path: Path, expected_sha: str):
        self.path = path.absolute()
        self.root = self.path.parent
        artifact(self.root, self.path)
        self.report = mapping(
            json.loads(self.path.read_text(encoding="utf-8")), "Malformed component report",
        )
        self.sha = expected_sha
        self.files: dict[str, dict] = {}
        self.observed: dict = {}

    def reference(self, value: object) -> dict:
        checked = checked_artifact(self.root, value)
        require(self.files.get(checked["path"]) == checked,
                "Referenced evidence is missing from component manifest")
        return checked

    def read(self, reference: object) -> object:
        self.reference(reference)
        return read_json(self.root, reference)

    def validate(self) -> dict:
        self.envelope()
        self.artifacts()
        self.input()
        self.commands()
        self.execution()
        if self.plan["restart_kind"]:
            check_pinned_world(self.files, self.sha)
        return {**self.report, "verified_observations": self.observed}

    def envelope(self) -> None:
        row = self.report
        require(row.get("schema_version") == SCHEMA, "Wrong calendar evidence schema")
        validate_sha(self.sha, row.get("tested_sha"))
        require(row.get("status") == "passed" and row.get("error") is None
                and row.get("failure") is None, "Calendar component did not complete")
        require(row.get("release_approved") is False, "Calendar evidence cannot approve release")
        identity = row.get("component_id")
        require(isinstance(identity, str) and identity in COMPONENTS, "Unknown calendar component")
        self.identity, self.plan = identity, COMPONENTS[identity]
        require(row.get("kind") == self.plan["kind"]
                and row.get("row_id") == self.plan["row_id"], "Wrong calendar component scope")
        require(json_digest(row.get("configuration")) == json_digest(self.plan["configuration"]),
                "Calendar configuration differs from the execution plan")
        _source(row.get("source"), self.sha)
        _source(row.get("source_after"), self.sha)
        self.checkout = _absolute_recorded_path(row.get("checkout_root"), "Invalid recorded checkout")
        self.execution_root = _absolute_recorded_path(row.get("execution_root"), "Invalid execution root")
        require(not self.execution_root.is_relative_to(self.checkout),
                "Execution evidence is inside the source checkout")
        executable = _absolute_recorded_path(row.get("python_executable"), "Invalid Python executable")
        require(PYTHON_NAME.fullmatch(executable.name), "Execution does not use a recorded Python")
        self.python = str(executable)
        environment = mapping(row.get("environment"), "Missing tested environment")
        require(environment.get("system") == "Linux", "Existing calendar tools require Linux")
        require(environment.get("windows_reference_verified") is False,
                "Linux evidence cannot certify the Windows reference")
        self.start, self.finish = timestamp(row.get("started_at_utc")), timestamp(row.get("finished_at_utc"))
        require(self.start <= self.finish, "Component execution timestamps are reversed")

    def artifacts(self) -> None:
        references = sequence(self.report.get("artifacts"), "Missing component artifacts")
        require(bool(references), "Empty component artifacts")
        for value in references:
            checked = checked_artifact(self.root, value)
            name = checked["path"]
            require(name not in self.files and name != self.path.name,
                    "Duplicate or self-referencing component artifact")
            self.files[name] = checked
        evidence = mapping(self.report.get("evidence"), "Missing evidence roles")
        expected_roles = {"browser"} if self.plan["kind"] == "browser" else {"junit"}
        if self.plan["restart_kind"]:
            expected_roles.add("restart")
        if self.plan.get("collect_only"):
            expected_roles.add("collection")
        require(set(evidence) == expected_roles, "Calendar evidence roles differ from the plan")
        for value in evidence.values():
            self.reference(value)

    def input(self) -> None:
        reference = self.reference(self.report.get("input"))
        require(reference["path"] == "input.json", "Wrong component input artifact")
        data = mapping(self.read(reference), "Malformed component input")
        require(set(data) == {"schema_version", "tested_sha", "component_id",
                             "configuration", "selectors", "source_files"},
                "Component input contract differs")
        require(data.get("schema_version") == INPUT_SCHEMA, "Wrong calendar input schema")
        validate_sha(self.sha, data.get("tested_sha"))
        require(data.get("component_id") == self.identity, "Input belongs to another component")
        require(json_digest(data.get("configuration")) == json_digest(self.plan["configuration"]),
                "Input calendar configuration differs")
        require(data.get("selectors") == list(self.plan["selectors"]),
                "Input requested test nodes differ")
        sources = sequence(data.get("source_files"), "Missing pinned source copies")
        names = [mapping(value, "Malformed source copy").get("source_path") for value in sources]
        require(all(nonempty(name) for name in names), "Missing source-copy path")
        require(len(names) == len(set(names)) and set(names) == set(self.plan["source_paths"]),
                "Pinned source-copy inventory differs")
        for source in sources:
            name = relative_path(source["source_path"])
            copied = self.reference(source.get("artifact"))
            require(copied["path"] == "inputs/source/" + name, "Source copy path differs")
            require(copied["sha256"] == sha256_file(ROOT / name),
                    "Copied test or fixture source differs from the pinned checkout")
        self.observed["input_sha256"] = reference["sha256"]

    def commands(self) -> None:
        commands = sequence(self.report.get("commands"), "Missing actual commands")
        needs_restart = self.plan["restart_kind"] is not None
        expected = []
        if self.plan.get("collect_only"):
            expected.append(("collect", build_collect_argv(
                self.identity, self.python, self.execution_root), COLLECT_SECONDS))
        expected.append(("main", build_argv(self.identity, self.python, self.execution_root),
                         self.plan["timeout_seconds"]))
        if needs_restart:
            expected.append(("restart", build_restart_argv(
                self.identity, self.python, self.execution_root, self.sha,
            ), RESTART_SECONDS))
        require(len(commands) == len(expected), "Executed command set is incomplete")
        previous = self.start
        for record, (label, argv, bound) in zip(commands, expected, strict=True):
            record = mapping(record, "Malformed execution record")
            require(record.get("id") == label and record.get("argv") == argv,
                    "Actual command differs from the exact planned command")
            require(record.get("cwd") == str(self.checkout), "Command used another source checkout")
            require(record.get("timeout_seconds") == bound, "Command timeout differs from the plan")
            require(record.get("status") == "passed" and type(record.get("returncode")) is int
                    and record["returncode"] == 0 and record.get("timed_out") is False
                    and record.get("error") is None, "Command failed or timed out")
            env = mapping(record.get("environment_overrides"), "Missing command environment")
            expected_env = {
                "PYTHONPATH": str(self.checkout / "src") + ":" + str(self.checkout),
                "GITHUB_EVENT_NAME": ACCEPTANCE_EVENT, "PYTHONOPTIMIZE": "0",
            }
            require(all(env.get(key) == value for key, value in expected_env.items()),
                    "Command may filter unchanged tests or disable assertions")
            if self.plan["kind"] == "browser":
                _absolute_recorded_path(env.get("CHROME_BIN"), "Actual browser executable is not recorded")
            started, finished = timestamp(record.get("started_at_utc")), timestamp(record.get("finished_at_utc"))
            require(previous <= started <= finished <= self.finish, "Command execution order differs")
            require(seconds(record.get("elapsed_seconds"), "Invalid command elapsed time") <= bound + 1,
                    "Command duration exceeds its declared bound")
            previous = finished
            log = self.reference(record.get("log"))
            require(log["path"] == label + ".log", "Command log identity differs")

    def execution(self) -> None:
        roles = self.report["evidence"]
        if self.plan["kind"] == "browser":
            require(roles["browser"]["path"] == "browser/evidence.json", "Wrong browser result role")
            if self.identity in BROWSERS:
                from tools.release_calendar_archive_checks import validate_archive_browser

                self.observed["browser"] = validate_archive_browser(
                    self.root, self.files, self.plan["configuration"]["mode"],
                )
                return
            self.observed["browser"] = validate_browser(self.root, self.files)
            require(self.observed["browser"]["total_seconds"]
                    <= self.report["commands"][0]["elapsed_seconds"] + 1,
                    "Browser duration exceeds its parent command")
            return
        if self.plan.get("collect_only"):
            require(roles["collection"]["path"] == "collect.log", "Wrong collection evidence role")
            self.observed["collection"] = validate_collection(
                self.root / "collect.log", self.plan["selectors"])
        require(roles["junit"]["path"] == "junit.xml", "Wrong JUnit evidence role")
        self.observed["junit"] = validate_junit(
            self.root / "junit.xml", self.plan["selectors"],
        )
        databases = [name for name in self.files
                     if name.startswith("pytest/") and Path(name).suffix in {".db", ".sqlite"}]
        expected_counts = self.plan["configuration"].get("retained_sqlite_counts")
        require(bool(databases) or expected_counts == {},
                "Executed API tests did not retain any SQLite fixture")
        for name in databases:
            check_signature(self.root / name, SQLITE_SIGNATURE, "API fixture is not SQLite")
        if expected_counts is not None:
            counts = Counter(Path(name).name for name in databases)
            require(counts == expected_counts, "Retained SQLite fixture inventory differs")
            self.observed["retained_sqlite_counts"] = dict(counts)
        self.observed["retained_sqlite"] = databases
        if self.identity == "export-checkpoint-api":
            from tools.release_calendar_checkpoint import validate_checkpoint

            self.observed["recovery"] = validate_checkpoint(self.root, self.files, databases[0])
        if self.plan["restart_kind"]:
            self.restart()

    def restart(self) -> None:
        from tools.release_calendar_restart import validate_restart_report

        reference = self.report["evidence"]["restart"]
        require(reference["path"] == "restart/result.json", "Wrong process-restart evidence role")
        result = validate_restart_report(
            self.root / reference["path"], self.sha, self.plan["restart_kind"], manifest=self.files,
        )
        check_manifest(self.root, self.files)
        check_execution(result, self.report["commands"][-1], self.execution_root)
        self.observed["restart"] = {
            "status": result["status"], "kind": self.plan["restart_kind"],
            "basis": "separate_real_OS_process_probe_after_pytest",
        }


def validate_component(path: Path, expected_sha: str) -> dict:
    """Re-read files and verify exact executable scope; never trusts PASS alone."""
    return CalendarEvidence(path, expected_sha).validate()
