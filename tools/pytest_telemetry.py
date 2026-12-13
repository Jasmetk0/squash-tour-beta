"""Opt-in timing for the existing serial pytest invocation."""

from __future__ import annotations

from collections import Counter, defaultdict
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import platform
from time import perf_counter

import pytest


class PytestTelemetry:
    def __init__(self, path, *, partition, partitions, audit):
        self.path = path
        self.partition = partition
        self.partitions = partitions
        self.audit = audit
        self.started_at = datetime.now(timezone.utc).isoformat()
        self.started = perf_counter()
        self.collection_seconds = None
        self.selected = None
        self.first_failure_seconds = None
        self.phase_seconds = defaultdict(float)
        self.node_seconds = defaultdict(float)
        self.fixture_seconds = defaultdict(float)
        self.fixture_invocations = Counter()
        self.outcomes = Counter()
        self.torn_down = set()

    def elapsed(self):
        return perf_counter() - self.started

    def event(self, kind, **fields):
        self.stream.write(json.dumps({"kind": kind, **fields}) + "\n")
        # Preserve the last completed phases if pytest is interrupted.
        self.stream.flush()

    def failure(self):
        if self.first_failure_seconds is None:
            self.first_failure_seconds = self.elapsed()

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_collection(self):
        started = perf_counter()
        try:
            return (yield)
        finally:
            self.collection_seconds = perf_counter() - started

    def pytest_collectreport(self, report):
        if report.failed:
            self.failure()
            self.event("collection_failure", node_id=report.nodeid)

    @pytest.hookimpl(trylast=True)
    def pytest_collection_finish(self, session):
        # The existing partition hook executes first. Keep duplicates visible.
        nodes = [item.nodeid for item in session.items]
        self.selected = len(nodes)
        self.event("selection", node_ids=nodes)

    def pytest_runtest_logreport(self, report):
        # pytest creates the outer report first, then labels unittest subtests
        # before logreport. Their durations are already in the enclosing call.
        if isinstance(report, getattr(pytest, "SubtestReport", ())):
            self.event("subtest", node_id=report.nodeid, outcome=report.outcome, seconds=report.duration)
            if report.failed:
                self.failure()
            return
        self.phase_seconds[report.when] += report.duration
        self.node_seconds[report.nodeid] += report.duration
        self.outcomes[f"{report.when}:{report.outcome}"] += 1
        if report.failed:
            self.failure()
        if report.when == "teardown":
            self.torn_down.add(report.nodeid)
        self.event(
            "phase", node_id=report.nodeid, phase=report.when,
            seconds=report.duration, outcome=report.outcome,
            xfail=hasattr(report, "wasxfail"),
        )

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_fixture_setup(self, fixturedef, request):
        started = perf_counter()
        try:
            return (yield)
        finally:
            seconds = perf_counter() - started
            # pytest invokes this hook on setup, not on reuse of a cached value.
            code = getattr(fixturedef.func, "__code__", None)
            source = fixturedef.baseid
            if code is not None:
                # Keep repository-relative paths and avoid embedding runner paths.
                path = Path(code.co_filename)
                try:
                    path = path.relative_to(Path.cwd())
                except ValueError:
                    path = Path(path.name)
                source = f"{path.as_posix()}:{code.co_firstlineno}"
            name = f"{source}::{fixturedef.argname}"
            self.fixture_seconds[name] += seconds
            self.fixture_invocations[name] += 1
            self.event(
                "fixture_setup", fixture=name, scope=fixturedef.scope,
                owner_node_id=request.node.nodeid, seconds=seconds,
            )

    def run(self, args, *, plugins):
        self.path.mkdir(parents=True, exist_ok=True)
        result = None
        with (self.path / "events.jsonl").open("w", encoding="utf-8") as self.stream:
            try:
                result = pytest.main(args, plugins=[*plugins, self])
                return result
            finally:
                self.write_summary(result)

    def write_summary(self, result):
        elapsed = self.elapsed()
        metadata = {
            field.removeprefix("GITHUB_").lower(): os.environ.get(field)
            for field in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_WORKFLOW",
                          "GITHUB_JOB", "GITHUB_EVENT_NAME", "GITHUB_SHA")
        }
        summary = {
            "schema_version": 1,
            "ci": metadata,
            "pr_head_sha": os.environ.get("TEST_TELEMETRY_PR_HEAD"),
            "python": platform.python_version(),
            "pytest": pytest.__version__,
            "os": platform.system(),
            "arch": platform.machine(),
            "runner_image": os.environ.get("ImageVersion"),
            "partition": None if self.audit else self.partition,
            "partitions": self.partitions,
            "mode": "collection" if self.audit else "execution",
            "started_at": self.started_at,
            "exit_code": None if result is None else int(result),
            "selected_cases": self.selected,
            "cases_with_teardown_report": len(self.torn_down),
            "collection_seconds": self.collection_seconds,
            "test_process_wall_seconds": elapsed,
            "test_process_runner_minutes": elapsed / 60,
            "time_to_first_failure_seconds": self.first_failure_seconds,
            "phase_seconds": dict(self.phase_seconds),
            "phase_outcomes": dict(self.outcomes),
            "top_tests": [
                {"node_id": node, "seconds": seconds}
                for node, seconds in sorted(self.node_seconds.items(), key=lambda row: -row[1])[:10]
            ],
            "top_fixtures": [
                {"fixture": name, "seconds": seconds, "setups": self.fixture_invocations[name]}
                for name, seconds in sorted(self.fixture_seconds.items(), key=lambda row: -row[1])[:10]
            ],
        }
        report = json.dumps(summary, indent=2) + "\n"
        (self.path / "summary.json").write_text(report, encoding="utf-8")
        print(f"PYTEST_TELEMETRY {json.dumps(summary, separators=(',', ':'))}")
