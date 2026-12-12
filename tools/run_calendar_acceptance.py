"""Execute one pinned calendar component and retain complete, independently checked evidence."""
from __future__ import annotations

import argparse
import json
from importlib.metadata import PackageNotFoundError, version
import os
from pathlib import Path
import shutil
import sys
import subprocess
import traceback

from tools.release_calendar_exports import BROWSERS, browser_root
from tools.release_calendar_plan import (
    ACCEPTANCE_EVENT, COLLECT_SECONDS, COMPONENTS, RESTART_SECONDS,
    build_argv, build_collect_argv, build_restart_argv,
)
from tools.release_calendar_shell import SHELL_ID, shell_services
from tools.release_evidence import (
    ROOT, CommandSpec, artifact, environment, prepare_output, run_command,
    source_identity, utc_now, write_json,
)


def source_input(component_id: str, sha: str, output: Path) -> dict:
    component = COMPONENTS[component_id]
    copies = []
    for relative in component["source_paths"]:
        source = ROOT / relative
        if not source.is_file() or source.is_symlink():
            raise ValueError("Missing or linked pinned fixture source: " + relative)
        destination = output / "inputs" / "source" / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, destination)
        copies.append({"source_path": relative, "artifact": artifact(output, destination)})
    value = {
        "schema_version": "prealpha_calendar_input.v1", "tested_sha": sha,
        "component_id": component_id, "configuration": component["configuration"],
        "selectors": list(component["selectors"]), "source_files": copies,
    }
    write_json(output / "input.json", value)
    return artifact(output, output / "input.json")


def evidence_inventory(output: Path) -> list[dict]:
    """Pytest's convenience current links are not an independent fixture copy."""
    for path in (output / "pytest").rglob("*"):
        if path.is_symlink():
            if not path.name.endswith("current") or not path.resolve().is_relative_to(output):
                raise ValueError("Unexpected linked test evidence: " + str(path))
            path.unlink()
    files = sorted(path for path in output.rglob("*")
                   if path.is_file() and path != output / "result.json")
    return [artifact(output, path) for path in files]


def command_environment(browser: bool) -> dict[str, str]:
    overrides = {
        "PYTHONPATH": os.pathsep.join((str(ROOT / "src"), str(ROOT))),
        "GITHUB_EVENT_NAME": ACCEPTANCE_EVENT, "PYTHONOPTIMIZE": "0",
    }
    if browser:
        chrome = os.environ.get("CHROME_BIN", "")
        if not chrome or not Path(chrome).is_absolute() or not os.access(chrome, os.X_OK):
            raise ValueError("CHROME_BIN must identify an installed executable Chromium")
        if sys.platform == "win32":
            raise ValueError("The unchanged native Tour browser requires POSIX")
        overrides["CHROME_BIN"] = chrome
    return overrides


def runtime_environment(note: str, browser: bool) -> dict:
    value = environment(note)
    packages = ("fastapi", "pydantic", "sqlalchemy", "uvicorn", "pytest", "playwright")
    value["installed_packages"] = {}
    for package in packages:
        try:
            value["installed_packages"][package] = version(package)
        except PackageNotFoundError:
            value["installed_packages"][package] = None
    if browser:
        value["runtime_versions"] = {}
        for name, executable in (("node", shutil.which("node")),
                                 ("chromium", os.environ.get("CHROME_BIN"))):
            if not executable:
                value["runtime_versions"][name] = {"available": False}
                continue
            argv = [executable, "--version"]
            try:
                result = subprocess.run(argv, capture_output=True, text=True,
                                        check=False, timeout=15)
                value["runtime_versions"][name] = {
                    "argv": argv, "returncode": result.returncode,
                    "stdout": result.stdout.strip(), "stderr": result.stderr.strip(),
                }
            except (OSError, subprocess.TimeoutExpired) as exc:
                value["runtime_versions"][name] = {"argv": argv, "error": str(exc)}
    return value


class CalendarComponent:
    def __init__(self, *, component_id: str, sha: str, output: Path, note: str):
        self.component_id, self.sha, self.output = component_id, sha, output
        self.plan = COMPONENTS[component_id]
        self.report = {
            "schema_version": "prealpha_calendar_component.v1",
            "tested_sha": sha, "component_id": component_id,
            "kind": self.plan["kind"], "row_id": self.plan["row_id"],
            "status": "running", "release_approved": False,
            "started_at_utc": utc_now(), "finished_at_utc": None,
            "checkout_root": str(ROOT), "execution_root": str(output),
            "python_executable": sys.executable,
            "source": source_identity(sha), "source_after": None,
            "environment": runtime_environment(note, self.plan["kind"] == "browser"),
            "configuration": self.plan["configuration"],
            "input": None, "commands": [], "artifacts": [], "evidence": {},
            "error": None, "failure": None,
        }
        self.persist()

    def persist(self) -> None:
        write_json(self.output / "result.json", self.report)

    def command(self, label: str, argv: list[str], timeout: int) -> bool:
        overrides = command_environment(self.plan["kind"] == "browser")
        specification = CommandSpec(argv, ROOT, label, timeout, overrides)
        entry = {"id": label, **specification.initial_record()}
        self.report["commands"].append(entry)
        self.persist()
        entry.update(run_command(specification, evidence=self.output))
        self.persist()
        return entry["status"] == "passed"

    def collect(self) -> None:
        if not self.plan.get("collect_only"):
            return
        from tools.release_calendar_collection import validate_collection

        argv = build_collect_argv(self.component_id, sys.executable, self.output)
        if not self.command("collect", argv, COLLECT_SECONDS):
            raise ValueError("Calendar collection failed; inspect collect.log")
        validate_collection(self.output / "collect.log", self.plan["selectors"])
        self.report["evidence"]["collection"] = artifact(
            self.output, self.output / "collect.log")
        self.persist()

    def execute_main(self) -> bool:
        argv = build_argv(self.component_id, sys.executable, self.output)
        if self.component_id == SHELL_ID:
            with shell_services(self.output):
                return self.command("main", argv, self.plan["timeout_seconds"])
        if self.component_id not in BROWSERS:
            return self.command("main", argv, self.plan["timeout_seconds"])
        # Both archive drivers insist on creating their own direct work/ child.
        # Keep the new directory inspectable locally, including on failure.
        stage = ROOT / browser_root(self.component_id, self.output)
        if stage.parent.is_symlink() or stage.is_symlink() or stage.exists():
            raise ValueError("Archive browser needs a fresh, unlinked work directory")
        try:
            return self.command("main", argv, self.plan["timeout_seconds"])
        finally:
            if stage.parent.is_symlink() or stage.is_symlink():
                raise ValueError("Linked archive browser staging directory")
            if stage.is_dir():
                if any(path.is_symlink() for path in stage.rglob("*")):
                    raise ValueError("Linked archive browser evidence")
                shutil.copytree(stage, self.output / "browser", symlinks=True)

    def run(self) -> int:
        try:
            self.report["input"] = source_input(self.component_id, self.sha, self.output)
            self.persist()
            self.collect()
            if not self.execute_main():
                raise ValueError("The existing acceptance command failed; inspect main.log")
            role = "junit" if self.plan["kind"] == "pytest" else "browser"
            relative = "junit.xml" if role == "junit" else "browser/evidence.json"
            self.report["evidence"][role] = artifact(self.output, self.output / relative)
            if self.plan["restart_kind"]:
                argv = build_restart_argv(self.component_id, sys.executable, self.output, self.sha)
                if not self.command("restart", argv, RESTART_SECONDS):
                    raise ValueError("Independent process reopen failed; inspect restart.log")
                self.report["evidence"]["restart"] = artifact(
                    self.output, self.output / "restart/result.json")
            self.report["source_after"] = source_identity(self.sha)
            self.report["artifacts"] = evidence_inventory(self.output)
            self.report.update(status="passed", finished_at_utc=utc_now())
            self.persist()
            from tools.release_calendar_evidence import validate_component
            validated = validate_component(self.output / "result.json", self.sha)
            self.report["verified_observations"] = validated["verified_observations"]
        except (Exception, KeyboardInterrupt) as exc:
            self.report.update(status="failed", error=type(exc).__name__ + ": " + str(exc))
            self.report["failure"] = self.report["error"]
            (self.output / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
            try:
                self.report["source_after"] = source_identity(self.sha)
                self.report["artifacts"] = evidence_inventory(self.output)
            except Exception as capture_error:
                self.report["capture_error"] = str(capture_error)
        finally:
            self.report["finished_at_utc"] = utc_now()
            self.persist()
        print(json.dumps(self.console(), indent=2))
        return 0 if self.report["status"] == "passed" else 1

    def console(self) -> dict:
        return {
            key: self.report.get(key) for key in (
                "schema_version", "tested_sha", "component_id", "row_id", "status",
                "release_approved", "environment", "configuration", "input",
                "commands", "verified_observations", "error", "failure",
            )
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--component", choices=tuple(COMPONENTS), required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--environment-note", default="Windows reference measurement pending")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Evidence collection requires active assertions; Python -O is unsupported")
    source_identity(args.expected_sha)
    output = prepare_output(args.output)
    return CalendarComponent(component_id=args.component, sha=args.expected_sha,
                             output=output, note=args.environment_note).run()


if __name__ == "__main__":
    raise SystemExit(main())
