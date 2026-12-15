"""Opt-in timing for the existing serial pytest invocation."""

from __future__ import annotations

import json
import os
import platform
import sqlite3
import subprocess
import sys
from collections import Counter, defaultdict
from datetime import UTC, datetime
from hashlib import sha256
from importlib.metadata import distributions
from pathlib import Path
from time import perf_counter

import pytest

# Dedicated acceptance jobs can choose other calendars or supplied stores.
# A path digest cannot authenticate their contents across critical runners.
EXTERNAL_INPUTS = frozenset({
    "GLOBAL_SLOT_PREPARED_DATABASE", "GLOBAL_SLOT_PREPARED_V2_DATABASE", "GLOBAL_SLOT_CALENDAR",
    "NATIVE_GROUP_CALENDAR", "SAVED_V2_RESTORE_FIXTURE_DIR", "SQUASH_LAB_FIXTURE_ROOT",
    "SQUASH_GEN1_DATABASE_URL", "G2_ATTEST_KEY", "G2_ATTEST_MANIFEST_OVERRIDE",
})


def checked_inputs():
    external = EXTERNAL_INPUTS.intersection(os.environ)
    if external:
        raise ValueError(f"Unexpected Fast CI input override {sorted(external)}")
    actual = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], text=True).strip()
    if actual != os.environ["GITHUB_SHA"]:
        raise ValueError("The tested Git checkout differs from the event SHA")
    # git diff can silently omit modified or missing files marked
    # assume-unchanged or skip-worktree. Only pytest needs a full checkout.
    tracked = subprocess.check_output(["git", "ls-files", "-v", "-z", "--", "."])
    if not tracked.endswith(b"\0") or any(not entry.startswith(b"H ") for entry in tracked[:-1].split(b"\0")):
        raise ValueError("Critical pytest requires a complete Git index without hidden files")
    subprocess.run(["git", "diff", "--exit-code", "--quiet", "HEAD", "--", "."], check=True)
    if subprocess.check_output(["git", "ls-files", "--others", "--exclude-standard"]):
        raise ValueError("Untracked files in the tested checkout")
    return actual


def fast_ci_identity():
    # Local profiling and archived v1 telemetry have no acceptance identity.
    # The Fast CI verifier always requires it, including on partial retries.
    if "TEST_TELEMETRY_PR_BASE" not in os.environ:
        return None
    actual = checked_inputs()
    lock = Path(".github/requirements/fast-ci-linux.lock.txt")
    installed = sorted((dist.name, dist.version) for dist in distributions())
    settings = {
        key: value for key, value in os.environ.items()
        if key.startswith(("BETA_ENGINE_", "G2_", "SQUASH_", "PYTEST_", "GLOBAL_SLOT_", "NATIVE_GROUP_", "SAVED_V2_"))
        and key != "PYTEST_CURRENT_TEST"
    }
    settings["PYTHONHASHSEED"] = os.environ.get("PYTHONHASHSEED")
    # Normalize the checked-out source root, never emit runner paths.
    settings["PYTHONPATH"] = [
        "<checkout>/src" if Path(entry).resolve() == Path.cwd() / "src" else entry
        for entry in os.environ.get("PYTHONPATH", "").split(os.pathsep)
    ]
    return {
        "checkout_sha": actual,
        "pr_base_sha": os.environ["TEST_TELEMETRY_PR_BASE"],
        "lock_sha256": sha256(lock.read_bytes()).hexdigest(),
        "installed_sha256": sha256(json.dumps(installed).encode()).hexdigest(),
        "settings_sha256": sha256(json.dumps(settings, sort_keys=True).encode()).hexdigest(),
        "implementation": platform.python_implementation(),
        "optimization": sys.flags.optimize,
        "sqlite": sqlite3.sqlite_version,
    }


def linux_usage():
    """Cumulative process statistics. Child peaks are never added to parent RSS."""
    if not sys.platform.startswith("linux"):
        return None
    import resource

    fields = ("ru_utime", "ru_stime", "ru_maxrss", "ru_inblock", "ru_oublock")
    return {
        label: {field: getattr(usage, field) for field in fields}
        for label, usage in (("process", resource.getrusage(resource.RUSAGE_SELF)),
                             ("waited_children", resource.getrusage(resource.RUSAGE_CHILDREN)))
    }


def skip_reason(report):
    """Do not publish arbitrary pytest messages, paths or mount diagnostics."""
    if not report.skipped or not isinstance(report.longrepr, tuple):
        return None
    path, _, reason = report.longrepr
    source = Path(path).resolve()
    if (source == Path.cwd() / "tests/application/test_codeql_security_boundaries.py"
            and reason == "Skipped: requires an actual Windows junction"):
        return "windows_junction"
    if (source == Path.cwd() / "tests/support/fault_kit.py"
            and reason.startswith("Skipped: cannot mount a bounded tmpfs here (needs root): ")):
        return "bounded_tmpfs"
    return "unplanned"


def reviewed_input(report):
    """Emit only reviewed synthetic inputs. Never publish arbitrary subtest values."""
    if __package__:
        from .verify_critical_matrix import REVIEWED_SUBTESTS
    else:
        # python tools/run_pr_critical_shard.py puts tools/ on sys.path.
        from verify_critical_matrix import REVIEWED_SUBTESTS

    approved = REVIEWED_SUBTESTS.get(report.nodeid)
    args = getattr(getattr(report, "context", None), "kwargs", None)
    if not approved or not isinstance(args, dict) or len(args) != 1:
        return None
    name, value = next(iter(args.items()))
    if not isinstance(name, str) or not isinstance(value, str):
        return None
    key = f"{name}={value}"
    return key if key in approved else None


class PytestTelemetry:
    def __init__(self, path, *, partition, partitions, audit):
        self.path = path
        self.partition = partition
        self.partitions = partitions
        self.audit = audit
        self.identity = fast_ci_identity()
        self.events_digest = sha256()
        self.started_at = datetime.now(UTC).isoformat()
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
        data = (json.dumps({"kind": kind, **fields}) + "\n").encode()
        self.stream.write(data)
        self.events_digest.update(data)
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
        elif report.skipped:
            self.event("collection_skip", node_id=report.nodeid)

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
            extra = {"reviewed_input": reviewed_input(report)} if self.identity else {}
            self.event("subtest", node_id=report.nodeid, outcome=report.outcome,
                       seconds=report.duration, xfail=hasattr(report, "wasxfail"), **extra)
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
            xfail=hasattr(report, "wasxfail"), skip_reason=skip_reason(report),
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
        with (self.path / "events.jsonl").open("wb") as self.stream:
            try:
                code = pytest.main(args, plugins=[*plugins, self])
                if self.identity and code == pytest.ExitCode.OK:
                    checked_inputs()
                result = code
                return result
            finally:
                plan = getattr(plugins[0], "partition_counts", None) if plugins else None
                self.write_summary(result, plan)

    def write_summary(self, result, plan):
        elapsed = self.elapsed()
        metadata = {
            field.removeprefix("GITHUB_").lower(): os.environ.get(field)
            for field in ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_WORKFLOW",
                          "GITHUB_JOB", "GITHUB_EVENT_NAME", "GITHUB_SHA")
        }
        summary = {
            "schema_version": 2 if self.identity else 1,
            "identity": self.identity,
            "events_sha256": self.events_digest.hexdigest(),
            "linux_rusage": linux_usage(),
            "ci": metadata,
            "pr_head_sha": os.environ.get("TEST_TELEMETRY_PR_HEAD"),
            "python": platform.python_version(),
            "pytest": pytest.__version__,
            "os": platform.system(),
            "arch": platform.machine(),
            "runner_image": os.environ.get("ImageVersion"),
            "partition": None if self.audit else self.partition,
            "partitions": self.partitions,
            "partition_counts": plan,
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
