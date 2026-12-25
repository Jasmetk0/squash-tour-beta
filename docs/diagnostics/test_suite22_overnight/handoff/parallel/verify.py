"""Verify retained local storage observations, including the failed startup."""

import gzip
import json
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
BROKEN = "tests/experiment_gen2/test_phase8_catalog.py::test_real_save_restart_from_independent_local_transport"


def load(name):
    return json.loads((HERE / (name + ".json")).read_bytes())


def check_matrix_coverage(rows):
    assert {r["pr_head"] for r in rows} == {p["head"] for p in load("paths")["prs"]}
    measured = [r for r in rows if r["backend"] == "success"]
    assert len(rows) == 23
    assert len(measured) == 22
    assert sum(r["selected"] for r in measured) == 118269
    for row in measured:
        assert len(row["artifacts"]) == 2
        assert sum(row["outcomes"].values()) == row["selected"]


def check_module_results(modules):
    hits = [(k, v) for m in modules for k, v in m["critical_results"].items()]
    assert len(modules) == 32
    assert len(hits) == 278
    assert len({k for k, _ in hits}) == 258
    assert {v for _, v in hits} == {"passed"}


def check_critical():
    rows = load("critical")["records"]
    check_matrix_coverage(rows)
    check_module_results([module for row in rows for module in row["test_modules"]])


def check_negative():
    data = load("local/cli-negative")
    assert data["before"] == load("combined")["local_checkout"]
    assert sha256((HERE / "local/cli-failure.patch").read_bytes()).hexdigest() == data["patch_sha256"]
    probes = data["observations"]
    assert len(probes) == 22
    assert sum(p["before"] != p["expected_accepted"] for p in probes) == 16
    assert all(p["after"] == p["expected_accepted"] for p in probes)
    return data


def read_events(label, run):
    raw = gzip.decompress((HERE / "local" / (label + ".jsonl.gz")).read_bytes())
    assert sha256(raw).hexdigest() == run["events_sha256"]
    return list(map(json.loads, raw.splitlines()))


def check_run(label, run, pin, nodes):
    events = read_events(label, run)
    assert [r["node_ids"] for r in events if r["kind"] == "selection"] == [nodes]
    assert run["clean"] and run["local_checkout"] == pin
    assert run["summary"]["selected_cases"] == len(nodes)
    assert run["status"] == run["summary"]["exit_code"] == int(label == "full")
    check_phases(events, nodes, label == "full")


def check_phases(events, nodes, expect_failure):
    actual = [
        (r["node_id"], r["phase"], r["outcome"], r["xfail"])
        for r in events if r["kind"] == "phase"
    ]
    assert actual == expected_phases(nodes, expect_failure)


def expected_phases(nodes, expect_failure):
    failed = {(BROKEN, "call")} if expect_failure else set()
    return [
        (node, phase, "failed" if (node, phase) in failed else "passed", False)
        for node in nodes for phase in ("setup", "call", "teardown")
    ]


def check_attempts(attempts, proof, nodes):
    assert attempts["first"]["status"] == 1
    assert "summary" not in attempts["first"]
    assert attempts["full"]["argv"] == attempts["repeat"]["argv"]
    assert len({r["lock"] for r in attempts.values()}) == 1
    for key in ("full", "repeat"):
        check_run(key, attempts[key], proof["before"], nodes)
    subset = [n for n in nodes if n.split("::")[0] == proof["path"]]
    assert len(subset) == 2
    check_run("guard", attempts["guard"], proof["after"], subset)


def main():
    if not __debug__:
        raise RuntimeError("Enable Python assertions")
    check_critical()
    proof = check_negative()
    nodes = load("roster")
    assert len(nodes) == len(set(nodes)) == 126 and BROKEN in nodes
    check_attempts(load("local/attempts"), proof, nodes)
    print("Parallel PR supplement, 126 original cases twice and two guarded CLI cases verified.")


if __name__ == "__main__":
    main()
