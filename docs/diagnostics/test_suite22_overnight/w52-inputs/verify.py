"""Check the stored observations locally. This does not execute or satisfy the W52 gate."""

import gzip
import hashlib
import json
from pathlib import Path

from tools import run_w52_inputs as gate

ROOT = Path(__file__).resolve().parent


def read(path):
    return json.loads((ROOT / (path + ".json")).read_bytes())


def check_events():
    result = read("real46")
    events = gzip.decompress((ROOT / "events.jsonl.gz").read_bytes())
    assert result["clean"] and result["exit_code"] == 0
    assert result["pin"] == read("retention")["pins"]["gate"]
    assert hashlib.sha256(events).hexdigest() == result["events_sha256"]
    proof = read("triggers")
    assert result["workflow_sha256"] == proof["file_sha256"]
    assert hashlib.sha256(Path(proof["workflow"]).read_bytes()).hexdigest() == proof["file_sha256"]
    nodes = gate.read_roster()
    gate.verify_run(map(json.loads, events.splitlines()), nodes)
    assert len(nodes) == result["pytest"]["selected_cases"] == 46
    return [node for node, _, raw in nodes if raw]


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
    check_originals(check_events())
    check_deltas()
    print("Checked the retained local observations. New checkouts require fresh execution.")


if __name__ == "__main__":
    main()
