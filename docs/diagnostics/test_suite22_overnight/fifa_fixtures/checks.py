"""Fast checks of the offline FIFA comparison using the recorded measurements."""

from __future__ import annotations

import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory

from controls import export, verify_cases
from fixtures import BUILDERS, fixture_name
from graph import config_access
from proof import abba, verify_identity
from series import (
    LABELS,
    ROOT_VARIABLE,
    capture,
    measurement_root,
    read_artifact,
    verify_events,
    workspace,
)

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


def verify_root(root):
    alias = root / "alias"
    alias.symlink_to(root, target_is_directory=True)
    public = root / "public"
    public.mkdir()
    public.chmod(0o750)
    rejected(measurement_root, ROOT_VARIABLE, None)
    rejected(measurement_root, "absolute", "./relative")
    rejected(measurement_root, "outside the checkout", Path.cwd())
    rejected(measurement_root, "dedicated", Path.cwd().parent)
    rejected(measurement_root, "private", public)
    rejected(measurement_root, "Create", root / "missing")
    for path in (alias, alias / "public", public / ".."):
        rejected(measurement_root, "links or traversal", path)


def verify_io(root):
    rejected(capture, "Unknown measurement", root, "../a1")
    rejected(read_artifact, "Unknown file", root, "../run.json")
    record = capture(root, "a1")
    record.mkdir(mode=0o700)
    target = record / "run.json"
    target.write_text("{}", encoding="utf-8")
    require(read_artifact(record, "run.json") == "{}", "Missing local evidence")
    (record / "events.jsonl").symlink_to(target)
    rejected(read_artifact, "Expected a regular", record, "events.jsonl")
    (root / "fx-b1").symlink_to(record, target_is_directory=True)
    rejected(capture, "Invalid measurement", root, "b1")
    rejected(read_artifact, "canonical", root / "fx-b1", "run.json")
    (record / "measurements.json").hardlink_to(target)
    rejected(read_artifact, "hard link", record, "run.json")
    rejected(read_artifact, "Expected a regular", root, "measurements.json")


def verify_event_guards():
    run = {
        "nodes": ["case"],
        "phases": {"setup": 1, "call": 1, "teardown": 1},
        "node_seconds": {"case": 3},
        "fixture_invocations": {"copy": 1},
        "fixture_seconds": {"copy": 0.5},
    }
    selection = {"kind": "selection", "node_ids": run["nodes"]}
    fixture = {"kind": "fixture_setup", "fixture": "copy", "seconds": 0.5}
    base = {
        "kind": "phase",
        "node_id": "case",
        "outcome": "passed",
        "xfail": False,
        "seconds": 1,
    }
    setup, call, end = ({**base, "phase": name} for name in run["phases"])
    events = [selection, fixture, setup, call, end]
    require(verify_events(run, events) == [fixture], "Missing fixture event")
    rejected(verify_events, "Wrong selection", run, events[1:])
    rejected(verify_events, "Wrong fixture count", run, [selection, setup, call, end])
    rejected(verify_events, "pytest phases", run, events[:-1])
    rejected(verify_events, "Unexpected pytest event", run, [*events, selection])
    changes = (
        ({"phase": "setup"}, "pytest phases"),
        ({"node_id": "other"}, "pytest phases"),
        ({"outcome": "failed"}, "Unexpected outcome"),
        ({"xfail": True}, "Unexpected outcome"),
        ({"seconds": 2}, "Inconsistent"),
        ({"seconds": -1}, "Invalid"),
    )
    for change, message in changes:
        rejected(verify_events, message, run, [*events[:3], {**call, **change}, end])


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
    verify_event_guards()
    if os.name == "posix":
        with TemporaryDirectory(dir=workspace()) as temp:
            verify_root(Path(temp))
            verify_io(Path(temp))
            verify_xml(Path(temp))
    print(
        "Validated all six labels and rejected 48 changes to their recorded identities."
    )
