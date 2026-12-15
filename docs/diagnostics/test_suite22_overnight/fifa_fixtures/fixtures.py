"""Measure the seven FIFA test modules in a clean checkout, one process per repetition."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from collections import Counter, defaultdict
from functools import wraps
from pathlib import Path

from series import LABELS, capture, workspace

from scripts import process_measurement as process
from scripts.profile_native_week_ab import file_sha, git, metadata, require, write
from tools.check_fast_ci_python_lock import main as verify_lock
from tools.pytest_telemetry import PytestTelemetry

MODULES = {
    "2023_ranking_outcome_validation": "build_audit",
    "dimension_score_prototype_audit": "build_audit",
    "structural_feature_hypotheses": "build_audit",
    "prototype_signal_audit": "build_audit",
    "country_calibration_signals": "build_signals",
    "dimension_evidence_scores": "build_dimension_evidence_scores",
    "observation_identity_resolutions": "build_resolution_sets",
}
BUILDERS = {f"tests/application/test_fifa_{k}.py": v for k, v in MODULES.items()}


def fixture_name(builder):
    return {
        "build_signals": "result",
        "build_dimension_evidence_scores": "result",
        "build_resolution_sets": "sets",
    }.get(builder, "audit")


def io():
    path = Path("/proc/self/io")
    return {
        k: int(v)
        for k, v in (line.split(":") for line in path.read_text().splitlines())
    }


class Review:
    def __init__(self, evidence, reverse):
        self.evidence = evidence
        self.reverse = reverse
        self.nodes = []
        self.reports = defaultdict(list)

    def capture(self, path, original):
        @wraps(original)
        def wrapper(*args, **kwargs):
            require(not (args or kwargs), "Report inputs differ")
            result = original()
            encoded = json.dumps(
                result,
                default=lambda x: x.model_dump(mode="json"),
                separators=(",", ":"),
                allow_nan=False,
            )
            self.reports[path].append(
                hashlib.sha256(encoded.encode("utf-8")).hexdigest()
            )
            return result

        return wrapper

    def pytest_collection_modifyitems(self, items):
        if self.reverse:
            items.reverse()
        modules = {}
        for item in items:
            self.nodes.append(item.nodeid)
            require(item.get_closest_marker("pr_critical"), "Unexpected marker")
            modules[item.nodeid.split("::")[0]] = item.module
        require(set(modules) == set(BUILDERS), "Missing module")
        if self.evidence:
            for path, module in modules.items():
                name = BUILDERS[path]
                setattr(module, name, self.capture(path, getattr(module, name)))


def start_report(review):
    report = metadata()
    report.update(
        driver_sha256=file_sha(Path(__file__)),
        scripts=git("rev-parse", "HEAD:scripts"),
        config=git("rev-parse", "HEAD:config"),
        lock=file_sha(Path(".github/requirements/fast-ci-linux.lock.txt")),
        affinity=sorted(os.sched_getaffinity(0)),
        nodes=review.nodes,
        reverse=review.reverse,
        evidence=review.evidence,
        fingerprints=review.reports,
        passed=False,
    )
    return report


def verify_run(telemetry, review, report):
    require(
        telemetry.selected == len(telemetry.torn_down) == len(review.nodes) == 36
        and telemetry.torn_down == set(review.nodes)
        and telemetry.outcomes
        == Counter({"setup:passed": 36, "call:passed": 36, "teardown:passed": 36}),
        "Unexpected pytest coverage",
    )
    if review.evidence:
        require(set(review.reports) == set(BUILDERS), "Missing report")
        require(
            all(len(set(h)) == 1 for h in review.reports.values()),
            "Unstable report",
        )
    require(
        git("rev-parse", "HEAD") == report["commit"]
        and not git("status", "--porcelain"),
        "Checkout changed during execution",
    )


def run(label):
    verify_lock()
    require(
        sys.flags.optimize == 0 and not git("status", "--porcelain"),
        "Require clean checkout",
    )
    require(os.environ.get("PYTHONHASHSEED") == "0", "Specify PYTHONHASHSEED=0")
    directory = capture(workspace(), label)
    directory.mkdir(mode=0o700)
    review = Review(evidence=label.endswith("e"), reverse=label == "be")
    report = start_report(review)
    telemetry = PytestTelemetry(directory, partition=0, partitions=1, audit=False)
    before = io()
    wall, cpu = time.perf_counter(), time.process_time()
    try:
        status = telemetry.run([*BUILDERS, "-vv", "--durations=0"], plugins=[review])
        report.update(
            wall_s=time.perf_counter() - wall, cpu_s=time.process_time() - cpu
        )
        report.update(process.memory_kib())
        report.update(
            io={k: v - before[k] for k, v in io().items()},
            pytest_exit=int(status),
            node_seconds=telemetry.node_seconds,
            phases=telemetry.phase_seconds,
            fixture_invocations=telemetry.fixture_invocations,
            fixture_seconds=telemetry.fixture_seconds,
        )
        if status:
            return int(status)
        verify_run(telemetry, review, report)
        report["passed"] = True
    finally:
        write(directory / "run.json", report)
    return 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("label", choices=LABELS)
    sys.exit(run(parser.parse_args().label))
