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
    if prefix == "bound/":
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
    if stage == "bound":
        assert faults["new_reader"] == digest(Path(gate.__file__).read_bytes())
        assert faults["new_reader"] == read("shared-gate-65202fdc")["source_sha256"]["tools/run_w52_inputs.py"]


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


def impacted(members, key, phase):
    return {event["sha"] for event in members if event["hits"][key][phase]}


def added_numbers(members, added):
    return sorted(event["pr"] for event in members if event["sha"] in added)


def check_deltas():
    observations = json.loads(gzip.decompress((ROOT / "historical-paths.json.gz").read_bytes()))
    assert len(observations["obs"]) == 118
    for key, record in read("impact")["change"].items():
        members = [event for event in observations["obs"] if key in event["hits"]]
        before = impacted(members, key, "before")
        after = impacted(members, key, "after")
        assert before <= after
        assert (len(before), len(after)) == (record["before"], record["after"])
        assert added_numbers(members, after - before) == record["added"]


def stored_digest(value):
    return digest(json.dumps(value, separators=(",", ":"), ensure_ascii=True).encode())


def verify_collection(stage):
    record = read("retention")["stages"][stage]
    folder = "quality" if stage == "base" else stage
    raw = gzip.decompress((ROOT / folder / (stage + ".json.gz")).read_bytes())
    rows = json.loads(raw)
    ids = [row[0] for row in rows]
    critical = [node for node, _, marks in rows if "pr_critical" in marks]
    assert len(set(ids)) == len(rows) == record["default"]
    assert len(set(critical)) == len(critical) == record["critical"]
    assert digest(raw) == stored_digest(rows) == record["all_bindings_sha256"]
    assert stored_digest(ids) == record["default_ordered_sha256"]
    assert stored_digest(critical) == record["critical_ordered_sha256"]
    return {node: (fixtures, marks) for node, fixtures, marks in rows}


def check_additions(before, after, stage):
    additions = [[node, *fields] for node, fields in after.items() if node not in before]
    assert len(additions) == read("retention")["stages"][stage]["added"]
    assert additions == read(stage + "/additions")
    assert all("pr_critical" in marks for _, _, marks in additions)


def check_fixture_changes(before, after):
    changed = [
        {"id": node, "before": fields[0], "after": after[node][0]}
        for node, fields in before.items()
        if fields[0] != after[node][0]
    ]
    assert len(changed) == 23 and changed == read("retention")["changed_fixtures"]
    assert all("_checkpoint_input" in row["after"] for row in changed)


def check_retention(stage):
    before = verify_collection("base")
    after = verify_collection(stage)
    assert [node for node in after if node in before] == list(before)
    assert all(after[node][1] == fields[1] for node, fields in before.items())
    check_additions(before, after, stage)
    check_fixture_changes(before, after)


def main():
    if not __debug__:
        raise RuntimeError("Python assertions must be enabled")
    current = check_events("gate", "", 13)
    check_workflow("ordered/", 14)
    check_falsifications("ordered")
    for stage in ("latest", "review", "quality", "sealed", "bound"):
        assert current == check_events(stage, stage + "/", 30)
        check_falsifications(stage)
    for stage in ("quality", "sealed", "bound"):
        check_retention(stage)
    check_originals(current)
    check_deltas()
    print("Checked the retained local observations. New checkouts require fresh execution.")


if __name__ == "__main__":
    main()
