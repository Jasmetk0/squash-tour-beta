"""Run two complete modules. Credit only this invocation's observed W52 consumers."""

import json
import os
import sys
from pathlib import Path

from tools.pytest_telemetry import PytestTelemetry

MODULES = (
    "tests/api/test_native_long_run_cold_lineage.py",
    "tests/api/test_checkpoint_decode_cpu_reuse.py",
)
ROSTER = Path(__file__).with_name("w52_inputs.json")
INPUTS = {
    "prepared_slots_w52": ("tests/api/conftest.py", "session"),
    "prepared_slots": ("tests/api/conftest.py", "session"),
    "_checkpoint_input": (MODULES[1], "module"),
    "raw_checkpoint": (MODULES[1], "function"),
    "_clean_memo": (MODULES[1], "function"),
}


def validate_flags(slots, raw):
    if type(slots) is not bool or type(raw) is not bool:
        raise ValueError("Expected Boolean W52 fixture flags")
    if raw and not slots:
        raise ValueError("Invalid W52 fixture binding")


def read_roster():
    rows = json.loads(ROSTER.read_bytes())
    nodes = [node for node, _, _ in rows]
    if len(nodes) != len(set(nodes)) or {node.split("::")[0] for node in nodes} != set(MODULES):
        raise ValueError("Missing or duplicate W52 cases")
    for _, slots, raw in rows:
        validate_flags(slots, raw)
    return rows


def check_role(item):
    if item.get_closest_marker("smoke") is None:
        raise ValueError(f"Missing smoke marker on {item.nodeid}")
    for marker in ("long_season", "pr_critical"):
        if item.get_closest_marker(marker) is not None:
            raise ValueError(f"Review changed scope of {item.nodeid}")


def validate_collection(items, expected):
    actual = []
    for item in items:
        fixtures = set(item.fixturenames)
        check_role(item)
        if ("raw_checkpoint" in fixtures) != ("_checkpoint_input" in fixtures):
            raise ValueError(f"Unexpected checkpoint input for {item.nodeid}")
        actual.append([item.nodeid, "prepared_slots" in fixtures, "raw_checkpoint" in fixtures])
    if actual != expected:
        raise ValueError("Review the W52 case list or fixture bindings before accepting changes")


def check_environment():
    if "BETA_ENGINE_NEW_RUN_SAVED_STORAGE" in os.environ or any(key.startswith("GLOBAL_SLOT_") for key in os.environ):
        raise ValueError("A default W52 run must prepare its own input")
    if any(key in os.environ for key in ("PYTEST_ADDOPTS", "PYTEST_PLUGINS")):
        raise ValueError("W52 cannot inherit pytest overrides")


class CheckInputs:
    @staticmethod
    def pytest_fixture_setup(fixturedef):
        if fixturedef.argname in INPUTS:
            check_environment()

    @staticmethod
    def pytest_collection_finish(session):
        check_environment()
        if session.config.getoption("runxfail"):
            raise ValueError("W52 cannot suppress xfail results")
        validate_collection(session.items, read_roster())


def fixture_record(event):
    source, name = event["fixture"].rsplit("::", 1)
    if name not in INPUTS:
        return None
    path, _, line = source.rpartition(":")
    if (path, event["scope"]) != INPUTS[name] or not line.isdecimal():
        raise ValueError("Unexpected W52 fixture provider or scope")
    return "fixture", name, event["owner_node_id"]


def read_record(event):
    kind = event["kind"]
    if kind == "selection":
        return "selection", event["node_ids"]
    if kind == "fixture_setup":
        return fixture_record(event)
    if kind != "phase":
        raise ValueError(f"Unexpected W52 report {kind}")
    if event["outcome"] != "passed" or event["xfail"] is not False:
        raise ValueError("Incomplete W52 execution")
    return "phase", event["node_id"], event["phase"]


def expected_records(roster):
    yield "selection", [row[0] for row in roster]
    yield "fixture", "prepared_slots_w52", ""
    yield "fixture", "prepared_slots", ""
    first = next(node for node, _, raw in roster if raw)
    for node, _, raw in roster:
        if node == first:
            yield "fixture", "_checkpoint_input", MODULES[1]
        if node.startswith(MODULES[1] + "::"):
            yield "fixture", "_clean_memo", node
        if raw:
            yield "fixture", "raw_checkpoint", node
        for phase in ("setup", "call", "teardown"):
            yield "phase", node, phase


def verify_run(events, roster):
    """Require every producer before its consumer, including per-test memo cleanup."""
    observed = filter(None, map(read_record, events))
    if list(observed) != list(expected_records(roster)):
        raise ValueError("Incomplete or out-of-order W52 evidence")


def run(output):
    # A previous run or an externally supplied database cannot cover this check.
    if not __debug__:
        raise RuntimeError("W52 requires Python assertions")
    check_environment()
    output.mkdir()
    telemetry = PytestTelemetry(output, partition=0, partitions=1, audit=False)
    result = telemetry.run(
        ["-o", "addopts=", "-vv", "--maxfail=1", "--durations=10", *MODULES],
        plugins=[CheckInputs()],
    )
    if result:
        return int(result)
    check_environment()
    with (output / "events.jsonl").open(encoding="utf-8") as stream:
        verify_run(map(json.loads, stream), read_roster())
    return 0


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[1])))
