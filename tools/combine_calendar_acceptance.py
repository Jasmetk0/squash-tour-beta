"""Compose same-SHA calendar evidence without borrowing an earlier candidate's PASS."""
from __future__ import annotations

import argparse
from copy import deepcopy
import json
from pathlib import Path
import shutil
import traceback

from tools.release_calendar_baseline import BASELINE_IDS, validate_baseline
from tools.release_calendar_evidence import validate_component
from tools.release_calendar_import_diagnostic import validate_diagnostic
from tools.release_calendar_plan import COMPONENTS, ROW_COMPONENTS, ROW_INCOMPLETE_SCOPE
from tools.release_evidence import (
    artifact, json_digest, prepare_output, sha256_file, source_identity, utc_now, write_json,
)
from tools.run_internal_acceptance import Acceptance, require

LAYER = "bootstrap_browser_w30_calendar_and_exports"
EXIT_SCOPE = "same_sha_evidence_collection_not_release_approval"


def row_status(component_ids: tuple[str, ...], results: dict) -> str:
    statuses = [results.get(identity, {}).get("status", "missing") for identity in component_ids]
    if any(status == "failed" for status in statuses):
        return "failed"
    if all(status == "passed" for status in statuses) and statuses:
        return "passed"
    return "pending"


def apply_incomplete_scope(row: dict) -> None:
    remaining = ROW_INCOMPLETE_SCOPE.get(row["id"])
    if remaining is None:
        return
    component_status = row["status"]
    row["configuration"]["remaining_scope"] = deepcopy(remaining)
    row["configuration_sha256"] = json_digest(row["configuration"])
    row.update(
        component_status=component_status, scope_complete=False,
        remaining_scope=deepcopy(remaining),
        status="failed" if component_status == "failed" else "blocked",
        evidence_validated=component_status == "passed",
        reason=remaining["reason"] if component_status == "passed" else
               "Selected component failure or missing evidence; " + remaining["reason"],
    )


def rebased_reference(reference: dict, prefix: str) -> dict:
    return {**reference, "path": prefix + "/" + reference["path"]}


def copied_command(command: dict, namespace: str, prefix: str) -> dict:
    result = deepcopy(command)
    result["id"] = namespace + ":" + result["id"]
    if result.get("log"):
        result["log"] = rebased_reference(result["log"], prefix)
    result["execution_environment_id"] = namespace
    return result


class CalendarComposition(Acceptance):
    def __init__(self, *, sha: str, output: Path, inputs: Path, note: str):
        require(not output.is_relative_to(inputs) and not inputs.is_relative_to(output),
                "Composition inputs and output must be separate directories")
        self.inputs = inputs
        super().__init__(sha=sha, output=output, layer="inventory", note=note)
        self.layer = LAYER
        self.selected = (*BASELINE_IDS, *ROW_COMPONENTS)
        self.report.update(
            layer=LAYER, selected_ids=list(self.selected),
            exit_code_scope=EXIT_SCOPE, diagnostic_status="running",
            component_results={}, execution_environments={}, diagnostics={},
        )
        self.persist()

    def bundle(self, name: str) -> tuple[Path, str]:
        source = self.inputs / ("calendar-" + name + "-" + self.sha)
        require(source.is_dir() and not source.is_symlink(),
                "Missing component artifact directory: " + name)
        for path in source.rglob("*"):
            require(not path.is_symlink(), "Linked artifacts cannot be composed")
        prefix = "bundles/" + name
        target = self.output / prefix
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(source, target, symlinks=True)
        return target, prefix

    def failure(self, name: str, error: Exception) -> dict:
        status = "missing" if not (self.inputs / ("calendar-" + name + "-" + self.sha)).exists() else "failed"
        result = {"status": status, "reason": type(error).__name__ + ": " + str(error)}
        log = self.output / ("failure-" + name + ".log")
        log.write_text(traceback.format_exc(), encoding="utf-8")
        result["evidence"] = [artifact(self.output, log)]
        self.retain_failed_attempt(name, result)
        return result

    def retain_failed_attempt(self, name: str, result: dict) -> None:
        """Keep rejected observations inspectable without promoting their claims."""
        target = self.output / "bundles" / name
        filename = "matrix.json" if name == "baseline" else "result.json"
        raw = target / filename
        if not raw.is_file():
            return
        result["evidence"].append(artifact(self.output, raw))
        try:
            report = json.loads(raw.read_text(encoding="utf-8"))
            result["reported_status"] = report.get("status", report.get("layer_status"))
            result["reported_error"] = report.get("error", report.get("failure"))
            result["reported_commands"] = report.get("commands", report.get("executions", []))
            result["reported_checks"] = [
                {"id": row.get("id"), "status": row.get("status")}
                for row in report.get("checks", [])
            ]
            for relative in ("input.json", "junit.xml", "collect.log", "main.log", "restart.log"):
                path = target / relative
                if path.is_file():
                    ref = artifact(self.output, path)
                    result["evidence"].append(ref)
                    if relative == "input.json":
                        result["input"] = ref
        except (ValueError, TypeError, OSError) as capture_error:
            result["rejected_report_read_error"] = str(capture_error)

    def baseline(self) -> None:
        try:
            target, prefix = self.bundle("baseline")
            baseline = validate_baseline(target / "matrix.json", self.sha)
            original = {row["id"]: row for row in baseline["checks"]}
            for identity in BASELINE_IDS:
                row = deepcopy(original[identity])
                row["command_ids"] = ["baseline:" + key for key in row["command_ids"]]
                row["evidence"] = [rebased_reference(ref, prefix) for ref in row["evidence"]]
                row["evidence"].append(artifact(self.output, target / "matrix.json"))
                if row["input"].get("path"):
                    row["input"]["path"] = prefix + "/" + row["input"]["path"]
                row["execution_environment_id"] = "baseline"
                self.rows[identity].update(row)
            self.report["executions"].extend(
                copied_command(command, "baseline", prefix) for command in baseline["executions"])
            self.report["execution_environments"]["baseline"] = baseline["environment"]
            self.report["component_results"]["baseline"] = {
                "status": "passed", "evidence": [artifact(self.output, target / "matrix.json")],
                "selected_ids": list(BASELINE_IDS), "whole_gate": baseline["gate"],
            }
        except Exception as error:
            result = self.failure("baseline", error)
            self.report["component_results"]["baseline"] = result
            observations = {item["id"]: item["status"]
                            for item in result.get("reported_checks", [])}
            for identity in BASELINE_IDS:
                self.rows[identity].update(
                    status="pending", observed_status=observations.get(identity),
                    reason="Baseline evidence not accepted: " + result["reason"],
                    evidence=result["evidence"],
                )
        self.persist()

    def component(self, component_id: str) -> None:
        try:
            target, prefix = self.bundle(component_id)
            value = validate_component(target / "result.json", self.sha)
            require(value["component_id"] == component_id,
                    "The artifact name and actual component identity differ")
            references = [value["input"], *value["evidence"].values()]
            evidence = [artifact(self.output, target / "result.json")]
            evidence.extend(rebased_reference(ref, prefix) for ref in references)
            self.report["component_results"][component_id] = {
                "status": "passed", "configuration": value["configuration"],
                "input": rebased_reference(value["input"], prefix),
                "evidence": evidence, "verified_observations": value["verified_observations"],
                "command_ids": [component_id + ":" + command["id"] for command in value["commands"]],
            }
            self.report["execution_environments"][component_id] = value["environment"]
            self.report["executions"].extend(
                copied_command(command, component_id, prefix) for command in value["commands"])
        except Exception as error:
            self.report["component_results"][component_id] = self.failure(component_id, error)
        self.persist()

    def import_diagnostic(self) -> None:
        try:
            target, prefix = self.bundle("import-gap")
            value = validate_diagnostic(target / "result.json", self.sha)
            evidence = [artifact(self.output, target / "result.json")]
            evidence.extend(rebased_reference(ref, prefix) for ref in value["artifacts"])
            result = {
                "diagnostic_status": "completed",
                "acceptance_status": value["acceptance_status"],
                "tested_sha": self.sha, "command": value["command"],
                "configuration": value["configuration"],
                "input": {
                    case: rebased_reference(entry["evidence"]["input"], prefix)
                    for case, entry in value["cases"].items()
                },
                "verified_observations": value["verified_observations"],
                "evidence": evidence, "execution_environment_id": "calendar_import_gap",
            }
            self.report["execution_environments"]["calendar_import_gap"] = value["environment"]
        except Exception as error:
            result = {
                **self.failure("import-gap", error),
                "diagnostic_status": "failed", "acceptance_status": "blocked",
            }
        self.report["diagnostics"]["calendar_import_gap"] = result
        self.persist()

    def import_outcome(self) -> None:
        row = self.rows["calendar_semantics"]
        diagnostic = self.report["diagnostics"].get("calendar_import_gap", {})
        row["diagnostics"] = {"calendar_import_gap": diagnostic}
        row["configuration"]["import_diagnostic"] = diagnostic.get("configuration")
        row["configuration_sha256"] = json_digest(row["configuration"])
        row["input"]["diagnostics"] = diagnostic.get("input")
        row["evidence"].extend(diagnostic.get("evidence", []))
        if diagnostic.get("acceptance_status") == "failed":
            row.update(
                status="failed",
                reason="Actual unresolved incompatible Calendar import was Saved; "
                       "production-owner reproduction is retained in calendar_import_gap.",
            )

    def calendar_rows(self) -> None:
        results = self.report["component_results"]
        for identity, components in ROW_COMPONENTS.items():
            status = row_status(components, results)
            observed = {key: results[key] for key in components}
            configuration = {
                "components": {key: COMPONENTS[key]["configuration"] for key in components},
                "scope": self.rows[identity]["scope"],
            }
            self.rows[identity].update(
                status=status, tested_sha=self.sha if status != "pending" else None,
                configuration=configuration, configuration_sha256=json_digest(configuration),
                input={
                    "materialized": all(results[key]["status"] == "passed" for key in components),
                    "components": {key: results[key].get("input") for key in components},
                    "source_mode": "existing_pinned_acceptance_and_independent_process_probes",
                },
                command_ids=[command for result in observed.values()
                             for command in result.get("command_ids", [])],
                evidence=[ref for result in observed.values() for ref in result.get("evidence", [])],
                component_results=observed, evidence_validated=status == "passed",
                reason="All required components validated" if status == "passed" else
                       "Required component failure or missing execution evidence",
                execution_environment_ids=list(components),
            )
            apply_incomplete_scope(self.rows[identity])
        self.import_outcome()
        self.persist()

    def completed(self) -> bool:
        results = self.report["component_results"]
        diagnostic = self.report["diagnostics"].get("calendar_import_gap", {})
        return (not self.report.get("failure") and self.report["source_valid"]
                and diagnostic.get("diagnostic_status") == "completed" and all(
                    results.get(key, {}).get("status") == "passed"
                    for key in ("baseline", *COMPONENTS)))

    def finish(self) -> int:
        self.verify_final_source()
        self.reject_unfinished_rows()
        completed = self.completed()
        self.report.update(
            diagnostic_status="completed" if completed else "failed",
            layer_status="blocked" if completed and not any(
                row["status"] == "failed" for row in self.rows.values()) else "failed",
            finished_at_utc=utc_now(),
        )
        self.persist()
        result = {
            "schema_version": "prealpha_calendar_composition.v1",
            "tested_sha": self.sha, "status": "completed" if completed else "failed",
            "layer_status": self.report["layer_status"], "release_approved": False,
            "gate": self.report["gate"],
            "status_counts": {status: sum(row["status"] == status for row in self.report["checks"])
                              for status in ("passed", "pending", "blocked", "failed", "running")},
            "components": self.report["component_results"],
            "diagnostics": self.report["diagnostics"],
            "execution_environments": self.report["execution_environments"],
            "matrix": artifact(self.output, self.output / "matrix.json"),
            "summary": artifact(self.output, self.output / "summary.md"),
            "exit_code_scope": EXIT_SCOPE,
        }
        write_json(self.output / "result.json", result)
        print(json.dumps(result, indent=2))
        return 0 if completed else 1


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--inputs", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--environment-note", default="Independent reference measurement pending")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Evidence collection requires active assertions")
    source_identity(args.expected_sha)
    output = prepare_output(args.output)
    run = CalendarComposition(sha=args.expected_sha, output=output,
                              inputs=args.inputs.resolve(), note=args.environment_note)
    try:
        run.baseline()
        for component_id in COMPONENTS:
            run.component(component_id)
        run.import_diagnostic()
        run.calendar_rows()
    except (Exception, KeyboardInterrupt) as error:
        run.report["failure"] = type(error).__name__ + ": " + str(error)
        (output / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
    return run.finish()


if __name__ == "__main__":
    raise SystemExit(main())
