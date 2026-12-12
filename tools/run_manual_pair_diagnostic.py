"""Collect a manual-pair browser blocker after a fresh pinned Windows bootstrap.

Exit zero certifies this diagnostic collection, never browser acceptance.
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import sys
import traceback

from tools.release_browser_evidence import validate_manual_pair_report
from tools.release_evidence import (
    artifact, json_digest, prepare_output, source_identity, utc_now,
)
from tools.run_internal_acceptance import Acceptance, BOOTSTRAP_IDS

BROWSER_ID = "manual_pair_browser"
LAYER = "bootstrap_and_manual_pair_diagnostic"


class ManualPairDiagnostic(Acceptance):
    def __init__(self, *, sha: str, output: Path, note: str):
        super().__init__(sha=sha, output=output, layer="bootstrap", note=note)
        self.layer = LAYER
        self.selected = (*BOOTSTRAP_IDS, BROWSER_ID)
        self.report.update(
            layer=LAYER, selected_ids=list(self.selected),
            diagnostic_status="running",
            exit_code_scope="diagnostic_collection_not_acceptance",
        )
        self.persist()

    def browser_probe(self) -> None:
        target = self.output / "manual-pair-browser"
        argv = [
            sys.executable, "-m", "tools.release_manual_pair_browser",
            "--expected-sha", self.sha, "--output", str(target),
        ]
        if not self.command((BROWSER_ID,), argv, "manual-pair-browser", 900):
            return
        result = validate_manual_pair_report(target / "result.json", self.sha)
        self.record_browser_blocker(target, result)

    def record_browser_blocker(self, target: Path, result: dict) -> None:
        references = [result["input"], *result["artifacts"].values()]
        evidence = [artifact(self.output, target / "result.json")]
        evidence.extend(artifact(self.output, target / item["path"]) for item in references)
        self.rows[BROWSER_ID].update(
            status="blocked", tested_sha=self.sha,
            configuration=result["configuration"],
            configuration_sha256=json_digest(result["configuration"]),
            input={
                **artifact(self.output, target / result["input"]["path"]),
                **result["identities"],
                "source_mode": "chromium_production_http_sqlite",
            },
            evidence=evidence, observation_validated=True,
            probe_status=result["probe_status"], observed_blocker=result["blocker"],
            reason="Actual browser journey stopped before Run-local pair selection",
            adapter="manual_pair_browser_diagnostic.v1",
        )
        self.report["browser_observation"] = {
            "probe_status": result["probe_status"],
            "acceptance_status": result["acceptance_status"],
            "blocker": result["blocker"],
        }
        self.persist()

    def diagnostic_completed(self) -> bool:
        if self.report.get("failure") or not self.report["source_valid"]:
            return False
        row = self.rows[BROWSER_ID]
        if row.get("observation_validated") is not True:
            return False
        if row["status"] != "blocked" or row.get("probe_status") != "completed":
            return False
        return all(self.rows[identity]["status"] == "passed" for identity in BOOTSTRAP_IDS)

    def invalidate_browser_source(self) -> None:
        row = self.rows[BROWSER_ID]
        if not self.report["source_valid"] and row.get("observation_validated"):
            row.update(
                observed_status=row["status"], status="failed",
                reason="Source identity changed during the browser diagnostic",
            )

    def finish(self) -> int:
        self.verify_final_source()
        self.invalidate_browser_source()
        self.reject_unfinished_rows()
        completed = self.diagnostic_completed()
        self.report["diagnostic_status"] = "completed" if completed else "failed"
        self.report["layer_status"] = "blocked" if completed else "failed"
        self.report["finished_at_utc"] = utc_now()
        self.persist()
        print(json.dumps(self.console_report(), indent=2))
        return 0 if completed else 1

    def console_report(self) -> dict:
        return {
            **super().console_report(),
            "diagnostic_status": self.report["diagnostic_status"],
            "exit_code_scope": self.report["exit_code_scope"],
            "browser_observation": self.report.get("browser_observation"),
            "status_counts": {
                status: sum(row["status"] == status for row in self.report["checks"])
                for status in ("passed", "pending", "blocked", "failed", "running")
            },
        }


def exercise(run: ManualPairDiagnostic) -> None:
    frontend_ready = run.frontend()
    if run.windows_build(frontend_ready):
        run.desktop()
    run.standalone()
    if frontend_ready:
        run.browser_probe()
    else:
        run.block((BROWSER_ID,), "Frontend build did not complete successfully")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--environment-note", default="Reference Windows measurement is pending")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Diagnostic must run without Python -O")
    source_identity(args.expected_sha)
    output = prepare_output(args.output)
    run = ManualPairDiagnostic(sha=args.expected_sha, output=output, note=args.environment_note)
    try:
        exercise(run)
    except (Exception, KeyboardInterrupt) as exc:
        run.report["failure"] = type(exc).__name__ + ": " + str(exc)
        (output / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
    return run.finish()


if __name__ == "__main__":
    raise SystemExit(main())
