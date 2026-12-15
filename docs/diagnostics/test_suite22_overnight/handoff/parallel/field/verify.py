"""Reconcile local, pinned field reports against all selected IDs and three phases."""

import gzip
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
LOCK = "4602ae214a9ad7a72dc975767e064e9a8034f8b5b28780cb7a843ca9bed38b4f"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def read(name):
    return json.loads((HERE / (name + ".json")).read_bytes())


def execution(group, pin, item):
    name = group + "/" + item["label"]
    result = read(name)
    summary = result["pytest"]
    assert pin["local_checkout"] == result["sha"] and pin["tree"] == result["tree"]
    assert result["lock"] == LOCK and result["python"] == summary["python"] == "3.11.16"
    assert result["returncode"] == summary["exit_code"] == 0
    assert summary["ci"]["run_id"] is None
    assert summary["selected_cases"] == summary["cases_with_teardown_report"] == item["cases"]
    assert result["wall_s"] == item["wall_s"]
    assert result["user_s"] + result["sys_s"] == item["cpu_s"]
    assert result["peak_kib"] == item["rss_kib"]
    assert summary["test_process_wall_seconds"] == item["pytest_s"]
    raw = gzip.decompress((HERE / (name + ".jsonl.gz")).read_bytes())
    assert digest(raw) == result["events_sha256"]
    return list(map(json.loads, raw.splitlines()))


def check_events(events, count):
    selected, *records = events
    nodes = selected["node_ids"]
    assert selected["kind"] == "selection" and len(set(nodes)) == len(nodes) == count
    assert all(row["kind"] in {"phase", "fixture_setup"} for row in records)
    actual = [
        (row["node_id"], row["phase"], row["outcome"], row["xfail"])
        for row in records if row["kind"] == "phase"
    ]
    expected = [(node, phase, "passed", False) for node in nodes for phase in ("setup", "call", "teardown")]
    assert actual == expected
    return nodes


def series(group, count):
    pin = read(group + "/pins")
    report = read(group + "/series")
    assert pin["local_checkout"] == report["sha"] and pin["tree"] == report["tree"]
    ids = []
    for item in report["items"]:
        ids.extend(check_events(execution(group, pin, item), item["cases"]))
    assert len(set(ids)) == len(ids) == report["total"] == count
    assert digest(json.dumps(ids, separators=(",", ":")).encode()) == report["ordered_ids_sha256"]
    return ids


def verify_history(name):
    proof = read(name + "/pair-observed")
    assert proof["saved_v2_revisions"] == 22
    assert proof["rollover"]["closed_seasons"] == [0] and proof["continued"]["closed_seasons"] == []
    assert proof["continued"]["matches"] == proof["rollover"]["matches"] == 6
    assert proof["replay"]["steps"] == 8 and proof["replay"]["revisions"] == 9


def verify_reference(previous, earlier_ids):
    pin = read("reference/pins")
    assert pin["parent"] == previous["local_checkout"] and pin["parent_tree"] == previous["tree"]
    observations = read("reference/snapshot")["pulls"]
    for number, item in observations.items():
        key = "2207-b" if number == "2207" else number
        assert item["pin"] == pin["sources"][key]
    latest = series("reference", 454)
    assert set(earlier_ids) <= set(latest)
    verify_history("reference")
    left, right = read("reference/pair-observed")["ranking_chain"]
    assert left == right and left["republished_week6"] == left["week6"]
    assert len({left[name] for name in ("week5", "week6", "rollover")}) == 3


def main():
    if not __debug__:
        raise RuntimeError("Enable assertions before checking the pinned reports")
    first = read("check/pins")
    second = read("transfer/pins")
    assert read("../combined")["local_checkout"] == first["previous_local"]
    assert first["local_checkout"] == second["parent"]
    assert first["tree"] == second["parent_tree"]
    early = series("check", 35)
    following = series("transfer", 273)
    assert early == following[:len(early)]
    verify_history("transfer")
    verify_reference(second, following)
    print("Local field observations verified. Every new checkout still needs its own tests.")


if __name__ == "__main__":
    main()
