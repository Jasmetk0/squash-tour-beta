"""Run one bounded acceptance layer and retain the whole unapproved release matrix."""
from __future__ import annotations

import argparse
import json
import os
from pathlib import Path
import shutil
import sys
import traceback

from tools.release_evidence import (
    ROOT, CommandSpec, artifact, environment, gate_state, json_digest, prepare_output,
    run_command, sha256_file, source_identity, utc_now, validate_standalone,
    write_json,
)

STANDALONE_IDS = (
    "empty_run", "manual_players", "standalone_match", "explicit_save",
    "process_restart", "historical_integrity",
)
BOOTSTRAP_IDS = ("build_frontend", "build_windows", "desktop_restart", *STANDALONE_IDS)
CATALOG = ROOT / "tools/release_acceptance_matrix.json"


def require(condition: object, reason: str) -> None:
    if not condition:
        raise ValueError(reason)


def validate_catalog_rows(rows: list[dict]) -> None:
    require(bool(rows), "Empty repository acceptance catalog")
    ids = [row["id"] for row in rows]
    require(len(set(ids)) == len(ids), "Duplicate acceptance scenario IDs")
    require(set(BOOTSTRAP_IDS).issubset(ids), "Missing bootstrap scenario")
    for row in rows:
        require(row.get("required") is True, "Catalog scenario must remain required")
        require(row.get("default_status") in {"pending", "blocked"},
                "Unexecuted catalog row cannot imply a pass")


def load_catalog() -> dict:
    catalog = json.loads(CATALOG.read_text(encoding="utf-8"))
    require(catalog.get("schema_version") == "prealpha_release_catalog.v1",
            "Unsupported repository acceptance catalog")
    validate_catalog_rows(catalog.get("scenarios", []))
    return catalog


def windows_metadata(package: Path, sha: str) -> dict:
    metadata = json.loads((package / "build-info.json").read_text(encoding="utf-8"))
    require(metadata["source_commit"] == sha, "Portable build identifies another source SHA")
    for filename, key in (
        ("build-dependencies.txt", "dependency_fingerprint"),
        ("build-dependencies.lock.txt", "dependency_lock_fingerprint"),
    ):
        require(sha256_file(package / filename) == metadata[key],
                "Portable dependency fingerprint mismatch")
    reviewed = ROOT / ".github/requirements/windows-preview-win-amd64.lock.txt"
    require(sha256_file(package / "build-dependencies.lock.txt") == sha256_file(reviewed),
            "Portable dependency lock differs from reviewed source")
    return metadata


def desktop_result(path: Path, sha: str) -> dict:
    result = json.loads(path.read_text(encoding="utf-8"))
    require(result.get("status") == "passed", "Desktop acceptance did not pass")
    require(result.get("build", {}).get("source_commit") == sha,
            "Desktop evidence identifies another source SHA")
    require(bool(result.get("run_id")), "Desktop evidence omits Run identity")
    require(bool(result.get("revision_path")), "Desktop evidence omits Saved identity")
    return result


def validated_stage_files(target: Path, references: list[dict]) -> list[Path]:
    require(bool(references), "Standalone stage has no evidence")
    paths = []
    for reference in references:
        path = target / reference["path"]
        observed = artifact(target, path)
        require(observed["sha256"] == reference["sha256"],
                "Standalone stage evidence changed")
        paths.append(path)
    return paths


def tree_manifest(directory: Path) -> list[dict]:
    files = sorted(path for path in directory.rglob("*") if path.is_file())
    if not files:
        raise ValueError("Build produced no files: " + str(directory))
    return [
        {"path": path.relative_to(directory).as_posix(),
         "sha256": sha256_file(path), "bytes": path.stat().st_size}
        for path in files
    ]


def _selected(layer: str) -> tuple[str, ...]:
    return BOOTSTRAP_IDS if layer == "bootstrap" else STANDALONE_IDS if layer == "http" else ()


class Acceptance:
    def __init__(self, *, sha: str, output: Path, layer: str, note: str):
        self.sha, self.output, self.layer = sha, output, layer
        self.catalog = load_catalog()
        self.selected = _selected(layer)
        self.overrides = {
            "PYTHONPATH": os.pathsep.join((str(ROOT / "src"), str(ROOT))),
            "GITHUB_EVENT_NAME": "internal_release_acceptance",
            "PYTHONOPTIMIZE": "0",
        }
        self.report = {
            "schema_version": "internal_pre_alpha_acceptance.v1",
            "started_at_utc": utc_now(), "finished_at_utc": None,
            "source": source_identity(sha),
            "catalog_audit": self.catalog["audit"],
            "catalog_sha256": sha256_file(CATALOG),
            "layer": layer, "layer_status": "running",
            "selected_ids": list(self.selected),
            "environment": environment(note),
            "source_valid": True, "not_a_prealpha_release": True,
            "historical_evidence": self.catalog.get("historical_evidence", []),
            "executions": [], "checks": [],
        }
        for scenario in self.catalog["scenarios"]:
            self.report["checks"].append({
                **scenario, "status": scenario["default_status"],
                "candidate_sha": sha, "tested_sha": None,
                "configuration": {"planned_layer": layer},
                "configuration_sha256": json_digest({"planned_layer": layer}),
                "input": {"materialized": False, "requirements": scenario["inputs"]}, "command_ids": [], "evidence": [],
            })
        self.rows = {row["id"]: row for row in self.report["checks"]}
        self.persist()

    def persist(self) -> None:
        self.report["gate"] = gate_state(
            self.report["checks"], source_valid=self.report["source_valid"]
        )
        write_json(self.output / "matrix.json", self.report)
        lines = [
            "# Internal pre-alpha acceptance", "",
            "Candidate: " + self.sha, "",
            "Layer: " + self.layer + " / " + self.report["layer_status"], "",
            "Release approval: **NOT GRANTED**. Technical evidence: "
            + self.report["gate"]["evidence_status"] + ".", "",
            "| Check | Result | Scope |", "| --- | --- | --- |",
        ]
        for row in self.report["checks"]:
            lines.append("| " + row["id"] + " | " + row["status"] + " | "
                         + row["scope"].replace("|", "/").replace("\n", " ") + " |")
        (self.output / "summary.md").write_text("\n".join(lines) + "\n", encoding="utf-8")

    def command(self, ids: tuple[str, ...], argv: list[str], label: str, timeout: int) -> bool:
        source_identity(self.sha)
        command_id = f"{len(self.report['executions']) + 1:02d}-{label}"
        for identity in ids:
            self.rows[identity].update(status="running", tested_sha=self.sha)
            self.rows[identity]["command_ids"].append(command_id)
        execution = {
            "id": command_id, "argv": list(argv), "cwd": str(ROOT),
            "environment_overrides": self.overrides, "timeout_seconds": timeout,
            "started_at_utc": utc_now(), "status": "running", "returncode": None,
        }
        self.report["executions"].append(execution)
        self.persist()
        try:
            specification = CommandSpec(
                argv=argv, cwd=ROOT, label=command_id,
                timeout=timeout, env_overrides=self.overrides,
            )
            result = run_command(specification, evidence=self.output)
        except BaseException as exc:
            execution.update(status="failed", finished_at_utc=utc_now(),
                             error=type(exc).__name__ + ": " + str(exc))
            log = self.output / (command_id + ".log")
            if log.is_file():
                execution["log"] = artifact(self.output, log)
            self.persist()
            raise
        execution.update(result)
        if result["status"] != "passed":
            for identity in ids:
                self.rows[identity].update(
                    status="failed", reason=result.get("error", "Child command failed")
                )
        self.persist()
        return result["status"] == "passed"

    def passed(self, ids: tuple[str, ...], *, configuration: dict, source: dict, files: list[Path]) -> None:
        evidence = [artifact(self.output, path) for path in files]
        for identity in ids:
            self.rows[identity].update(
                status="passed", tested_sha=self.sha, configuration=configuration,
                configuration_sha256=json_digest(configuration), input=source,
                evidence=evidence,
            )
        self.persist()

    def block(self, ids: tuple[str, ...], reason: str) -> None:
        for identity in ids:
            self.rows[identity].update(status="blocked", reason=reason)
        self.persist()

    def frontend(self) -> bool:
        npm = shutil.which("npm.cmd" if sys.platform == "win32" else "npm")
        if npm is None:
            self.block(("build_frontend",), "npm is not installed")
            return False
        for label, args in (
            ("npm-install", ["ci", "--ignore-scripts"]), ("frontend-build", ["run", "build"])
        ):
            if not self.command(
                ("build_frontend",), [npm, "--prefix", "web", *args], label, 600
            ):
                return False
        manifest = self.output / "frontend-build.json"
        write_json(manifest, {
            "tested_sha": self.sha, "files": tree_manifest(ROOT / "web/dist"),
            "package_lock_sha256": sha256_file(ROOT / "web/package-lock.json"),
        })
        self.passed(
            ("build_frontend",), configuration={"target": "TypeScript/Vite production frontend"},
            source={"package_lock_sha256": sha256_file(ROOT / "web/package-lock.json")},
            files=[manifest],
        )
        return True

    def windows_build(self, frontend_ready: bool) -> bool:
        ids = ("build_windows", "desktop_restart")
        if sys.platform != "win32":
            self.block(ids, "Actual Windows executable requires a Windows host")
            return False
        if not frontend_ready:
            self.block(ids, "Frontend build did not complete successfully")
            return False
        if not self.command(
            ("build_windows",), [sys.executable, "-m", "tools.desktop.build_preview"],
            "windows-build", 900,
        ):
            self.block(("desktop_restart",), "Windows build did not complete")
            return False
        self.record_windows_build()
        return True

    def record_windows_build(self) -> None:
        package = ROOT / "dist/SquashEnginePreview"
        metadata = windows_metadata(package, self.sha)
        for filename in ("build-dependencies.txt", "build-dependencies.lock.txt"):
            shutil.copyfile(package / filename, self.output / filename)
        manifest = self.output / "windows-build.json"
        write_json(manifest, {"build": metadata, "files": tree_manifest(package)})
        self.passed(
            ("build_windows",), configuration=metadata,
            source={"source_sha": self.sha, "dependency_lock_sha256": metadata["dependency_lock_fingerprint"]},
            files=[manifest, self.output / "build-dependencies.txt",
                   self.output / "build-dependencies.lock.txt"],
        )

    def desktop(self) -> None:
        if not self.command(
            ("desktop_restart",),
            [sys.executable, "-m", "playwright", "install", "chromium"],
            "install-chromium", 600,
        ):
            return
        target = self.output / "desktop"
        if not self.command(
            ("desktop_restart",),
            [sys.executable, "tools/desktop/acceptance.py", "--package",
             "dist/SquashEnginePreview", "--evidence", str(target)],
            "desktop-acceptance", 900,
        ):
            return
        result_path = target / "result.json"
        result = desktop_result(result_path, self.sha)
        self.passed(
            ("desktop_restart",), configuration=result["build"],
            source={"config_sha256": result["config_sha256"], "run_id": result["run_id"],
                    "revision_path": result["revision_path"]},
            files=[result_path, target / "created-runs.json", target / "offline-backup-proof.json",
                   target / "created-run.png", target / "restored-run.png"],
        )

    def standalone(self) -> None:
        target = self.output / "standalone"
        if not self.command(
            STANDALONE_IDS,
            [sys.executable, "-m", "tools.release_standalone",
             "--expected-sha", self.sha, "--output", str(target)],
            "standalone-http", 900,
        ):
            return
        result = validate_standalone(target / "result.json", self.sha, STANDALONE_IDS)
        for identity in STANDALONE_IDS:
            self.record_standalone_stage(identity, result)
        self.persist()

    def record_standalone_stage(self, identity: str, result: dict) -> None:
        target = self.output / "standalone"
        row = result["checks"][identity]
        files = validated_stage_files(target, row["evidence"])
        self.passed(
            (identity,), configuration=result["configuration"],
            source={**artifact(self.output, target / result["input"]["path"]),
                    **result["identities"], "source_mode": result["source_mode"]},
            files=[target / "result.json", target / result["input"]["path"], *files],
        )
        self.rows[identity].update(
            stage_elapsed_seconds=row["elapsed_seconds"],
            started_at_utc=row["started_at_utc"],
            finished_at_utc=row["finished_at_utc"],
        )

    def invalidate_passed_rows(self) -> None:
        for row in self.report["checks"]:
            if row["status"] == "passed":
                row.update(observed_status="passed", status="failed",
                           reason="Source identity changed during this attempt")

    def verify_final_source(self) -> None:
        try:
            self.report["source_after"] = source_identity(self.sha)
        except Exception as exc:
            self.report["source_valid"] = False
            self.report["source_error"] = str(exc)
            self.invalidate_passed_rows()

    def reject_unfinished_rows(self) -> None:
        for row in self.report["checks"]:
            if row["status"] == "running":
                row.update(status="failed", reason="No validated completion evidence")

    def layer_succeeded(self) -> bool:
        if self.report.get("failure"):
            return False
        if not self.report["source_valid"]:
            return False
        return all(self.rows[identity]["status"] == "passed" for identity in self.selected)

    def finish(self) -> int:
        self.verify_final_source()
        self.reject_unfinished_rows()
        success = self.layer_succeeded()
        self.report["layer_status"] = (
            "inventory_only" if not self.selected else "passed" if success else "failed"
        )
        self.report["finished_at_utc"] = utc_now()
        self.persist()
        print(json.dumps(self.console_report(), indent=2))
        return 0 if success else 1

    def console_report(self) -> dict:
        return {
            "tested_sha": self.sha, "layer": self.layer,
            "layer_status": self.report["layer_status"], "gate": self.report["gate"],
            "environment": self.report["environment"],
            "selected_checks": [self.console_check(identity) for identity in self.selected],
            "commands": [
                {key: command.get(key) for key in ("id", "status", "returncode", "elapsed_seconds")}
                for command in self.report["executions"]
            ],
            "matrix": str(self.output / "matrix.json"),
            "matrix_sha256": sha256_file(self.output / "matrix.json"),
        }

    def console_check(self, identity: str) -> dict:
        row = self.rows[identity]
        return {
            "id": identity, "status": row["status"],
            "configuration_sha256": row["configuration_sha256"],
            "input": row["input"],
            "stage_elapsed_seconds": row.get("stage_elapsed_seconds"),
        }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--layer", choices=("inventory", "http", "bootstrap"), default="bootstrap")
    parser.add_argument("--environment-note", default="Reference Windows measurement is pending")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Acceptance must run without Python -O")
    source_identity(args.expected_sha)
    output = prepare_output(args.output)
    run = Acceptance(sha=args.expected_sha, output=output, layer=args.layer, note=args.environment_note)
    try:
        if args.layer == "bootstrap":
            if run.windows_build(run.frontend()):
                run.desktop()
        if args.layer in {"bootstrap", "http"}:
            run.standalone()
    except (Exception, KeyboardInterrupt) as exc:
        run.report["failure"] = type(exc).__name__ + ": " + str(exc)
        (output / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
    return run.finish()


if __name__ == "__main__":
    raise SystemExit(main())
