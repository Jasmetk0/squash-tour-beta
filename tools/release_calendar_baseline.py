"""Revalidate the existing same-SHA Windows/W30 evidence before composition."""
from __future__ import annotations

import json
from pathlib import Path, PurePosixPath, PureWindowsPath
import re

from tools.release_browser_evidence import validate_manual_pair_report
from tools.release_evidence import (
    ROOT, artifact, json_digest, sha256_file, validate_sha, validate_standalone,
)
from tools.release_w30_evidence import validate_w30_report
from tools.run_internal_acceptance import (
    BOOTSTRAP_IDS, CATALOG, STANDALONE_IDS, desktop_result, require, validated_stage_files,
)

BASELINE_IDS = (*BOOTSTRAP_IDS, "manual_pair_browser", "w30")
PASS_IDS = (*BOOTSTRAP_IDS, "w30")
COMMAND_IDS = (
    "01-w30", "02-npm-install", "03-frontend-build", "04-windows-build",
    "05-install-chromium", "06-desktop-acceptance", "07-standalone-http",
    "08-manual-pair-browser",
)
ROW_COMMANDS = {
    "build_frontend": ("02-npm-install", "03-frontend-build"),
    "build_windows": ("04-windows-build",),
    "desktop_restart": ("05-install-chromium", "06-desktop-acceptance"),
    **{identity: ("07-standalone-http",) for identity in STANDALONE_IDS},
    "manual_pair_browser": ("08-manual-pair-browser",),
    "w30": ("01-w30",),
}


def reference(root: Path, expected: dict) -> dict:
    require(isinstance(expected, dict) and isinstance(expected.get("path"), str),
            "Missing baseline artifact reference")
    actual = artifact(root, Path(expected["path"]))
    require(actual == expected, "Baseline evidence bytes, length or path changed")
    return actual


def _source(report: dict, sha: str) -> None:
    require(report.get("schema_version") == "internal_pre_alpha_acceptance.v1",
            "Wrong baseline matrix schema")
    require(report.get("source_valid") is True, "Baseline source is invalid")
    for key in ("source", "source_after"):
        source = report.get(key, {})
        validate_sha(sha, source.get("tested_sha"))
        require(source.get("tracked_and_untracked_source_clean") is True,
                "Baseline checkout was not clean")
    require(report.get("catalog_sha256") == sha256_file(CATALOG),
            "Baseline uses another release catalog")
    require(report.get("layer") == "bootstrap_browser_diagnostic_and_w30",
            "Baseline does not include W30")
    require(report.get("layer_status") == "blocked"
            and report.get("diagnostic_status") == "completed",
            "Baseline evidence collection did not complete")
    require(not report.get("failure") and bool(report.get("finished_at_utc")),
            "Baseline is failed or unfinished")
    require(report.get("gate", {}).get("release_approved") is False
            and report["gate"].get("evidence_status") == "incomplete",
            "Baseline may not grant release approval")
    selected = report.get("selected_ids", [])
    require(isinstance(selected, list) and len(selected) == len(BASELINE_IDS)
            and set(selected) == set(BASELINE_IDS),
            "Baseline selected another scenario set")
    require(report.get("environment", {}).get("system") == "Windows",
            "The Windows baseline needs an actual Windows host")


def windows_path(value: object, reason: str) -> PureWindowsPath:
    require(isinstance(value, str) and bool(value), reason)
    path = PureWindowsPath(value)
    require(path.is_absolute() and ".." not in path.parts, reason)
    return path


def _command_arguments(sha: str, output: PureWindowsPath) -> dict[str, list[str]]:
    return {
        "01-w30": ["-m", "tools.release_w30", "--expected-sha", sha,
                   "--output", str(output / "w30")],
        "02-npm-install": ["--prefix", "web", "ci", "--ignore-scripts"],
        "03-frontend-build": ["--prefix", "web", "run", "build"],
        "04-windows-build": ["-m", "tools.desktop.build_preview"],
        "05-install-chromium": ["-m", "playwright", "install", "chromium"],
        "06-desktop-acceptance": ["tools/desktop/acceptance.py", "--package",
                                  "dist/SquashEnginePreview", "--evidence",
                                  str(output / "desktop")],
        "07-standalone-http": ["-m", "tools.release_standalone",
                               "--expected-sha", sha, "--output", str(output / "standalone")],
        "08-manual-pair-browser": ["-m", "tools.release_manual_pair_browser",
                                   "--expected-sha", sha, "--output",
                                   str(output / "manual-pair-browser")],
    }


def _commands(report: dict, root: Path, sha: str, w30: dict) -> dict:
    commands = report.get("executions")
    require(isinstance(commands, list), "Missing baseline commands")
    require([item.get("id") for item in commands] == list(COMMAND_IDS),
            "Baseline command inventory differs")
    launches = w30.get("processes", [])
    require(len(launches) == 3 and all(p.get("platform") == "win32" for p in launches),
            "The Windows baseline lacks its actual Windows W30 processes")
    database = windows_path(launches[0].get("database_path"), "Invalid W30 database identity")
    require(database.name == "acceptance.sqlite" and database.parent.name == "w30",
            "W30 database does not identify the expected component directory")
    require(all(p.get("database_path") == str(database) for p in launches),
            "W30 process database identities differ")
    output = database.parent.parent
    cwd = windows_path(commands[0].get("cwd"), "Missing Windows checkout identity")
    python = windows_path(commands[0].get("argv", [None])[0], "Missing Windows interpreter")
    npm = windows_path(commands[1].get("argv", [None])[0], "Missing Windows npm executable")
    require(python.name.lower() == "python.exe" and npm.name.lower() == "npm.cmd",
            "Baseline commands use unexpected Windows executables")
    arguments = _command_arguments(sha, output)
    overrides = {
        "PYTHONPATH": str(cwd / "src") + ";" + str(cwd),
        "GITHUB_EVENT_NAME": "internal_release_acceptance", "PYTHONOPTIMIZE": "0",
    }
    for command in commands:
        identity = command["id"]
        require(command.get("status") == "passed" and command.get("returncode") == 0
                and command.get("timed_out") is False,
                "A baseline command failed or did not finish")
        require(bool(command.get("started_at_utc")) and bool(command.get("finished_at_utc")),
                "Baseline command has no execution interval")
        executable = npm if identity in {"02-npm-install", "03-frontend-build"} else python
        require(command.get("argv") == [str(executable), *arguments[identity]],
                "Baseline command SHA, output or exact arguments differ")
        require(command.get("cwd") == str(cwd),
                "Baseline commands use different source checkouts")
        require(command.get("environment_overrides") == overrides,
                "Baseline command source environment or assertions differ")
        require(command.get("log", {}).get("path") == identity + ".log",
                "Baseline command has another command's log")
        reference(root, command["log"])
    return {item["id"]: item for item in commands}


def _rows(report: dict, root: Path, sha: str, commands: dict) -> dict:
    rows = report.get("checks")
    require(isinstance(rows, list) and len({r.get("id") for r in rows}) == len(rows),
            "Missing or duplicate baseline rows")
    by_id = {row["id"]: row for row in rows}
    require(set(BASELINE_IDS) <= by_id.keys(), "Baseline omits a required row")
    for identity in BASELINE_IDS:
        row = by_id[identity]
        expected = "blocked" if identity == "manual_pair_browser" else "passed"
        require(row.get("status") == expected, "Baseline row did not satisfy its scope: " + identity)
        require(row.get("candidate_sha") == sha and row.get("tested_sha") == sha,
                "Baseline row refers to a different candidate")
        require(row.get("configuration_sha256") == json_digest(row.get("configuration")),
                "Baseline configuration changed")
        ids = row.get("command_ids")
        require(ids == list(ROW_COMMANDS[identity]) and all(key in commands for key in ids),
                "Baseline row is not bound to its exact commands")
        require(bool(row.get("input")) and bool(row.get("evidence")),
                "Baseline row omits input or evidence")
        for item in row["evidence"]:
            reference(root, item)
        if "path" in row["input"]:
            reference(root, {key: row["input"][key] for key in ("path", "sha256", "bytes")})
    return by_id


def _bind_row(row: dict, root: Path, *, configuration: dict, source: dict,
              files: list[Path]) -> None:
    require(row["configuration"] == configuration,
            "Baseline matrix configuration differs from raw evidence")
    require(row["input"] == source, "Baseline matrix input identity differs from raw evidence")
    expected = [artifact(root, path) for path in files]
    require(sorted(row["evidence"], key=lambda item: item["path"])
            == sorted(expected, key=lambda item: item["path"]),
            "Baseline row does not retain its exact raw evidence")


def _manifest_files(value: object) -> None:
    require(isinstance(value, list) and bool(value), "Empty build file manifest")
    paths = []
    for item in value:
        require(isinstance(item, dict), "Malformed build file manifest")
        name = item.get("path")
        require(isinstance(name, str) and bool(name) and "\\" not in name,
                "Malformed build artifact path")
        parsed = PurePosixPath(name)
        require(not parsed.is_absolute() and ".." not in parsed.parts
                and parsed.as_posix() == name, "Escaping build artifact path")
        require(isinstance(item.get("sha256"), str)
                and re.fullmatch(r"[a-f0-9]{64}", item["sha256"])
                and type(item.get("bytes")) is int and item["bytes"] >= 0,
                "Malformed build artifact fingerprint")
        paths.append(name)
    require(len(paths) == len(set(paths)), "Duplicate build artifact path")


def _builds(root: Path, rows: dict, sha: str) -> None:
    frontend_file = root / "frontend-build.json"
    frontend = json.loads(frontend_file.read_text(encoding="utf-8"))
    lock = sha256_file(ROOT / "web/package-lock.json")
    require(frontend.get("tested_sha") == sha and frontend.get("package_lock_sha256") == lock,
            "Frontend build source or reviewed package lock differs")
    _manifest_files(frontend.get("files"))
    _bind_row(rows["build_frontend"], root,
              configuration={"target": "TypeScript/Vite production frontend"},
              source={"package_lock_sha256": lock}, files=[frontend_file])
    windows_file = root / "windows-build.json"
    windows = json.loads(windows_file.read_text(encoding="utf-8"))
    metadata = windows.get("build", {})
    require(metadata.get("source_commit") == sha, "Windows build identifies another SHA")
    _manifest_files(windows.get("files"))
    for filename, key in (
        ("build-dependencies.txt", "dependency_fingerprint"),
        ("build-dependencies.lock.txt", "dependency_lock_fingerprint"),
    ):
        require(sha256_file(root / filename) == metadata.get(key),
                "Windows build dependencies changed")
    require(sha256_file(root / "build-dependencies.lock.txt")
            == sha256_file(ROOT / ".github/requirements/windows-preview-win-amd64.lock.txt"),
            "Windows dependency lock differs from reviewed source")
    _bind_row(rows["build_windows"], root, configuration=metadata,
              source={"source_sha": sha,
                      "dependency_lock_sha256": metadata["dependency_lock_fingerprint"]},
              files=[windows_file, root / "build-dependencies.txt",
                     root / "build-dependencies.lock.txt"])
    desktop = desktop_result(root / "desktop/result.json", sha)
    require(desktop["build"] == metadata, "Desktop exercised another Windows build")
    _bind_row(rows["desktop_restart"], root, configuration=desktop["build"],
              source={key: desktop[key] for key in ("config_sha256", "run_id", "revision_path")},
              files=[root / "desktop" / name for name in (
                  "result.json", "created-runs.json", "offline-backup-proof.json",
                  "created-run.png", "restored-run.png")])


def _child_rows(root: Path, rows: dict, sha: str, w30: dict) -> None:
    browser = validate_manual_pair_report(root / "manual-pair-browser/result.json", sha)
    standalone = validate_standalone(root / "standalone/result.json", sha, STANDALONE_IDS)
    require(standalone.get("source_mode") == "production_http_sqlite_process"
            and standalone.get("expected_sha") == sha
            and standalone.get("release_approved") is False,
            "Standalone source mode or approval differs")
    target = root / "standalone"
    for identity in STANDALONE_IDS:
        files = validated_stage_files(target, standalone["checks"][identity]["evidence"])
        _bind_row(rows[identity], root, configuration=standalone["configuration"],
                  source={**artifact(root, target / standalone["input"]["path"]),
                          **standalone["identities"], "source_mode": standalone["source_mode"]},
                  files=[target / "result.json", target / standalone["input"]["path"], *files])
    for identity, child, directory, source_mode in (
        ("w30", w30, "w30", "synthetic_w30_production_http_sqlite"),
        ("manual_pair_browser", browser, "manual-pair-browser", "chromium_production_http_sqlite"),
    ):
        target = root / directory
        source = {**artifact(root, target / child["input"]["path"]),
                  **child["identities"], "source_mode": source_mode}
        if identity == "w30":
            source["materialized"] = True
        _bind_row(rows[identity], root, configuration=child["configuration"], source=source,
                  files=[target / "result.json", target / child["input"]["path"],
                         *(target / item["path"] for item in child["artifacts"].values())])
    require(rows["manual_pair_browser"].get("observed_blocker") == browser.get("blocker"),
            "Browser matrix blocker differs from captured evidence")


def validate_baseline(path: Path, expected_sha: str) -> dict:
    """Raw child validators remain authoritative; a matrix PASS alone is insufficient."""
    root = path.parent
    artifact(root, path)
    report = json.loads(path.read_text(encoding="utf-8"))
    _source(report, expected_sha)
    w30 = validate_w30_report(root / "w30/result.json", expected_sha)
    commands = _commands(report, root, expected_sha, w30)
    rows = _rows(report, root, expected_sha, commands)
    _child_rows(root, rows, expected_sha, w30)
    _builds(root, rows, expected_sha)
    return report
