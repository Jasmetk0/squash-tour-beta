"""Synthetic validator fixtures; none is product runtime evidence."""
from __future__ import annotations

from copy import deepcopy
import json
from pathlib import Path, PurePosixPath
import sqlite3
from xml.etree import ElementTree

from tools.release_calendar_checks import BROWSER_OPERATIONS, PNG_SIGNATURE, testcase_identity
from tools.release_calendar_plan import ACCEPTANCE_EVENT, COMPONENTS, build_argv
from tools.release_evidence import ROOT, artifact

SHA = "f" * 40
BEGIN = "2026-12-12T10:00:00+00:00"
END = "2026-12-12T10:10:00+00:00"


def emit(path: Path, value: object) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = value if isinstance(value, bytes) else (
        json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2) + "\n"
    ).encode("utf-8")
    path.write_bytes(raw)


def sqlite_fixture(path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(path)
    try:
        connection.execute("CREATE TABLE synthetic_validator_fixture (value TEXT)")
        connection.execute("INSERT INTO synthetic_validator_fixture VALUES ('not runtime proof')")
        connection.commit()
    finally:
        connection.close()


def sqlite_inventory(root: Path, counts: dict | None) -> None:
    if counts is None:
        sqlite_fixture(root / "pytest/case0/synthetic.sqlite")
        return
    for name, count in counts.items():
        for index in range(count):
            sqlite_fixture(root / "pytest" / (name + "-" + str(index)) / name)


def junit_bytes(selectors: tuple[str, ...] | list[str]) -> bytes:
    root = ElementTree.Element("testsuites")
    suite = ElementTree.SubElement(
        root, "testsuite", name="pytest", tests=str(len(selectors)),
        failures="0", errors="0", skipped="0", time="1.0",
    )
    for node in selectors:
        classname, name = testcase_identity(node)
        ElementTree.SubElement(suite, "testcase", classname=classname, name=name, time="0.1")
    return ElementTree.tostring(root, encoding="utf-8", xml_declaration=True)


def browser_values() -> tuple[dict, dict, dict]:
    fixture = {"players": 1000, "W": 80, "offset": 80,
               "fixture_seconds": 10.0, "operations": []}
    heads = ["synthetic-saved-" + str(index) for index in range(17)]
    report = {
        **fixture,
        "success": True,
        "operations": [{"operation": name, "seconds": 1.0} for name in BROWSER_OPERATIONS],
        "preview_seconds": [{"operation": name, "seconds": 0.1} for name in BROWSER_OPERATIONS],
        "phase_seconds": [
            {"operation": name, "preview_http": 0.1, "commit_and_live_inspection": 0.1,
             "manual_save_and_saved_inspection":
                 None if name in {"Review applications", "Review approval"} else 0.1}
            for name in BROWSER_OPERATIONS
        ],
        "save_observations": [
            {"saved_head": head, "method": "independent GET"} for head in heads
        ],
        "last_saved_head": heads[-1], "last_checkpoint_fingerprint": "a" * 64,
        "last_tour_fingerprint": "b" * 64, "backend_pids": [1001, 2002],
        "restart_ready_seconds": 1.0, "total_seconds": 60.0,
        "ranking_rows": [{"player_id": "synthetic-player", "points": 100}],
    }
    progress = {key: deepcopy(value) for key, value in report.items()
                if key not in {"success", "ranking_rows", "total_seconds"}}
    return fixture, progress, report


def refresh_manifest(root: Path, report: dict) -> None:
    report["artifacts"] = [
        artifact(root, path) for path in sorted(root.rglob("*"))
        if path.is_file() and path.name != "result.json"
    ]
    files = {item["path"]: item for item in report["artifacts"]}
    report["input"] = files["input.json"]
    for command in report["commands"]:
        command["log"] = files[command["id"] + ".log"]
    for key, reference in list(report["evidence"].items()):
        report["evidence"][key] = files[reference["path"]]


def component_fixture(tmp_path: Path, identity: str = "extension-final-short-original",
                      *, allow_missing_restart: bool = False) -> tuple[Path, dict]:
    root = tmp_path / identity
    root.mkdir()
    plan = COMPONENTS[identity]
    require_no_restart = plan["restart_kind"] is None
    if not require_no_restart and not allow_missing_restart:
        raise ValueError("This fixture intentionally omits an independent restart probe")
    checkout, output, python = "/recorded/source", PurePosixPath("/recorded/evidence"), "/usr/bin/python3.11"
    source_files = []
    for name in plan["source_paths"]:
        path = root / "inputs/source" / name
        emit(path, (ROOT / name).read_bytes())
        source_files.append({"source_path": name, "artifact": artifact(root, path)})
    input_value = {
        "schema_version": "prealpha_calendar_input.v1", "tested_sha": SHA,
        "component_id": identity, "configuration": deepcopy(plan["configuration"]),
        "selectors": list(plan["selectors"]), "source_files": source_files,
    }
    emit(root / "input.json", input_value)
    emit(root / "main.log", b"Synthetic fixture; never a product execution.\n")
    env = {
        "PYTHONPATH": checkout + "/src:" + checkout,
        "GITHUB_EVENT_NAME": ACCEPTANCE_EVENT, "PYTHONOPTIMIZE": "0",
    }
    if plan["kind"] == "browser":
        env["CHROME_BIN"] = "/usr/bin/google-chrome"
        fixture, progress, evidence = browser_values()
        for name, value in (("fixture", fixture), ("progress", progress), ("evidence", evidence)):
            emit(root / "browser" / (name + ".json"), value)
        for name in ("official-week6.png", "official-week6-cs.png"):
            emit(root / "browser" / name, PNG_SIGNATURE + b"synthetic-validator-fixture")
        for name in ("backend.log", "frontend.log"):
            emit(root / "browser" / name, b"")
        sqlite_fixture(root / "browser/tour.sqlite")
        roles = {"browser": {"path": "browser/evidence.json"}}
    else:
        emit(root / "junit.xml", junit_bytes(plan["selectors"]))
        sqlite_inventory(root, plan["configuration"].get("retained_sqlite_counts"))
        roles = {"junit": {"path": "junit.xml"}}
    report = {
        "schema_version": "prealpha_calendar_component.v1",
        "tested_sha": SHA, "component_id": identity, "status": "passed",
        "release_approved": False, "error": None, "failure": None,
        "kind": plan["kind"], "row_id": plan["row_id"],
        "configuration": deepcopy(plan["configuration"]),
        "source": {"tested_sha": SHA, "tracked_and_untracked_source_clean": True},
        "source_after": {"tested_sha": SHA, "tracked_and_untracked_source_clean": True},
        "checkout_root": checkout, "execution_root": str(output), "python_executable": python,
        "environment": {"system": "Linux", "windows_reference_verified": False},
        "started_at_utc": BEGIN, "finished_at_utc": END,
        "commands": [{
            "id": "main", "argv": build_argv(identity, python, output),
            "cwd": checkout, "timeout_seconds": plan["timeout_seconds"],
            "environment_overrides": env, "status": "passed", "returncode": 0,
            "timed_out": False, "started_at_utc": "2026-12-12T10:00:01+00:00",
            "finished_at_utc": "2026-12-12T10:01:41+00:00", "elapsed_seconds": 100.0,
        }],
        "evidence": roles,
    }
    refresh_manifest(root, report)
    emit(root / "result.json", report)
    return root, report


def save_report(root: Path, report: dict, *, rehash: bool = True) -> None:
    if rehash:
        refresh_manifest(root, report)
    emit(root / "result.json", report)


def mutate_browser(root: Path, report: dict, change) -> None:
    final = json.loads((root / "browser/evidence.json").read_text(encoding="utf-8"))
    change(final)
    emit(root / "browser/evidence.json", final)
    progress = {key: deepcopy(value) for key, value in final.items()
                if key not in {"success", "ranking_rows", "total_seconds"}}
    emit(root / "browser/progress.json", progress)
    save_report(root, report)
