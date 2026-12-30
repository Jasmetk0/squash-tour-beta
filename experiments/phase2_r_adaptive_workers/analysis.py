"""Descriptive analysis for serially collected R JSONL legs. No simulator inputs."""

from __future__ import annotations

import argparse
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

GROUP = ("case", "backend", "mode", "profile")
KEY = (*GROUP, "seed", "block", "order")
TIMINGS = ("setup_ms", "operation_ms", "career_ms", "scheduler_ms", "compute_ms")
JOB = (
    "wall_ms",
    "parent_cpu_ms",
    "children_cpu_ms",
    "tree_cpu_ms",
    "processes_peak",
    "processes_total",
    "samples",
    "sample_wall_ms",
    "supervisor_cpu_ms",
    "missed_process_samples",
    "host_busy_ms",
    "tree_peak_ws_bytes",
    "tree_peak_private_bytes",
    "tree_peak_commit_bytes",
    "children_peak_ws_bytes",
    "children_peak_private_bytes",
    "parent_peak_ws_bytes",
    "parent_peak_private_bytes",
)
SLOT = (
    "wall_ms",
    "accepted",
    "ready",
    "preview_command_ms",
    "execute_ms",
    "save_ms",
    "scheduler_ms",
    "compute_ms",
    "ipc_ms",
    "input_ms",
    "launch_ms",
    "start_ms",
    "wait_ms",
    "send_ms",
    "receive_ms",
    "decode_ms",
    "failure_ms",
)


def _stats(values):
    """Sample variance and nearest-rank p95, withheld below twenty observations."""
    values = sorted(x for x in values if x is not None)
    n = len(values)
    if not n:
        return {"n": 0}
    return {
        "n": n,
        "min": values[0],
        "median": statistics.median(values),
        "max": values[-1],
        "variance": statistics.variance(values) if n >= 2 else None,
        "p95": values[math.ceil(0.95 * n) - 1] if n >= 20 else None,
    }


def _values(row, names):
    for name in names:
        value = row.get(name)
        if value is None:
            continue
        if type(value) not in (int, float) or not math.isfinite(value) or value < 0:
            raise ValueError(f"invalid {name}")
        yield name, value


def _metrics(row):
    job = row["metrics"]
    values = dict(_values(job, JOB))
    values.update(_values(row, TIMINGS))
    if not row["profile"]:
        values.pop("compute_ms", None)
    if values["wall_ms"] <= 0 or job["survivors"] != 0:
        raise ValueError("invalid wall duration or undrained job")
    for key in ("matches", "accepted", "spawned"):
        if type(row[key]) is not int or row[key] < 0:
            raise ValueError(f"invalid {key}")
        values[key] = row[key]
    if row["accepted"] > row["matches"]:
        raise ValueError("accepted more than played")
    if row["matches"]:
        values["accepted_fraction"] = row["accepted"] / row["matches"]
    if "host_busy_ms" in values:
        values["outside_busy_cores"] = (
            values["host_busy_ms"] - values["tree_cpu_ms"]
        ) / values["wall_ms"]
    if row["mode"] == "serial" and "compute_ms" in values:
        fraction = values["compute_ms"] / values["wall_ms"]
        if fraction > 1:
            raise ValueError("overlapping or invalid serial compute timers")
        values["serial_compute_fraction"] = fraction
        if fraction < 1:
            values["zero_compute_bound"] = 1 / (1 - fraction)
    return values


def _columns(records):
    columns = defaultdict(list)
    for record in records:
        for name, value in record.items():
            columns[name].append(value)
    return {name: _stats(values) for name, values in sorted(columns.items())}


def _slots(rows):
    by_slot = defaultdict(list)
    for row in rows:
        for index, slot in enumerate(row.get("slots", [])):
            size = slot["size"]
            if type(size) is not int or size < 0:
                raise ValueError("invalid slot width")
            values = dict(_values(slot, SLOT))
            if not row["profile"]:
                values.pop("ipc_ms", None)
                values.pop("compute_ms", None)
            if values.get("accepted", 0) > size:
                raise ValueError("slot accepted more than played")
            by_slot[index, size].append(values)
    return [
        {"index": i, "size": size, "metrics": _columns(values)}
        for (i, size), values in sorted(by_slot.items())
    ]


def _blocks(rows):
    by_block = defaultdict(list)
    for row in rows:
        by_block[row["seed"], row["block"]].append(row)
    for members in by_block.values():
        members.sort(key=lambda row: row["order"])
    return by_block


def _contrast(control, variant):
    """Never re-pair surviving legs after a failure or an incomplete block."""
    a, b = _blocks(control), _blocks(variant)
    paired = []
    for key, right in b.items():
        left = a.get(key, [])
        if len(left) != len(right):
            continue
        for base, leg in zip(left, right, strict=True):
            if base["status"] == leg["status"] == "PASS":
                paired.append((base, leg))
    delta, speedup, operation_delta = [], [], []
    for base, leg in paired:
        stock_ms = base["metrics"]["wall_ms"]
        variant_ms = leg["metrics"]["wall_ms"]
        delta.append(variant_ms - stock_ms)
        speedup.append(stock_ms / variant_ms)
        if base.get("operation_ms") is not None and leg.get("operation_ms") is not None:
            operation_delta.append(leg["operation_ms"] - base["operation_ms"])
    return {
        "pairs": len(paired),
        "unpaired": len(variant) - len(paired),
        "speedup": _stats(speedup),
        "wall_delta_ms": _stats(delta),
        "operation_delta_ms": _stats(operation_delta),
        "wins": sum(x < 0 for x in delta),
        "losses": sum(x > 0 for x in delta),
        "ties": delta.count(0),
    }


def _collect(rows):
    grouped, signatures, seen, failures = defaultdict(list), {}, set(), []
    designs = {}
    for row in rows:
        identity = tuple(row[k] for k in KEY)
        if identity in seen:
            raise ValueError("duplicate leg")
        seen.add(identity)
        grouped[identity[: len(GROUP)]].append(row)
        if row["status"] != "PASS":
            failures.append({k: row[k] for k in (*KEY, "status")})
            continue
        if row.get("schema") == "r.v1":
            if row["reason"] != "exit" or row["code"] != 0:
                raise ValueError("unsuccessful process")
            if (
                sum(s["size"] for s in row["slots"]) != row["matches"]
                or sum(s["accepted"] for s in row["slots"]) != row["accepted"]
            ):
                raise ValueError("inconsistent slot totals")
            if row["mode"] == "serial" and (row["accepted"] or row["spawned"]):
                raise ValueError("workers in serial")
        design = tuple(
            row.get(k)
            for k in (
                "schema",
                "head",
                "base",
                "sources",
                "verify",
                "native_sha256",
                "os",
                "cpu",
                "logical_cpus",
                "python",
                "queue",
                "costs",
            )
        ) + (row["metrics"].get("interval_ms"),)
        if designs.setdefault(row["backend"], design) != design:
            raise ValueError("mixed revisions, instrumentation, verification or binary")
        signature = row["signature"]
        if not isinstance(signature, str) or not signature:
            raise ValueError("missing sporting signature")
        key = (row["case"], row["seed"])
        sport = (signature, row["matches"])
        if signatures.setdefault(key, sport) != sport:
            raise ValueError("sporting mismatch within a case, backend and seed")
    return grouped, failures


def summarize(rows):
    """Analyze a single benchmark design and build. Retain all failed leg identities."""
    grouped, failures = _collect(rows)
    groups = []
    for key, members in sorted(grouped.items()):
        group = dict(zip(GROUP, key, strict=True))
        good = [row for row in members if row["status"] == "PASS"]
        group.update(
            legs=len(members),
            passed=len(good),
            failed=len(members) - len(good),
            metrics=_columns(_metrics(row) for row in good),
            slots=_slots(good),
            phases=_columns(
                dict(_values(row["phases"], row["phases"]))
                for row in good
                if row.get("phases")
            ),
        )
        for baseline in ("serial", "stock"):
            reference = (group["case"], group["backend"], baseline, group["profile"])
            if reference != key and reference in grouped:
                group[f"vs_{baseline}"] = _contrast(grouped[reference], members)
        groups.append(group)
    return {"groups": groups, "failures": failures}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path, nargs="+")
    args = parser.parse_args()
    rows = (
        json.loads(line)
        for path in args.input
        for line in path.read_text(encoding="utf-8").splitlines()
    )
    print(json.dumps(summarize(rows), indent=2, allow_nan=False))


if __name__ == "__main__":
    main()
