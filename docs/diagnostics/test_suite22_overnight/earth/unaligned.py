"""Document a rejected comparison without weakening the positive verifier."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from compare import load_reports, signatures, stage_sequence

from scripts.profile_native_week_ab import (
    digest,
    exact_commit,
    file_sha,
    require,
    write,
)


def routes(rows):
    return [(e["method"], e["path"], e["status"]) for e in rows]


def changes(left, right):
    changed = []
    for index, (a, b) in enumerate(zip(left, right, strict=True)):
        if a != b:
            changed.append(
                {
                    "index": index,
                    "request": a["request_sha256"] != b["request_sha256"],
                    "response_fields": a.get("identity_sha256")
                    != b.get("identity_sha256"),
                }
            )
    return changed


def record(run, ref, expected):
    require(run["passed"] and run["pytest_exit"] == 0, "Failed invocation")
    require(run["fixed_ids"] and not run["sampling"], "Wrong measurement mode")
    require(run["metadata"] == dict(ref["metadata"], commit=expected), "Wrong checkout")
    require(stage_sequence(run) == stage_sequence(ref), "Different steps")
    requests = signatures(run)
    reference = signatures(ref)
    require(routes(requests) == routes(reference), "Changed route or status")
    changed = changes(reference, requests)
    tables = [k for k in ref["tables"] if ref["tables"][k] != run["tables"].get(k)]
    return {
        "commit": expected,
        "report_sha256": digest(run),
        "wall_s": run["wall_s"],
        "cpu_s": run["cpu_s"],
        "peak_kib": run["VmHWM"],
        "io": run["io"],
        "pytest": run["phases"],
        "responses": len(requests),
        "exchange_sha256": digest(requests),
        "changed_exchanges_from_a1": changed,
        "sqlite": run["sqlite"],
        "tables": run["tables"],
        "changed_tables_from_a1": tables,
        "seed_sha256": run.get("seed_sha256"),
    }


def telemetry(directory, run):
    source = directory / "summary.json"
    events = directory / "events.jsonl"
    report = json.loads(source.read_text(encoding="utf-8"))
    observed = list(map(json.loads, events.read_text(encoding="utf-8").splitlines()))
    require(
        observed[0] == {"kind": "selection", "node_ids": [run["node"]]},
        "Different node",
    )
    require(
        report["selected_cases"] == report["cases_with_teardown_report"] == 1,
        "Missing node",
    )
    require(
        report["exit_code"] == 0 and report["phase_seconds"] == run["phases"],
        "Wrong phases",
    )
    require(
        report["phase_outcomes"]
        == {f"{p}:passed": 1 for p in ("setup", "call", "teardown")},
        "Unsuccessful phase",
    )
    return {
        "events_sha256": file_sha(events),
        "summary_sha256": file_sha(source),
        "started_at": report["started_at"],
        "collection_seconds": report["collection_seconds"],
        "phase_outcomes": report["phase_outcomes"],
    }


def refusal(root, baseline, candidate):
    runs = load_reports(root)
    evidence = {}
    for arm, run in runs.items():
        pin = baseline if arm.startswith("a") else candidate
        evidence[arm] = record(run, runs["a1"], pin)
        evidence[arm]["telemetry"] = telemetry(root / f"fifa-{arm}", run)
    rows = evidence["b1"]["changed_exchanges_from_a1"]
    require(rows and evidence["b1"]["changed_tables_from_a1"], "Missing divergence")
    first = signatures(runs["a1"])[rows[0]["index"]]
    return {
        "accepted_pair": False,
        "node": runs["a1"]["node"],
        "baseline_metadata": runs["a1"]["metadata"],
        "first_difference_from_a1": first["path"],
        "completed_independent_observations": evidence,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("baseline", type=exact_commit)
    parser.add_argument("candidate", type=exact_commit)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    write(args.output, refusal(args.directory, args.baseline, args.candidate))
