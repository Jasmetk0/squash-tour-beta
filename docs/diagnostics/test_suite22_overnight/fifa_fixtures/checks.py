"""Fast checks of the offline FIFA comparison using the recorded measurements."""

from __future__ import annotations

import json
import os
from pathlib import Path

from controls import export, verify_cases
from fixtures import BUILDERS, fixture_name
from graph import config_access
from proof import abba, verify_identity
from series import LABELS, capture, read_artifact, workspace

from scripts.profile_native_week_ab import require


def rejected(function, message, *args):
    try:
        function(*args)
    except ValueError as exc:
        require(message in str(exc), f"Unexpected failure in {function.__name__}")
    else:
        raise ValueError(f"{function.__name__} accepted invalid evidence")


def verify_recorded(data):
    require(set(data["runs"]) == set(LABELS), "Unexpected run labels")
    require(set(data["modules"]) == set(BUILDERS), "Missing builder")
    for path, name in BUILDERS.items():
        spec = data["modules"][path]
        require(spec["builder"] == name, "Wrong builder")
        require(spec["fixture"] == fixture_name(name), "Wrong fixture")
    require(abba(data["runs"]) == data["unwrapped_abba_means"], "Different means")
    for label, recorded in data["runs"].items():
        ordered = data["nodes"][::-1] if label == "be" else data["nodes"]
        run = {
            **data["environment"],
            **recorded,
            "nodes": ordered,
            "node_seconds": dict.fromkeys(ordered, 0),
            "passed": True,
            "pytest_exit": 0,
        }
        pin = data["baseline"] if label.startswith("a") else data["candidate"]
        require(recorded["pytest_passed"] == len(ordered) == 36, "Missing cases")
        verify_identity(run, label, pin, data)
        verify_corruptions(run, label, pin, data)


def verify_corruptions(run, label, pin, data):
    changes = [
        {"commit": "stale"},
        {"nodes": run["nodes"][:-1] + ["replacement"]},
        {"node_seconds": dict.fromkeys(reversed(run["nodes"]), 0)},
        {"lock": "different"},
        {"pytest_exit": 1},
        {"passed": False},
        {"evidence": not run["evidence"]},
        {"reverse": not run["reverse"]},
    ]
    for change in changes:
        rejected(verify_identity, label, {**run, **change}, label, pin, data)


def verify_io():
    root = workspace()
    rejected(capture, "Unknown measurement", root, "../a1")
    rejected(read_artifact, "Unknown file", root, "../run.json")
    record = capture(root, "a1")
    record.mkdir()
    target = record / "run.json"
    target.write_text("{}", encoding="utf-8")
    require(read_artifact(record, "run.json") == "{}", "Missing local evidence")
    (record / "events.jsonl").symlink_to(target)
    rejected(read_artifact, "Expected a regular", record, "events.jsonl")
    (root / "fx-b1").symlink_to(record, target_is_directory=True)
    rejected(capture, "Invalid measurement", root, "b1")


def verify_flags():
    base = Path.cwd()
    path = "config/report-fixture.json"
    read = config_access(base, (path, "r", os.O_RDONLY))
    require(read == (path, False), "Read reported as write")
    for flag in (os.O_CREAT, os.O_APPEND, os.O_TRUNC, os.O_WRONLY, os.O_RDWR):
        require(config_access(base, (path, "w", flag)) == (path, True), "Missed write")
    for outside in ("config/../outside", "config-similar/data", 3):
        require(config_access(base, (outside, None, 0)) is None, "Unexpected input")


def verify_export_selection():
    for value in ("branch", "f" * 40, "../outside"):
        try:
            with export(value):
                raise AssertionError("Unexpected export")
        except ValueError as exc:
            require("Unknown experiment commit" in str(exc), "Wrong rejection")


def verify_xml(directory):
    junit = directory / "check.xml"
    template = '<testsuite><testcase name="first">{}</testcase></testsuite>'
    junit.write_text(template.format(""), encoding="utf-8")
    verify_cases(junit, ["first"], None)
    rejected(verify_cases, "Missing cases", junit, ["second"], None)
    rejected(verify_cases, "Wrong failures", junit, ["first"], "first")
    for tag in ("error", "skipped"):
        junit.write_text(template.format(f"<{tag}/>"), encoding="utf-8")
        message = "Setup failure" if tag == "error" else "Skipped case"
        rejected(verify_cases, message, junit, ["first"], None)


if __name__ == "__main__":
    data = read_artifact(Path(__file__).resolve().parent, "measurements.json")
    verify_recorded(json.loads(data))
    verify_flags()
    verify_export_selection()
    if os.name == "posix":
        verify_io()
        verify_xml(workspace())
    print("Validated all six labels and rejected 48 changes to their recorded identities.")
