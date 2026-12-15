"""Check the stored observations locally. This does not execute or satisfy the W52 gate."""

import gzip
import hashlib
import json
from pathlib import Path

from tools import run_w52_inputs as gate

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads((ROOT / (path + ".json")).read_bytes())


def digest(data):
    return hashlib.sha256(data).hexdigest()


def check_workflow(prefix, count):
    proof = read(prefix + "triggers")
    assert len(set(proof["paths"])) == len(proof["paths"]) == count
    assert len(proof["events"]) == 10
    assert sum(row["already_readers"] for row in proof["events"]) == 4
    archived = (ROOT / (prefix + "workflow.txt")).read_bytes()
    assert digest(archived) == proof["file_sha256"]
    if prefix == "latest/":
        assert Path(proof["workflow"]).read_bytes() == archived
    return proof["file_sha256"]


def check_events(stage, prefix, count):
    result = read(prefix + "real46")
    events = gzip.decompress((ROOT / (prefix + "events.jsonl.gz")).read_bytes())
    assert result["clean"] and result["exit_code"] == 0
    assert result["pin"] == read("retention")["pins"][stage]
    assert result["tree"] == read("retention")["stages"][stage]["tree"]
    assert digest(events) == result["events_sha256"]
    assert result["workflow_sha256"] == check_workflow(prefix, count)
    nodes = gate.read_roster()
    gate.verify_run(map(json.loads, events.splitlines()), nodes)
    assert len(nodes) == result["pytest"]["selected_cases"] == 46
    return [node for node, _, raw in nodes if raw]


def check_falsifications(stage):
    raw = gzip.decompress((ROOT / stage / "faults.json.gz").read_bytes())
    faults = json.loads(raw)
    assert faults["events_sha256"] == read("real46")["events_sha256"]
    assert faults["before"] == read("retention")["pins"]["gate"]
    assert faults["after"] == read("retention")["pins"][stage]
    original, *changes = faults["rows"]
    assert original == {"mutation": "untouched", "before": "accepted", "after": "accepted"}
    assert len(changes) == len({row["mutation"] for row in changes}) == faults["changes"] == 583
    assert sum(row["before"] != "accepted" for row in changes) == faults["rejected_before"] == 328
    assert sum(row["after"] != "accepted" for row in changes) == faults["rejected_after"] == 583
    if stage == "latest":
        assert faults["new_reader"] == digest(Path(gate.__file__).read_bytes())


def check_originals(raw_nodes):
    initial = read("seed2-scope")
    broad = read("before-gate94")
    original = [word for word in broad["command"] if word.startswith("tests/")]
    assert initial["candidate"] == broad["checkout"]
    assert broad["exit_code"] == 0 and broad["unchanged"] and not broad["outstanding"]
    assert len(set(original)) == len(original) == broad["passed"] == initial["cases_default_w52"] == 94
    assert set(raw_nodes) <= set(original)
    reverse, forward = read("both-orders")
    assert reverse["ids"][::-1] == forward["ids"] == raw_nodes
    for row in (forward, reverse):
        assert row["summary"]["status"] == 0
        assert row["seed"] == row["summary"]["final_sha256"] == read("identical")["seed_sha256"]
        assert row["fixture"]["sha256"] == "28e1a1160e63989465bf25b2ec1172a16a8a9cb6ca645f59921b4209752f97c1"


def check_deltas():
    observations = json.loads(gzip.decompress((ROOT / "historical-paths.json.gz").read_bytes()))
    assert len(observations["obs"]) == 118
    for key, record in read("impact")["change"].items():
        members = [event for event in observations["obs"] if key in event["hits"]]
        before = {e["sha"] for e in members if e["hits"][key]["before"]}
        after = {e["sha"] for e in members if e["hits"][key]["after"]}
        assert before <= after
        assert (len(before), len(after)) == (record["before"], record["after"])
        assert sorted(e["pr"] for e in members if e["sha"] in after - before) == record["added"]


def main():
    if not __debug__:
        raise RuntimeError("Python assertions must be enabled")
    first = check_events("gate", "", 13)
    check_workflow("ordered/", 14)
    current = check_events("latest", "latest/", 30)
    assert first == current
    check_falsifications("ordered")
    check_falsifications("latest")
    check_originals(current)
    check_deltas()
    print("Checked the retained local observations. New checkouts require fresh execution.")


if __name__ == "__main__":
    main()
