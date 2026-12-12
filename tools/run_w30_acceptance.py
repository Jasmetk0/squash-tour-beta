"""Compose a real W30 proof with the existing pinned Windows/browser evidence.

A successful collection proves W30; the known browser blocker still prevents
acceptance of the whole layer and never approves a release.
"""
from __future__ import annotations

import argparse
from pathlib import Path
import sys
import traceback

from tools.release_evidence import artifact, json_digest, prepare_output, source_identity
from tools.release_w30_evidence import validate_w30_report
from tools.run_manual_pair_diagnostic import (
    ManualPairDiagnostic, exercise as exercise_bootstrap,
)

W30_ID = "w30"
LAYER = "bootstrap_browser_diagnostic_and_w30"
EXIT_SCOPE = "validated_w30_and_diagnostic_collection_not_release_approval"


class W30Acceptance(ManualPairDiagnostic):
    def __init__(self, *, sha: str, output: Path, note: str):
        super().__init__(sha=sha, output=output, note=note)
        self.layer = LAYER
        self.selected = (*self.selected, W30_ID)
        self.report.update(
            layer=LAYER, selected_ids=list(self.selected),
            exit_code_scope=EXIT_SCOPE,
        )
        self.persist()

    def w30_probe(self) -> bool:
        target = self.output / "w30"
        argv = [
            sys.executable, "-m", "tools.release_w30",
            "--expected-sha", self.sha, "--output", str(target),
        ]
        if not self.command((W30_ID,), argv, "w30", 2400):
            return False
        result = validate_w30_report(target / "result.json", self.sha)
        self.record_w30(target, result)
        return True

    def record_w30(self, target: Path, result: dict) -> None:
        references = [result["input"], *result["artifacts"].values()]
        evidence = [artifact(self.output, target / "result.json")]
        evidence.extend(artifact(self.output, target / item["path"]) for item in references)
        self.rows[W30_ID].update(
            status="passed", tested_sha=self.sha,
            configuration=result["configuration"],
            configuration_sha256=json_digest(result["configuration"]),
            input={
                **artifact(self.output, target / result["input"]["path"]),
                **result["identities"], "materialized": True,
                "source_mode": "synthetic_w30_production_http_sqlite",
            },
            evidence=evidence, evidence_validated=True,
            adapter="prealpha_w30_evidence.v1",
            stage_elapsed_seconds={
                key: value.get("elapsed_seconds")
                for key, value in result["checks"].items()
            },
            reason="Thirty observed weeks, actual matches, explicit Saves and two process restarts",
        )
        self.report["w30_observation"] = {
            "status": result["status"], "checks": result["checks"],
            "identities": result["identities"],
        }
        self.persist()

    def diagnostic_completed(self) -> bool:
        row = self.rows[W30_ID]
        valid_w30 = (
            row["status"] == "passed"
            and row.get("evidence_validated") is True
            and row.get("tested_sha") == self.sha
        )
        return super().diagnostic_completed() and valid_w30

    def console_report(self) -> dict:
        return {
            **super().console_report(),
            "w30_observation": self.report.get("w30_observation"),
        }


def exercise(run: W30Acceptance) -> None:
    # A failed new layer need not repeat expensive previously covered builds.
    if run.w30_probe():
        exercise_bootstrap(run)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--expected-sha", required=True)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--environment-note", default="Reference Windows measurement is pending")
    args = parser.parse_args()
    if not __debug__:
        parser.error("Acceptance must run without Python -O")
    source_identity(args.expected_sha)
    output = prepare_output(args.output)
    run = W30Acceptance(sha=args.expected_sha, output=output, note=args.environment_note)
    try:
        exercise(run)
    except (Exception, KeyboardInterrupt) as exc:
        run.report["failure"] = type(exc).__name__ + ": " + str(exc)
        (output / "failure.log").write_text(traceback.format_exc(), encoding="utf-8")
    return run.finish()


if __name__ == "__main__":
    raise SystemExit(main())
