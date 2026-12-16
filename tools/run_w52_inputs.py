"""Run two complete modules. Credit only this invocation's observed W52 consumers."""

import json
import os
import stat
import sys
from pathlib import Path
from tempfile import gettempdir

from tools.pytest_telemetry import PytestTelemetry

MODULES = (
    "tests/api/test_native_long_run_cold_lineage.py",
    "tests/api/test_checkpoint_decode_cpu_reuse.py",
)
CHECKOUT = Path(__file__).resolve().parents[1]
ROSTER = Path(__file__).with_name("w52_inputs.json")
INPUTS = {
    "prepared_slots_w52": ("tests/api/conftest.py", "session"),
    "prepared_slots": ("tests/api/conftest.py", "session"),
    "_checkpoint_input": (MODULES[1], "module"),
    "raw_checkpoint": (MODULES[1], "function"),
    "_clean_memo": (MODULES[1], "function"),
}


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def validate_flags(slots, raw):
    require(type(slots) is bool and type(raw) is bool, "Expected Boolean W52 fixture flags")
    require(slots or not raw, "Invalid W52 fixture binding")


def read_roster():
    rows = json.loads(ROSTER.read_bytes())
    nodes = [node for node, _, _ in rows]
    modules = {node.split("::")[0] for node in nodes}
    require(len(nodes) == len(set(nodes)) and modules == set(MODULES), "Missing or duplicate W52 cases")
    for _, slots, raw in rows:
        validate_flags(slots, raw)
    return rows


def check_role(item):
    require(item.get_closest_marker("smoke") is not None, f"Missing smoke marker on {item.nodeid}")
    for marker in ("long_season", "pr_critical"):
        require(item.get_closest_marker(marker) is None, f"Review changed scope of {item.nodeid}")


def binding(item):
    fixtures = set(item.fixturenames)
    check_role(item)
    raw = "raw_checkpoint" in fixtures
    require(raw == ("_checkpoint_input" in fixtures), f"Unexpected checkpoint input for {item.nodeid}")
    return [item.nodeid, "prepared_slots" in fixtures, raw]


def validate_collection(items, expected):
    actual = [binding(item) for item in items]
    require(actual == expected, "Review the W52 case list or fixture bindings before accepting changes")


def check_environment():
    supplied = any(key.startswith("GLOBAL_SLOT_") for key in os.environ)
    require(not supplied and "BETA_ENGINE_NEW_RUN_SAVED_STORAGE" not in os.environ,
            "A default W52 run must prepare its own input")
    require(os.environ.keys().isdisjoint({"PYTEST_ADDOPTS", "PYTEST_PLUGINS", "PYTEST_DEBUG_TEMPROOT"}),
            "W52 cannot inherit pytest overrides")


def run_identity():
    keys = ("run_id", "run_attempt", "workflow", "job", "event_name", "sha")
    ci = {key: os.environ.get("GITHUB_" + key.upper()) for key in keys}
    return {"ci": ci, "pr_head_sha": os.environ.get("TEST_TELEMETRY_PR_HEAD")}


def check_summary(summary, expected, count):
    require(run_identity() == expected, "W52 execution identity changed during pytest")
    require({key: summary[key] for key in expected} == expected, "Unexpected W52 telemetry identity")
    require(summary["exit_code"] == 0, "Unsuccessful W52 telemetry summary")
    require(summary["selected_cases"] == summary["cases_with_teardown_report"] == count,
            "Incomplete W52 telemetry counts")
    totals = {phase + ":passed": count for phase in ("setup", "call", "teardown")}
    require(summary["phase_outcomes"] == totals, "Incomplete W52 telemetry phases")


class CheckInputs:
    def __init__(self, root):
        self.root = root

    def pytest_fixture_setup(self, fixturedef):
        if fixturedef.argname in INPUTS:
            check_environment()
            require_runner_root(self.root, os.environ)

    def pytest_collection_finish(self, session):
        check_environment()
        require(not session.config.getoption("runxfail"), "W52 cannot suppress xfail results")
        require_runner_root(self.root, os.environ)
        validate_collection(session.items, read_roster())


def fixture_record(event):
    source, name = event["fixture"].rsplit("::", 1)
    if name not in INPUTS:
        return None
    path, _, line = source.rpartition(":")
    require((path, event["scope"]) == INPUTS[name] and line.isdecimal(),
            "Unexpected W52 fixture provider or scope")
    return "fixture", name, event["owner_node_id"]


def read_record(event):
    kind = event["kind"]
    if kind == "selection":
        return "selection", event["node_ids"], None
    if kind == "fixture_setup":
        return fixture_record(event)
    require(kind == "phase", f"Unexpected W52 report {kind}")
    require(event["outcome"] == "passed" and event["xfail"] is False, "Incomplete W52 execution")
    return "phase", event["node_id"], event["phase"]


def case_records(node, raw, first):
    if node == first:
        yield "fixture", "_checkpoint_input", MODULES[1]
    if node.startswith(MODULES[1] + "::"):
        yield "fixture", "_clean_memo", node
    if raw:
        yield "fixture", "raw_checkpoint", node
    for phase in ("setup", "call", "teardown"):
        yield "phase", node, phase


def expected_records(roster):
    yield "selection", [row[0] for row in roster], None
    yield "fixture", "prepared_slots_w52", ""
    yield "fixture", "prepared_slots", ""
    first = next(node for node, _, raw in roster if raw)
    for node, _, raw in roster:
        yield from case_records(node, raw, first)


def verify_run(events, roster):
    """Require every producer before its consumer, including per-test memo cleanup."""
    observed = filter(None, map(read_record, events))
    require(list(observed) == list(expected_records(roster)), "Incomplete or out-of-order W52 evidence")


def run(output):
    # A previous run or an externally supplied database cannot cover this check.
    if not __debug__:
        raise RuntimeError("W52 requires Python assertions")
    check_environment()
    require_runner_root(output.parent, os.environ)
    output.mkdir(mode=0o700)
    identity = run_identity()
    roster = read_roster()
    telemetry = PytestTelemetry(output, partition=0, partitions=1, audit=False)
    result = telemetry.run(
        ["-o", "addopts=", "-vv", "--maxfail=1", "--durations=10", *MODULES],
        plugins=[CheckInputs(output.parent)],
    )
    if result:
        return int(result)
    check_environment()
    require_runner_root(output.parent, os.environ)
    check_summary(json.loads((output / "summary.json").read_bytes()), identity, len(roster))
    with (output / "events.jsonl").open(encoding="utf-8") as stream:
        verify_run(map(json.loads, stream), roster)
    return 0


def require_runner_root(root, environment):
    # Compare the declared settings with the real working directory. Neither
    # environment value nor the temporary-directory cache chooses the destination.
    require(environment.get("RUNNER_TEMP") == str(root), "W52 requires the runner temporary directory")
    require(environment.get("TMPDIR") == str(root), "W52 requires an explicit runner TMPDIR")
    require(gettempdir() == str(root), "W52 temporary directory cache differs from the runner")
    require(not root.is_relative_to(CHECKOUT), "W52 runner temporary directory overlaps the checkout")
    require(not CHECKOUT.is_relative_to(root), "W52 runner temporary directory contains the checkout")


def require_private_parent(info):
    require(not info.st_mode & (stat.S_IWOTH | stat.S_IWGRP), "W52 rejects group or publicly writable directories")
    require(info.st_uid == os.geteuid(), "W52 requires a directory owned by the runner")


def output_directory():
    root = Path.cwd()
    if os.name == "posix":
        require_private_parent(root.stat())
    require_runner_root(root, os.environ)
    return root / "w52-evidence"


def main():
    require(len(sys.argv) == 1, "The W52 launcher takes no path arguments")
    output = output_directory()
    # Resolve relative test IDs and telemetry from the same checked-out repository.
    os.chdir(CHECKOUT)
    return run(output)


if __name__ == "__main__":
    sys.exit(main())
