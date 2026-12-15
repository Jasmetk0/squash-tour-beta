"""Run one fresh process per arm using the same private pathname for the source calendar.

The source metadata includes its absolute persistence path. Each run creates a
new empty directory and retires only that directory after recording the result.
A leftover directory from an interruption blocks reuse. Supply an existing,
dedicated mode-0700 directory outside the trusted clean Linux checkout.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sqlite3
import sys
import tempfile
from collections import Counter
from contextlib import closing, contextmanager
from dataclasses import dataclass
from pathlib import Path

import measure
import observe
import process_window
import response_bodies
from measure import CASES, Calls, elapsed, evidence, saved_kinds

from scripts.profile_native_week_ab import (
    digest,
    file_sha,
    git,
    metadata,
    require,
    sql_stats,
    write,
)
from tools.check_fast_ci_python_lock import main as verify_lock
from tools.pytest_telemetry import PytestTelemetry


@dataclass(frozen=True)
class Experiment:
    case: str
    sample: bool = False
    fixed_ids: bool = True
    keep_seed: bool = False

    @property
    def node(self):
        return CASES[self.case][0]


EXPERIMENTS = {
    "fifa-a1": Experiment("fifa"),
    "fifa-b1": Experiment("fifa"),
    "fifa-b2": Experiment("fifa", keep_seed=True),
    "fifa-a2": Experiment("fifa", keep_seed=True),
    "fifa-sample": Experiment("fifa", sample=True),
    "w52": Experiment("w52", sample=True, fixed_ids=False),
    "w80": Experiment("w80", sample=True, fixed_ids=False),
    "atp_preview": Experiment("atp_preview"),
    "atp_adopt": Experiment("atp_adopt"),
}


def private_root(root):
    require(root.is_absolute(), "Use an absolute path")
    require(root == root.resolve(strict=True), "Use a canonical path without links")
    require(root.is_dir(), "Create a private measurement directory first")
    require(root.stat().st_uid == os.getuid(), "Use your own directory")
    require(root.stat().st_mode & 0o077 == 0, "Use a private directory")
    require(not root.is_relative_to(Path.cwd()), "Keep data outside the checkout")
    require(not Path.cwd().is_relative_to(root), "Use a dedicated directory")


@contextmanager
def fresh_case(root):
    """Reuse the pathname only. Never remove an existing or substituted directory."""
    private_root(root)
    case = root / "isolated"
    with tempfile.TemporaryDirectory(dir=root) as cleanup:
        case.mkdir(mode=0o700)
        owned = case.lstat()
        try:
            yield case
        finally:
            require(os.path.samestat(owned, case.lstat()), "Case directory changed")
            case.rename(Path(cleanup) / "finished")


def environment(root, expected):
    import beta_engine

    require(sys.flags.optimize == 0, "Assertions required")
    require(os.environ.get("PYTHONHASHSEED") == "0", "Specify PYTHONHASHSEED=0")
    require(
        Path(beta_engine.__file__).resolve().is_relative_to(Path.cwd() / "src"),
        "Unexpected engine checkout",
    )
    verify_lock()
    meta = metadata()
    require(meta["commit"] == expected, "Wrong Git commit")
    require(not git("status", "--porcelain"), "Require a clean checkout")
    meta["native_week_helpers_sha256"] = meta.pop("runner_sha256")
    meta.update(
        driver_sha256=file_sha(Path(measure.__file__)),
        observer_sha256=file_sha(Path(observe.__file__)),
        workspace_driver_sha256=file_sha(Path(__file__)),
        process_clock_sha256=file_sha(Path(process_window.__file__)),
        response_driver_sha256=file_sha(Path(response_bodies.__file__)),
        root_path_sha256=hashlib.sha256(os.fsencode(root)).hexdigest(),
        sqlite=sqlite3.sqlite_version,
        lock_sha256=file_sha(Path(".github/requirements/fast-ci-linux.lock.txt")),
        config_tree=git("rev-parse", "HEAD:config"),
        affinity=sorted(os.sched_getaffinity(0)),
    )
    return meta


def calendar_source(database):
    """Capture the full, unmodified calendar, including its private path."""
    path = database.parent / "source" / "calendars.json"
    registry = json.loads(path.read_text(encoding="utf-8"))
    calendar = registry["calendars_by_season"]["2000/2001"]
    metadata = calendar["metadata"]
    require(metadata["persistence_path"] == str(path), "Unexpected calendar location")
    require(calendar["events"] == [] and metadata["event_count"] == 0, "Wrong events")
    return {
        "source_file_sha256": file_sha(path),
        "path_sha256": hashlib.sha256(os.fsencode(path)).hexdigest(),
        "build_fingerprint": metadata["build_fingerprint"],
        "entire_calendar_sha256": digest(calendar),
    }


def snapshot(database, output, tables):
    seed = output / "seed.sqlite"
    seed.touch(mode=0o600, exist_ok=False)
    with (
        closing(sqlite3.connect(database.as_uri() + "?mode=ro", uri=True)) as src,
        closing(sqlite3.connect(seed)) as dst,
    ):
        src.backup(dst)
        require(
            dst.execute("PRAGMA journal_mode=DELETE").fetchone() == ("delete",),
            "Expected standalone SQLite backup",
        )
    require(evidence(seed) == tables, "Changed during backup")
    seed.chmod(0o400)
    return file_sha(seed)


def materializations(observer):
    payloads = observer.payload_counts
    return {
        "distinct_payloads": len(payloads),
        "calls": sum(payloads.values()),
        "characters": sum(k[1] * v for k, v in payloads.items()),
        "histogram": sorted(payloads.values(), reverse=True),
    }


def verify_execution(telemetry, report):
    require(report["pytest_exit"] == 0, "Unsuccessful pytest invocation")
    require(telemetry.selected == 1, "Unexpected selection")
    require(telemetry.torn_down == {report["node"]}, "Missing teardown")
    require(
        telemetry.outcomes
        == Counter({"setup:passed": 1, "call:passed": 1, "teardown:passed": 1}),
        "Incomplete pytest run",
    )
    require(report["requests"], "Missing HTTP calls")
    for row in report["requests"]:
        require(row["status"] or row["path"] == "/health", "Missing HTTP response")


def process_receipt(output):
    summary = json.loads((output / "summary.json").read_text(encoding="utf-8"))
    return {
        "events_sha256": file_sha(output / "events.jsonl"),
        "events": [
            json.loads(s)
            for s in (output / "events.jsonl").read_text(encoding="utf-8").splitlines()
        ],
        "fixtures": summary["top_fixtures"],
        "summary_sha256": file_sha(output / "summary.json"),
        "started_at": summary["started_at"],
        "pytest": summary["pytest"],
        "collection_seconds": summary["collection_seconds"],
        "test_process_wall_seconds": summary["test_process_wall_seconds"],
        "phase_seconds": summary["phase_seconds"],
        "phase_outcomes": summary["phase_outcomes"],
        "selected_cases": summary["selected_cases"],
        "torn_down_cases": summary["cases_with_teardown_report"],
        "nodes": [row["node_id"] for row in summary["top_tests"]],
    }


def finish_case(calls, output, report, experiment):
    path = calls.database
    report["telemetry"] = process_receipt(output)
    report["sqlite"] = sql_stats(path)
    report["tables"] = evidence(path)
    report["saved_kinds"] = saved_kinds(path)
    if experiment.case == "fifa":
        response_bodies.verify_history(path, report["requests"])
        report["calendar_input"] = calendar_source(path)
    if experiment.sample:
        report["large_materializations"] = materializations(calls.observations)
    if experiment.keep_seed:
        report["seed_sha256"] = snapshot(path, output, report["tables"])


def measure_case(root, label, expected):
    private_root(root)
    experiment = EXPERIMENTS[label]
    output = root / label
    output.mkdir(mode=0o700)
    factory = response_bodies.BodyCalls if experiment.case == "fifa" else Calls
    calls = factory(experiment.case, experiment.sample, experiment.fixed_ids)
    report = {
        "metadata": environment(root, expected),
        "node": experiment.node,
        "test_blob": git("rev-parse", f"HEAD:{experiment.node.split('::')[0]}"),
        "fixed_ids": experiment.fixed_ids,
        "sampling": experiment.sample,
        "requests": calls.requests,
        "stages": calls.stages,
        "passed": False,
    }
    telemetry = PytestTelemetry(output, partition=0, partitions=1, audit=False)
    try:
        with fresh_case(root) as tmp:
            args = [
                experiment.node,
                "-s",
                "-vv",
                "--durations=0",
                "--basetemp",
                str(tmp / "pytest"),
            ]
            with elapsed(report):
                status = telemetry.run(args, plugins=[calls])
            report["process_through_pytest"] = process_window.through_pytest()
            report.update(pytest_exit=int(status), phases=dict(telemetry.phase_seconds))
            verify_execution(telemetry, report)
            finish_case(calls, output, report, experiment)
        require(
            environment(root, expected) == report["metadata"], "Changed environment"
        )
        report["passed"] = True
    finally:
        write(output / "report.json", report)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", choices=EXPERIMENTS)
    parser.add_argument("commit", help="Full 40-character expected checkout SHA")
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    measure_case(args.directory, args.label, args.commit)
