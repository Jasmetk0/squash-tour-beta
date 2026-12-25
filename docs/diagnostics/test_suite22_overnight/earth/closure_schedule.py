"""Diagnostic simulation of a width exception in the reviewed #2216 planner.

Run at the exact planner SHA with 13-shard v1 archives from the pinned
manifest. Only the in-memory cost model changes. Never selects real tests.
"""

from __future__ import annotations

import argparse
import json
import subprocess
from collections import Counter
from hashlib import sha256
from math import isclose
from pathlib import Path

from tools import critical_costs as costs
from tools.run_pr_critical_shard import read_weights

STUDY = Path("docs/diagnostics/test_suite22_overnight/scheduling")
HINTS = Path("tools/fast_ci_observed_module_seconds.json")
PAIR = "tests/api/test_calendar_native_tournament_result_closure_flow.py"
CASE = PAIR + "::test_close_native_eight_results_from_signed_saved_player_history"
NODES = [f"{CASE}[52]", f"{CASE}[80]"]
EARTH = "tests/application/test_earth_world_package_run_integration.py"


def require(condition, error):
    if not condition:
        raise ValueError(error)


def checksum(path):
    return sha256(path.read_bytes()).hexdigest()


def separate(capture, seconds):
    modules = capture.modules.copy()
    original = modules.pop(PAIR)
    require(
        original.cases == 2 and original.ids == costs.module_ids_digest(NODES),
        "Unexpected closure roster",
    )
    require(list(seconds) == NODES, "Missing, reordered or repeated widths")
    require(
        isclose(sum(seconds.values()), original.phase_seconds, abs_tol=1e-6),
        "Inconsistent full cost",
    )
    for node in NODES:
        require(node not in modules, "Duplicate scheduled entry")
        modules[node] = costs.Module(
            1, costs.module_ids_digest([node]), original.shard, seconds[node]
        )
    return costs.Capture(modules, capture.setups)


def observed_pair(root, pin, capture):
    index = capture.modules[PAIR].shard
    summary, rows = costs.read_telemetry(
        root / f"pytest-shard-{index}-attempt-{pin['attempt']}", pin
    )
    require(summary["partition"] == index, "Wrong source partition")
    require(rows[0]["node_ids"] == NODES, "Unexpected co-scheduled work")
    phases = [r for r in rows if r["kind"] == "phase"]
    expected = [
        (node, phase, "passed", False)
        for node in NODES
        for phase in ("setup", "call", "teardown")
    ]
    require(
        [(r["node_id"], r["phase"], r["outcome"], r["xfail"]) for r in phases]
        == expected,
        "Unsuccessful or additional phases",
    )
    values = Counter()
    for row in phases:
        values[row["node_id"]] += costs.seconds(row)
    return dict(values)


def read_inputs(pins, archives, groups):
    joint, singles, evidence = {}, {}, {}
    for pin in pins:
        run = pin["run"]
        require(run not in joint and type(run) is int and run > 0, "Invalid run")
        require(
            pin["attempt"] == 1 and pin["shards"] == 13,
            "Unexpected attempt or shard count",
        )
        source = archives / str(run) / "unpacked"
        joint[run] = costs.read_capture(source, pin, groups)
        durations = observed_pair(source, pin, joint[run])
        singles[run] = separate(joint[run], durations)
        evidence[run] = {
            "closure_phases_s": durations,
            "fifa_s": joint[run].modules[EARTH].phase_seconds,
            "observed": costs.observed_load(joint[run]),
            "measured_modules": len(joint[run].modules),
            "cases": sum(joint[run].case_counts().values()),
        }
    return joint, singles, evidence


def pricing(runs, study, groups):
    reference = runs[study["reference"]]
    training = [runs[run] for run in study["training"]]
    return costs.calibrate(reference, training, groups)


def forecast(observations, study, groups):
    joint, singles, rows = observations
    usual = pricing(joint, study, groups)
    split = pricing(singles, study, groups)
    require(usual == read_weights(HINTS), "Incorrect reference hints")
    require(
        set(split) - set(usual) == set(NODES) and set(usual) - set(split) == {PAIR},
        "Other roster changes",
    )
    require(
        all(usual[p] == split[p] for p in usual if p != PAIR),
        "Unexpected recalibration",
    )
    for run, row in rows.items():
        row["scenarios"] = {}
        for n in (12, 13, 14):
            a = costs.replay(joint[run], n, usual, groups)
            b = costs.replay(singles[run], n, split, groups)
            require(a["cases"] == b["cases"] == row["cases"], "Case lost")
            row["scenarios"][n] = {
                "whole": a,
                "split": b,
                "maximum_reduction_s": round(a["maximum_s"] - b["maximum_s"], 3),
                "sum_reduction_s": round(a["phases_s"] - b["phases_s"], 3),
            }


def confirm_original(rows):
    # The six cases already analyzed in #2216 must reproduce before any new holdout.
    reference = costs.read_json(STUDY / "split-width.json")
    for run in reference["sources"]:
        for label, name in (("control", "whole"), ("split", "split")):
            for n, expected in reference[label][run].items():
                actual = rows[int(run)]["scenarios"][int(n)][name]
                require(actual == expected, "Different reference forecast")


def replay(manifest, archives):
    spec = costs.read_json(manifest)
    git_pin = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    require(git_pin == spec["planner_sha"], "Use the pinned scheduler")
    require(
        not subprocess.check_output(["git", "status", "--porcelain"]),
        "Use a clean checkout",
    )
    require(
        Path(costs.__file__).resolve() == Path("tools/critical_costs.py").resolve(),
        "Unexpected planner import",
    )
    require(checksum(HINTS) == spec["hints_sha256"], "Different frozen weights")
    study = costs.read_json(STUDY / "study.json")
    require(
        study["captures"] == spec["captures"][:6], "Different calibration observations"
    )
    groups = {key: set(values) for key, values in study["consumers"].items()}
    require(
        not any(PAIR in paths for paths in groups.values()),
        "Shared closure fixture omitted",
    )
    observations = read_inputs(spec["captures"], archives, groups)
    forecast(observations, study, groups)
    rows = observations[2]
    confirm_original(rows)
    return {
        "planner_sha": git_pin,
        "driver_sha256": checksum(Path(__file__)),
        "manifest_sha256": checksum(manifest),
        "training": study["training"],
        "runs": rows,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("archives", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    data = replay(args.manifest, args.archives)
    with args.output.open("x", encoding="utf-8") as stream:
        json.dump(data, stream, indent=2, allow_nan=False)
        stream.write("\n")
