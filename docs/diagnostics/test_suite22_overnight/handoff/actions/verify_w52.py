"""Reconcile the archived W52 jobs against their own source pins, phases and roster."""

import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
RUNS = (
    (49492558196, 53, 49492469641, 49492469705),
    (49498059473, 59, 49497988556, 49497988524),
    (49504715066, 86, 49504639395, 49504639558),
)


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(path):
    return json.loads((HERE / (path + ".json")).read_bytes())


def check_events(prefix, proof):
    roster = (HERE / "w52-roster.json").read_bytes()
    assert digest(roster) == proof["roster_sha256"]
    nodes = [node for node, slots, raw in json.loads(roster)]
    data = gzip.decompress((HERE / (prefix + "events.jsonl.gz")).read_bytes())
    assert digest(data) == proof["events_sha256"]
    selection, *events = map(json.loads, data.splitlines())
    assert len(set(nodes)) == len(nodes) == 46
    assert selection == {"kind": "selection", "node_ids": nodes}
    assert all(row["kind"] in {"phase", "fixture_setup"} for row in events)
    phases = [(row["node_id"], row["phase"], row["outcome"], row["xfail"])
              for row in events if row["kind"] == "phase"]
    assert phases == [(node, phase, "passed", False) for node in nodes for phase in ("setup", "call", "teardown")]


def check_identity(prefix, proof, run):
    raw = (HERE / (prefix + "summary.json")).read_bytes()
    assert digest(raw) == proof["summary_sha256"]
    summary = json.loads(raw)
    assert summary["ci"] == {
        "run_id": str(run["id"]), "run_attempt": "1", "workflow": run["name"],
        "job": "consumers", "event_name": "workflow_dispatch", "sha": run["head"],
    }
    assert summary["pr_head_sha"] == run["head"]
    assert summary["exit_code"] == 0
    assert summary["selected_cases"] == summary["cases_with_teardown_report"] == 46
    assert summary["phase_outcomes"] == {"setup:passed": 46, "call:passed": 46, "teardown:passed": 46}


def manual(run_id, cases):
    prefix = f"w52-{run_id}/"
    proof = read(prefix + "proof")
    record = read(prefix + "record")
    run = record["run"]
    assert proof["run"] == run["id"] == run_id and run["attempt"] == 1
    assert proof["head"] == run["head"] and proof["qa"] == cases
    assert proof["archive"] == record["archive"]
    assert proof["archive"]["name"] == f"w52-input-{run_id}-1"
    job, = run["jobs"]
    assert job["id"] == proof["job"] and job["status"] == run["status"] == "success"
    text = "\n".join(record["log_checks"])
    assert f"{cases} passed in {proof['qa_s']:.2f}s" in text
    assert f"46 passed, {proof['warnings']} warnings in {proof['pytest_s']:.2f}s" in text
    check_identity(prefix, proof, run)
    check_events(prefix, proof)
    return proof["head"]


def platforms(head, run_id, count, cases):
    report = read(f"hosted-{run_id}")
    run = report["run"]
    assert head == report["head_sha"] == run["head"]
    assert run_id == run["id"] and run["status"] == "success"
    jobs = {row["id"]: row["status"] for row in run["jobs"]}
    assert len(jobs) == len(report["proofs"]) == count
    for row in report["proofs"]:
        assert jobs.pop(row["job"]) == "success"
        assert row["checkout_mentions"] and [entry[0] for entry in row["passed"]] == cases
        assert all(entry[1:3] == [0, 0] for entry in row["passed"])
    return report["merge_commit_sha"]


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions to check these archived observations")
    for run_id, cases, internal, hybrid in RUNS:
        head = manual(run_id, cases)
        checkout = platforms(head, internal, 1, [11, 24])
        assert checkout != head and platforms(head, hybrid, 3, [13, 1, 4]) == checkout
        print(run_id, head, checkout)


if __name__ == "__main__":
    main()
