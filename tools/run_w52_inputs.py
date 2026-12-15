"""Run two complete modules. Credit only this invocation's observed W52 consumers."""

import json
import os
import sys
from collections import Counter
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
}


def read_roster():
    rows = json.loads(ROSTER.read_bytes())
    nodes = [node for node, _, _ in rows]
    if len(nodes) != len(set(nodes)) or {node.split("::")[0] for node in nodes} != set(MODULES):
        raise ValueError("Missing or duplicate W52 cases")
    for _, slots, raw in rows:
        if type(slots) is not bool or type(raw) is not bool or (raw and not slots):
            raise ValueError("Invalid W52 fixture binding")
    return rows


def validate_collection(items, expected):
    actual = []
    for item in items:
        fixtures = set(item.fixturenames)
        if ("raw_checkpoint" in fixtures) != ("_checkpoint_input" in fixtures):
            raise ValueError(f"Unexpected checkpoint input for {item.nodeid}")
        actual.append([item.nodeid, "prepared_slots" in fixtures, "raw_checkpoint" in fixtures])
    if actual != expected:
        raise ValueError("Review the W52 case list or fixture bindings before accepting changes")


class CheckInputs:
    @staticmethod
    def pytest_collection_finish(session):
        validate_collection(session.items, read_roster())


def expected_setups(roster):
    expected = [("prepared_slots_w52", ""), ("prepared_slots", ""), ("_checkpoint_input", MODULES[1])]
    expected.extend(("raw_checkpoint", node) for node, _, raw in roster if raw)
    return Counter(expected)


def record_setup(setups, event):
    source, name = event["fixture"].rsplit("::", 1)
    if name not in INPUTS:
        return
    path, _, line = source.rpartition(":")
    if (path, event["scope"]) != INPUTS[name] or not line.isdecimal():
        raise ValueError("Unexpected W52 fixture provider or scope")
    setups[name, event["owner_node_id"]] += 1


def verify_run(events, roster):
    """Do not accept another selection, a skipped phase or an unobserved fixture."""
    selections = []
    setups = Counter()
    phases = []
    for event in events:
        kind = event["kind"]
        if kind == "selection":
            selections.append(event["node_ids"])
        elif kind == "phase":
            phases.append((event["node_id"], event["phase"], event["outcome"], event["xfail"] is False))
        elif kind == "fixture_setup":
            record_setup(setups, event)
        else:
            raise ValueError(f"Unexpected W52 report {kind}")
    nodes = [row[0] for row in roster]
    if selections != [nodes] or setups != expected_setups(roster):
        raise ValueError("Incomplete W52 selection or setup evidence")
    expected = [(node, part, "passed", True) for node in nodes for part in ("setup", "call", "teardown")]
    if phases != expected:
        raise ValueError("Incomplete W52 execution")


def run(output):
    # A previous run or an externally supplied database cannot cover this check.
    if any(key.startswith("GLOBAL_SLOT_") for key in os.environ):
        raise ValueError("A default W52 run must prepare its own input")
    output.mkdir()
    telemetry = PytestTelemetry(output, partition=0, partitions=1, audit=False)
    result = telemetry.run(
        ["-o", "addopts=", "-vv", "--maxfail=1", "--durations=10", *MODULES],
        plugins=[CheckInputs()],
    )
    if result:
        return int(result)
    with (output / "events.jsonl").open(encoding="utf-8") as stream:
        verify_run(map(json.loads, stream), read_roster())
    return 0


if __name__ == "__main__":
    sys.exit(run(Path(sys.argv[1])))
