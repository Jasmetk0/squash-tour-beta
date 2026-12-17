"""Opt-in plan for running exactly the modules assigned by one full Fast CI audit.

The GitHub workflow does not use this experiment. A future caller must obtain
the plan and its checksum from the actual successful planner job, not from an
arbitrary artifact download. Exact collection is necessary but not sufficient
evidence of execution parity.
"""

from __future__ import annotations

from dataclasses import dataclass
import hashlib
from importlib.metadata import distributions
import json
import os
from pathlib import Path, PurePosixPath
import platform
import re
import sqlite3
import subprocess
import sys
from time import perf_counter

import pytest

if __package__:
    from .pytest_telemetry import EXTERNAL_INPUTS, require_complete_checkout, require_seed, settings_digest
    from .verify_critical_matrix import action_id, check_collection, checkout_proof, runner_image
else:
    from pytest_telemetry import EXTERNAL_INPUTS, require_complete_checkout, require_seed, settings_digest
    from verify_critical_matrix import action_id, check_collection, checkout_proof, runner_image


SCHEMA = 1
MAX_BYTES = 4 * 1024 * 1024
WEIGHTS = Path("tools/fast_ci_observed_module_seconds.json")
LOCK = Path(".github/requirements/fast-ci-linux.lock.txt")


def encoded(value) -> bytes:
    return json.dumps(value, ensure_ascii=True, separators=(",", ":"), sort_keys=True).encode("ascii")


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def valid_digest(value) -> bool:
    return isinstance(value, str) and re.fullmatch(r"[a-f0-9]{64}", value) is not None


def context() -> dict:
    """Bind the plan to the clean checkout, effective settings, and Python runtime."""
    if EXTERNAL_INPUTS.intersection(os.environ):
        raise ValueError("Scoped collection does not allow external test inputs")
    if os.environ.get("GITHUB_EVENT_NAME") != "pull_request":
        raise ValueError("Scoped collection requires the Fast CI pull_request selector")
    if os.environ.get("PYTEST_ADDOPTS") or os.environ.get("PYTEST_PLUGINS"):
        raise ValueError("Scoped collection does not allow additional pytest options/plugins")
    if platform.python_implementation() != "CPython" or sys.version_info[:2] != (3, 11) or sys.flags.optimize:
        raise ValueError("Scoped collection requires unoptimized CPython 3.11")
    require_complete_checkout()
    head = subprocess.check_output(["git", "rev-parse", "--verify", "HEAD"], text=True).strip()
    if not re.fullmatch(r"[a-f0-9]{40}", head):
        raise ValueError("Unexpected scoped collection checkout")
    env = os.environ
    action_keys = ("GITHUB_RUN_ID", "GITHUB_RUN_ATTEMPT", "GITHUB_SHA",
                   "TEST_TELEMETRY_PR_HEAD", "TEST_TELEMETRY_PR_BASE")
    action = None
    if any(key in env for key in action_keys):
        if not all(key in env for key in action_keys):
            raise ValueError("Incomplete scoped Actions identity")
        run = action_id(env["GITHUB_RUN_ID"])
        attempt = int(action_id(env["GITHUB_RUN_ATTEMPT"]))
        pr_head, base = env["TEST_TELEMETRY_PR_HEAD"], env["TEST_TELEMETRY_PR_BASE"]
        checkout_proof(pr_head, base, env["GITHUB_SHA"], attempt)
        action = {"run": run, "attempt": attempt, "head": pr_head, "base": base,
                  "image": runner_image(env.get("ImageVersion"))}
    return {
        "checkout": head,
        "action": action,
        "settings": settings_digest(),
        "weights": digest(WEIGHTS.read_bytes()),
        "lock": digest(LOCK.read_bytes()),
        "python": platform.python_version(),
        "pytest": pytest.__version__,
        "system": platform.system(),
        "arch": platform.machine(),
        "sqlite": sqlite3.sqlite_version,
        "installed": digest(encoded(sorted((dist.name, dist.version) for dist in distributions()))),
    }


def module_path(node: str) -> str:
    if not isinstance(node, str) or not node.partition("::")[1] or not node.partition("::")[2]:
        raise ValueError("Malformed scoped node ID")
    module = node.partition("::")[0]
    # Avoid pytest option, argument-file, path traversal and node-selector syntax.
    # Limit only this experiment; the full planner remains usable otherwise.
    if not re.fullmatch(r"tests/(?:[A-Za-z0-9_.-]+/)*[A-Za-z0-9_.-]+\.py", module):
        raise ValueError("Unexpected scoped test module path")
    path = PurePosixPath(module)
    if path.as_posix() != module or ".." in path.parts:
        raise ValueError("Non-canonical scoped module path")
    return module


def tracked_modules() -> frozenset[str]:
    entries = subprocess.check_output(["git", "ls-files", "--stage", "-z", "--", "tests"])
    files = set()
    for entry in entries.split(b"\0"):
        if not entry:
            continue
        metadata, raw_path = entry.split(b"\t", 1)
        mode, _, stage = metadata.split()
        if mode in (b"100644", b"100755") and stage == b"0":
            # Pytest may have unrelated non-ASCII tracked data. Scope validation
            # never sends any such path to pytest as an argument.
            files.add(os.fsdecode(raw_path))
    return frozenset(files)


def checked_module_paths(modules, tracked) -> None:
    root = Path.cwd().resolve()
    for module in modules:
        candidate = root / module
        if module not in tracked or candidate.resolve() != candidate or not candidate.is_file():
            raise ValueError(f"Scoped test module is not a regular tracked file: {module}")


def collection_digest(items) -> str:
    rows = []
    for item in items:
        fixture_names = list(item.fixturenames)
        require_seed(item.nodeid, fixture_names)
        # Match both the dependency order and provider identities. Pytest 9.2
        # exposes the latter in FixtureInfo; the exact version is bound above.
        definitions = item._fixtureinfo.name2fixturedefs
        fixtures = [
            (name, [(definition.baseid, definition.scope, definition.func.__module__,
                     definition.func.__qualname__) for definition in definitions.get(name, ())])
            for name in fixture_names
        ]
        rows.append((item.nodeid, fixtures, [marker.name for marker in item.iter_markers()]))
    return digest(encoded(rows))


def build_plan(identity, items, allocation) -> dict:
    grouped = [[] for _ in allocation]
    owners = {module: partition for partition, modules in enumerate(allocation) for module in modules}
    if len(owners) != sum(map(len, allocation)):
        raise ValueError("A module was assigned to multiple scoped partitions")
    for item in items:
        grouped[owners[module_path(item.nodeid)]].append(item)
    return {
        "schema": SCHEMA, "identity": identity,
        "shards": [{"nodes": [item.nodeid for item in group], "collection": collection_digest(group)}
                   for group in grouped],
    }


def validate_plan(plan, identity, partitions, tracked) -> None:
    if (not isinstance(plan, dict) or set(plan) != {"schema", "identity", "shards"}
            or type(plan["schema"]) is not int or plan["schema"] != SCHEMA):
        raise ValueError("Unsupported scoped plan schema")
    # Canonical encoding also avoids Python treating True as the number 1.
    if encoded(plan["identity"]) != encoded(identity):
        raise ValueError("Scoped plan belongs to a different checkout, run, attempt or environment")
    shards = plan["shards"]
    if not isinstance(shards, list) or len(shards) != partitions:
        raise ValueError("Scoped plan has the wrong partition count")
    nodes = set()
    all_modules = set()
    for shard in shards:
        if (not isinstance(shard, dict) or set(shard) != {"nodes", "collection"}
                or not isinstance(shard["nodes"], list) or not valid_digest(shard["collection"])):
            raise ValueError("Invalid scoped partition data")
        modules = set()
        for node in shard["nodes"]:
            module = module_path(node)
            if node in nodes:
                raise ValueError("Duplicated scoped test node")
            nodes.add(node)
            modules.add(module)
        if all_modules.intersection(modules):
            raise ValueError("Scoped plan splits a pytest module")
        all_modules.update(modules)
    checked_module_paths(all_modules, tracked)
    # Keep the existing independent frozen witness and minimum, not only a
    # producer-asserted count. The current matrix verifier remains unchanged.
    check_collection(nodes)


def outside_checkout(path: Path) -> Path:
    path = path.resolve()
    if path.is_relative_to(Path.cwd().resolve()):
        raise ValueError("Keep the scoped plan outside of the tested checkout")
    return path


def write_plan(path, plan) -> str:
    path = outside_checkout(path)
    data = encoded(plan)
    if len(data) > MAX_BYTES:
        raise ValueError("Scoped plan exceeds the bounded size")
    # Never overwrite another run's plan. A partially written file does not
    # have a published digest and cannot be accepted by read_plan.
    with path.open("xb") as stream:
        stream.write(data)
    return digest(data)


def producer_identity(identity, producer_attempt):
    if producer_attempt is None:
        return identity
    attempt = int(action_id(producer_attempt))
    action = identity["action"]
    if action is None or attempt > action["attempt"]:
        raise ValueError("Invalid producer attempt for this scoped Actions run")
    # Explicit, out-of-band binding only: a failed shard retry may depend on
    # a successful planner from an earlier attempt of this same run.
    return {**identity, "action": {**action, "attempt": attempt}}


def read_plan(path, expected, *, identity, partitions, tracked, producer_attempt=None):
    if not valid_digest(expected):
        raise ValueError("Scoped execution requires its planner checksum")
    with outside_checkout(path).open("rb") as stream:
        data = stream.read(MAX_BYTES + 1)
    if len(data) > MAX_BYTES or digest(data) != expected:
        raise ValueError("Scoped plan size or checksum mismatch")
    plan = json.loads(data)
    if encoded(plan) != data:
        raise ValueError("Scoped plan is not canonical")
    validate_plan(plan, producer_identity(identity, producer_attempt), partitions, tracked)
    return plan


@dataclass
class PrepareScopedPlan:
    partitioner: object
    identity: dict
    result: dict | None = None

    @pytest.hookimpl(trylast=True)
    def pytest_collection_finish(self, session):
        if not session.testsfailed:
            self.result = build_plan(self.identity, session.items, self.partitioner.allocation)


class ScopedPartition:
    def __init__(self, plan, index):
        self.partition_counts = [len(shard["nodes"]) for shard in plan["shards"]]
        self.shard = plan["shards"][index]
        self.modules = list(dict.fromkeys(map(module_path, self.shard["nodes"])))
        self.checked = False
        self.started = None
        if not self.modules:
            raise ValueError("Cannot execute an empty scoped partition")

    @pytest.hookimpl(wrapper=True, tryfirst=True)
    def pytest_collection(self):
        self.started = perf_counter()
        return (yield)

    @pytest.hookimpl(tryfirst=True)
    def pytest_runtestloop(self, session):
        # Called after discovery and after every collection hook, even for
        # --collect-only. Do not execute a single case on any mismatch.
        if (session.testsfailed or [item.nodeid for item in session.items] != self.shard["nodes"]
                or collection_digest(session.items) != self.shard["collection"]):
            raise ValueError("Scoped collection differs from the authoritative audit")
        self.checked = True
        print(f"Verified scoped collection: {len(session.items)} cases in {len(self.modules)} modules; "
              f"collection_seconds={perf_counter() - self.started:.6f}")
