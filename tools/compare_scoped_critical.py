"""Local scoped-collection experiment; emits no CI attestation or verdict."""

from __future__ import annotations

import argparse
import json
import os
import platform
import sqlite3
import subprocess
from collections import Counter
from hashlib import sha256
from importlib.metadata import distributions
from pathlib import Path, PurePosixPath
from time import perf_counter
from uuid import uuid4

import pytest

from tools.pytest_telemetry import (
    linux_usage,
    require_complete_checkout,
    require_seed,
    settings_digest,
    skip_reason,
)
from tools.run_pr_critical_shard import (
    apply_partition,
    assign_modules,
    shared_consumers,
)
from tools.verify_critical_matrix import check_collection

LOCK = Path(".github/requirements/fast-ci-linux.lock.txt")
WEIGHTS = Path("tools/fast_ci_observed_module_seconds.json")
ARGS = (
    "-o",
    "addopts=",
    "-m",
    "pr_critical",
    "--maxfail=1",
    "-p",
    "no:cacheprovider",
    "-qq",
)


def encoded(value):
    return json.dumps(value, separators=(",", ":"), sort_keys=True, ensure_ascii=True).encode()


def digest(value):
    return sha256(encoded(value)).hexdigest()


def identity():
    require_complete_checkout()
    return {
        "checkout": subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], text=True).strip(),
        "lock": sha256(LOCK.read_bytes()).hexdigest(),
        "settings": settings_digest(),
        "event": os.environ.get("GITHUB_EVENT_NAME"),
        "installed": digest(sorted((distribution.name, distribution.version) for distribution in distributions())),
        "platform": [
            platform.system(),
            platform.machine(),
            platform.python_version(),
            sqlite3.sqlite_version,
        ],
    }


def signature(items):
    cases = []
    for item in items:
        fixtures = list(item.fixturenames)
        require_seed(item.nodeid, fixtures)
        cases.append([item.nodeid, fixtures, [marker.name for marker in item.iter_markers()]])
    return cases


def module(node):
    return node.split("::", 1)[0]


def tracked_sources():
    return set(subprocess.check_output(["git", "ls-files", "-z", "--", "tests"]).decode().split("\0"))


def validate_plan(plan, expected_identity, tracked):
    if not isinstance(plan, dict) or set(plan) != {
        "identity",
        "shards",
        "plan_sha256",
        "schema",
    }:
        raise ValueError("Malformed local plan")
    body = {key: value for key, value in plan.items() if key != "plan_sha256"}
    if type(plan["schema"]) is not int or plan["schema"] != 1 or digest(body) != plan["plan_sha256"]:
        raise ValueError("Unsupported or damaged local plan")
    if plan["identity"] != expected_identity:
        raise ValueError("Local plan does not match the current checkout or settings")
    shards = plan["shards"]
    if not isinstance(shards, list) or not shards:
        raise ValueError("Missing local shard rosters")
    nodes, files = set(), set()
    for shard in shards:
        if not isinstance(shard, list) or not shard:
            raise ValueError("Empty or malformed local shard")
        current = set()
        for row in shard:
            if not isinstance(row, list) or len(row) != 3:
                raise ValueError("Malformed local case")
            node, fixtures, markers = row
            if (
                not isinstance(node, str)
                or not node.partition("::")[2]
                or not isinstance(fixtures, list)
                or not isinstance(markers, list)
                or not all(isinstance(value, str) and value for value in fixtures + markers)
                or "pr_critical" not in markers
            ):
                raise ValueError("Invalid local case")
            path = module(node)
            posix = PurePosixPath(path)
            if (
                path not in tracked
                or not path.startswith("tests/")
                or posix.suffix != ".py"
                or path != posix.as_posix()
                or ".." in posix.parts
                or not Path(path).is_file()
                or Path(path).resolve() != Path.cwd() / path
            ):
                raise ValueError(f"Untracked or noncanonical test path: {path}")
            if node in nodes:
                raise ValueError(f"Duplicate local case: {node}")
            nodes.add(node)
            current.add(path)
        if files & current:
            raise ValueError("A test module was split between local shards")
        files.update(current)
    check_collection(nodes)


def fixture_origin(fixturedef, checkout):
    """Distinguish same-named fixture files without recording runner paths."""
    func = fixturedef.func
    code = getattr(func, "__code__", None)
    if code is None:
        return ["registered", fixturedef.baseid, getattr(func, "__module__", None),
                getattr(func, "__qualname__", type(func).__qualname__)]
    source = Path(code.co_filename)
    if source.is_absolute() and source.is_relative_to(checkout):
        return ["checkout", source.relative_to(checkout).as_posix(), code.co_firstlineno]
    # External fixture packages are separately pinned by the plan's installed
    # dependency digest. Keep module/qualname as well as a portable filename.
    return ["external", getattr(func, "__module__", None),
            getattr(func, "__qualname__", code.co_name), source.name, code.co_firstlineno]


class Observe:
    def __init__(self, *, partitions=None, expected=None, reference=False):
        self.partitions = partitions
        self.expected = expected
        self.reference = reference
        self.collection_seconds = None
        self.cases = []
        self.shards = None
        self.incomplete = []
        self.phases = []
        self.fixtures = []
        self.checkout = Path.cwd().resolve()

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_collection(self):
        started = perf_counter()
        try:
            return (yield)
        finally:
            self.collection_seconds = perf_counter() - started

    def pytest_collectreport(self, report):
        if report.failed or report.skipped:
            self.incomplete.append(report.nodeid)

    @pytest.hookimpl(tryfirst=True)
    def pytest_collection_finish(self, session):
        if self.incomplete:
            pytest.exit(f"Incomplete local collection: {self.incomplete[:3]}", returncode=1)
        if self.reference:
            apply_partition(session, {module(case[0]) for case in self.expected})

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session):
        # Unlike a second --collect-only process, this sees the collection that
        # is about to execute, after all collection hooks have completed.
        self.cases = signature(session.items)
        if self.expected is not None and self.cases != self.expected:
            pytest.exit(
                "Ordered local cases, fixtures or markers differ from the audited roster",
                returncode=1,
            )
        if self.partitions is None:
            return
        raw = json.loads(WEIGHTS.read_bytes())
        if raw["schema_version"] != 1:
            pytest.exit("Unsupported local shard weights schema", returncode=1)
        measured = {path: tuple(value) for path, value in raw["measurements"].items()}
        counts = Counter(module(row[0]) for row in self.cases)
        allocation = assign_modules(
            counts,
            self.partitions,
            measured=measured,
            consumers=shared_consumers(session.items),
        )
        self.shards = [[row for row in self.cases if module(row[0]) in group] for group in allocation]

    @pytest.hookimpl(tryfirst=True)
    def pytest_fixture_setup(self, fixturedef, request):
        source = fixture_origin(fixturedef, self.checkout)
        self.fixtures.append([request.node.nodeid, fixturedef.argname, fixturedef.scope, source])

    def pytest_runtest_logreport(self, report):
        self.phases.append(
            [
                report.nodeid,
                report.when,
                report.outcome,
                hasattr(report, "wasxfail"),
                skip_reason(report),
            ]
        )


def require_complete_execution(expected, observation):
    """An exit code of zero is not proof that pytest executed the planned cases."""
    if observation.cases != expected:
        raise ValueError("Pytest did not enter the execution loop with the expected roster")
    # Compare ordered per-node phases rather than their totals: a run can have
    # apparently correct global counts while repeating or omitting a case.
    complete = [
        [row[0], phase, "passed", False, None]
        for row in expected
        for phase in ("setup", "call", "teardown")
    ]
    if observation.phases != complete:
        raise ValueError("Missing or non-passing ordered pytest execution phases")


def choose_probe(plan, probe):
    if not probe:
        raise ValueError("Bounded execution needs exact full module names with --probe")
    wanted = set(probe)
    if len(wanted) != len(probe):
        raise ValueError("Duplicate probe module")
    # Keep one original shard so the test order and shared fixture scope match
    # the real worker's projection exactly. Do not mix unrelated partitions.
    candidates = [shard for shard in plan["shards"] if wanted <= {module(row[0]) for row in shard}]
    if len(candidates) != 1:
        raise ValueError("Probe must be contained in exactly one original local shard")
    return [row for row in candidates[0] if module(row[0]) in wanted]


def main(argv=None):
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("mode", choices=["plan", "scoped", "reference"])
    cli.add_argument("manifest", type=Path, help="new/read-only manifest outside the checkout")
    cli.add_argument("--partition", type=int)
    cli.add_argument("--probe", action="append", default=[])
    cli.add_argument(
        "--report",
        required=True,
        type=Path,
        help="new local report outside the checkout",
    )
    args = cli.parse_args(argv)
    manifest, report = args.manifest.resolve(), args.report.resolve()
    if any(path.is_relative_to(Path.cwd()) for path in (manifest, report)) or manifest == report:
        cli.error("Choose separate manifest and report paths outside the checkout")
    if report.exists() or (args.mode == "plan" and manifest.exists()):
        cli.error("Refusing to overwrite previous local results")
    stamp = identity()
    tracked = tracked_sources()
    expected = None
    if args.mode == "plan":
        if args.probe or args.partition is not None:
            cli.error("The planner always collects the entire critical selection")
    else:
        plan = json.loads(manifest.read_bytes())
        validate_plan(plan, stamp, tracked)
        if args.partition is not None:
            if args.probe or args.mode != "scoped" or not 0 <= args.partition < len(plan["shards"]):
                cli.error("Select a valid scoped --partition, or a bounded --probe for execution")
            expected = plan["shards"][args.partition]
        else:
            expected = choose_probe(plan, args.probe)
    observation = Observe(
        partitions=13 if args.mode == "plan" else None,
        expected=expected,
        reference=args.mode == "reference",
    )
    cmd = [*ARGS]
    if args.mode == "plan" or args.partition is not None:
        cmd.append("--collect-only")
    if args.mode == "scoped":
        cmd.extend(dict.fromkeys(module(row[0]) for row in expected))
    started = perf_counter()
    result = pytest.main(cmd, plugins=[observation])
    seconds = perf_counter() - started
    if result != pytest.ExitCode.OK:
        return int(result)

    if identity() != stamp:
        raise ValueError("Local checkout or test settings changed during execution")
    if args.mode == "plan":
        planned = [row[0] for shard in observation.shards for row in shard]
        collected = [row[0] for row in observation.cases]
        if Counter(planned) != Counter(collected):
            raise ValueError("Local partition plan does not exactly cover the full selection")
        plan = {"schema": 1, "identity": stamp, "shards": observation.shards}
        plan["plan_sha256"] = digest(plan)
        validate_plan(plan, stamp, tracked)
        with manifest.open("xb") as output:
            output.write(encoded(plan) + b"\n")
    elif args.partition is None:
        require_complete_execution(expected, observation)
    elif observation.cases != expected or observation.phases:
        raise ValueError("Incomplete or unexpected execution during local collection-only probe")
    with report.open("x", encoding="utf-8") as output:
        json.dump(
            {
                "schema": 2,
                "run_id": uuid4().hex,
                "mode": args.mode,
                "partition": args.partition,
                "plan_sha256": plan["plan_sha256"],
                "selected": len(observation.cases),
                "case_sha256": digest(observation.cases),
                "fixture_sha256": digest(observation.fixtures),
                "phase_sha256": digest(observation.phases),
                "phase_counts": dict(Counter(f"{row[1]}:{row[2]}" for row in observation.phases)),
                "collection_seconds": observation.collection_seconds,
                "pytest_wall_seconds": seconds,
                "usage": linux_usage(),
            },
            output,
            indent=2,
        )
        output.write("\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
