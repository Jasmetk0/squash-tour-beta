"""Verify the two closure layouts and audit rejection of inconsistent evidence."""

from __future__ import annotations

import argparse
import json
import math
from collections import Counter
from copy import deepcopy
from itertools import product
from operator import setitem
from pathlib import Path

from closure import NODES

from scripts.profile_native_week_ab import digest, file_sha, require, write

TARGETS = {"pair": list(NODES.values()), **{w: [node] for w, node in NODES.items()}}
FIXED_KEYS = (
    "tables",
    "history",
    "development",
    "receipts",
    "matches",
    "restores",
    "sports",
    "saved_kinds",
    "rejected_exhibition_link_faults",
)
PHASES = ("setup", "call", "teardown")


def load(path):
    require(not path.is_symlink() and path.is_file(), "Expected an ordinary file")
    return json.loads(path.read_text(encoding="utf-8"))


def read_layout(path):
    report = load(path / "result.json")
    summary = load(path / "summary.json")
    records = path / "events.jsonl"
    require(records.is_file() and not records.is_symlink(), "Missing telemetry")
    events = list(map(json.loads, records.read_text(encoding="utf-8").splitlines()))
    report["telemetry"] = {
        "events": events,
        "events_sha256": file_sha(records),
        "summary_sha256": file_sha(path / "summary.json"),
        "started_at": summary["started_at"],
        "collection_seconds": summary["collection_seconds"],
        "test_process_wall_seconds": summary["test_process_wall_seconds"],
        "phase_seconds": summary["phase_seconds"],
        "phase_outcomes": summary["phase_outcomes"],
        "pytest": summary["pytest"],
        "python": summary["python"],
    }
    require(summary["exit_code"] == 0, "Failed telemetry session")
    require(
        summary["selected_cases"]
        == summary["cases_with_teardown_report"]
        == len(report["nodes"]),
        "Missing teardown or selection",
    )
    return report


def read(directory, mode):
    return {layout: read_layout(directory / f"{mode}-{layout}") for layout in TARGETS}


def verify_events(run, expected):
    events = run["telemetry"]["events"]
    require(events[0] == {"kind": "selection", "node_ids": expected}, "Wrong selection")
    phases = [e for e in events if e["kind"] == "phase"]
    fixtures = [e for e in events if e["kind"] == "fixture_setup"]
    require(len(events) == 1 + len(phases) + len(fixtures), "Unexpected event")
    ordered = [(row["node_id"], row["phase"]) for row in phases]
    require(ordered == list(product(expected, PHASES)), "Wrong pytest phase sequence")
    verify_durations(run, phases)


def verify_durations(run, phases):
    by_node, elapsed = Counter(), Counter()
    for row in phases:
        require(
            row["outcome"] == "passed" and row["xfail"] is False, "Unsuccessful phase"
        )
        require(
            math.isfinite(row["seconds"]) and row["seconds"] >= 0, "Invalid duration"
        )
        by_node[row["node_id"]] += row["seconds"]
        elapsed[row["phase"]] += row["seconds"]
    require(run["node_seconds"] == dict(by_node), "Changed node timing")
    require(
        run["telemetry"]["phase_seconds"] == run["phases"] == dict(elapsed),
        "Changed phase timing",
    )


def verify_identity(layout, run, meta, fixed):
    expected = TARGETS[layout]
    require(run["passed"] and run["pytest_exit"] == 0, "Incomplete process")
    require(
        run["process_through_pytest"]["wall_s"] >= run["wall_s"],
        "Invalid process clock",
    )
    require(run["layout"] == layout and run["fixed_ids"] == fixed, "Wrong layout")
    require(run["metadata"] == meta, "Changed environment")
    require(
        run["nodes"] == list(run["states"]) == list(run["node_seconds"]) == expected,
        "Incomplete collection or different execution order",
    )
    require(
        run["telemetry"]["phase_outcomes"]
        == run["outcomes"]
        == {f"{stage}:passed": len(expected) for stage in PHASES},
        "Incomplete phases",
    )
    require(
        list(run["generated_ids"]) == (expected if fixed else []),
        "Changed identifier protocol",
    )
    verify_events(run, expected)


def timing(run):
    result = {}
    amounts = {
        "wall_s": lambda r: r["wall_s"],
        "cpu_s": lambda r: r["cpu_s"],
        "process_through_pytest_wall_s": lambda r: r["process_through_pytest"][
            "wall_s"
        ],
        "process_through_pytest_cpu_s": lambda r: r["process_through_pytest"]["cpu_s"],
        "child_cpu_s": lambda r: r["process_through_pytest"]["exited_child_cpu_s"],
        "phase_seconds": lambda r: sum(r["phases"].values()),
        "collection_s": lambda r: r["telemetry"]["collection_seconds"],
        "invocation_overhead_s": lambda r: r["wall_s"] - sum(r["phases"].values()),
        "read_bytes": lambda r: r["io"]["read_bytes"],
        "write_bytes": lambda r: r["io"]["write_bytes"],
    }
    for key, amount in amounts.items():
        one = amount(run["pair"])
        two = sum(amount(run[w]) for w in NODES)
        result[key] = {
            "together": one,
            "separate_sum": two,
            "extra_if_separate": two - one,
        }
    result["peak_kib"] = {layout: r["VmHWM"] for layout, r in run.items()}
    return result


def comparable_facts(state):
    return {
        "rows": {k: v["count"] for k, v in state["tables"].items()},
        "saved_kinds": state["saved_kinds"],
        "link_errors": state["rejected_exhibition_link_faults"],
        "commands": [r["command"] for r in state["receipts"]],
        "restore_sequences": [
            (r["selected_sequence"], r["restored_sequence"]) for r in state["restores"]
        ],
        "history": [(r["sequence"], r["kind"]) for r in state["history"]],
    }


def state_fingerprint(state):
    return digest({k: state[k] for k in FIXED_KEYS})


def compare_width(run, width, fixed):
    node = NODES[width]
    a = run["pair"]["states"][node]
    b = run[width]["states"][node]
    require(comparable_facts(a) == comparable_facts(b), "Different operation sequence")
    require(a["sports"] == b["sports"], "Sporting outcomes differ")
    differences = [k for k in FIXED_KEYS if a[k] != b[k]]
    if fixed:
        require(
            run["pair"]["generated_ids"][node] == run[width]["generated_ids"][node] > 0,
            "Technical ID sequence differs",
        )
        require(not differences, "Fixed-identity mismatch")
    return {
        "node": node,
        "pair_phase_s": run["pair"]["node_seconds"][node],
        "singleton_phase_s": run[width]["node_seconds"][node],
        "differences": differences,
        "sports_sha256": digest(a["sports"]),
        "identities": {
            "together": state_fingerprint(a),
            "separate": state_fingerprint(b),
        },
    }


def compare(run, meta, fixed):
    for layout in TARGETS:
        verify_identity(layout, run[layout], meta, fixed)
    together = Counter(run["pair"]["nodes"])
    singles = Counter(node for w in NODES for node in run[w]["nodes"])
    require(together == singles == Counter(NODES.values()), "Lost or repeated closure")
    return {
        "widths": {w: compare_width(run, w, fixed) for w in NODES},
        "timing": timing(run),
        "run_hashes": {layout: digest(r) for layout, r in run.items()},
    }


def controls(fixed, meta):
    rejected = {}
    for fault, edit in (
        (
            "wrong_development_seed",
            lambda r: r["states"][NODES["52"]]["development"][0].update(seed=432),
        ),
        ("wrong_commit", lambda r: r["metadata"].update(commit="0" * 40)),
        ("lost_node", lambda r: r.update(nodes=[])),
        ("wrong_width", lambda r: r.update(nodes=[NODES["80"]])),
        ("failed_process", lambda r: r.update(pytest_exit=1)),
        ("incomplete_phase", lambda r: r["outcomes"].pop("teardown:passed")),
        (
            "wrong_saved_parent",
            lambda r: r["states"][NODES["52"]]["history"][-1].update(parent="wrong"),
        ),
        (
            "changed_receipt",
            lambda r: r["states"][NODES["52"]]["receipts"][0].update(request="f" * 64),
        ),
        (
            "changed_match",
            lambda r: r["states"][NODES["52"]]["matches"][0].update(
                raw_result_sha256="b" * 64
            ),
        ),
        (
            "changed_safety_checkpoint",
            lambda r: r["states"][NODES["52"]]["restores"][0].update(
                safety_checkpoint="wrong"
            ),
        ),
        ("missing_final_event", lambda r: r["telemetry"]["events"].pop()),
        ("changed_wall_record", lambda r: r["phases"].update(call=-1)),
        (
            "changed_points",
            lambda r: setitem(r["states"][NODES["52"]]["sports"]["points"], 0, 14),
        ),
    ):
        changed = deepcopy(fixed)
        edit(changed["52"])
        try:
            compare(changed, meta, True)
        except ValueError as exc:
            rejected[fault] = str(exc)
        else:
            raise ValueError(f"{fault} incorrectly accepted")
    return rejected


def compare_technical_ids(stock, fixed):
    digests = {}
    for node in NODES.values():
        reference = stock["pair"]["states"][node]["sports"]
        observed = fixed["pair"]["states"][node]["sports"]
        require(
            reference == observed, "Changing technical IDs affected sporting results"
        )
        digests[node] = digest(reference)
    return digests


def audit(directory, output, commit):
    stock, fixed = (read(directory, mode) for mode in ("stock", "fixed"))
    meta = stock["pair"]["metadata"]
    require(meta["commit"] == commit, "Unexpected checkout")
    summary = {
        "metadata": meta,
        "stock": compare(stock, meta, False),
        "fixed": compare(fixed, meta, True),
        "rejected_memory_only_changes": controls(fixed, meta),
        "cross_mode_sporting_sha256": compare_technical_ids(stock, fixed),
    }
    output.mkdir()
    with (output / "closure-runs.jsonl").open("x", encoding="utf-8") as stream:
        for layout in (stock, fixed):
            for row in layout.values():
                stream.write(
                    json.dumps(row, separators=(",", ":"), allow_nan=False) + "\n"
                )
    write(output / "closure-comparison.json", summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--commit", default="642e209574408af660c8c44713e6e6133812aad9")
    args = parser.parse_args()
    audit(args.directory, args.output, args.commit)
