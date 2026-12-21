"""Compare four ordered outputs from bench_gen2_recovery on the same Saved bytes."""

import argparse
import json
from pathlib import Path
from statistics import mean

LEGS = ("A1", "B1", "B2", "A2")
OPERATIONS = (
    "fresh",
    "inspect",
    "same",
    "checkpoint",
    "history",
    "preview",
    "confirm",
    "persistence",
    "restore",
    "reopen",
)


def compare(paths):
    rows = {}
    identity = None
    for leg, path in zip(LEGS, paths, strict=True):
        report = json.loads(path.read_text(encoding="utf-8"))
        if report["mode"] != "time" or set(report["samples"]) != set(OPERATIONS):
            raise ValueError(f"{leg} requires unprofiled measurements without replay")
        value = report["identity"]
        if identity is None:
            identity = value
        if (
            value != identity
            or value["source"]["checkpoint"] != value["audit"]["fingerprint"]
        ):
            raise ValueError(
                f"{leg} has a different input, target, audit or recovery identity"
            )
        rows[leg] = report["samples"]
    return identity, rows


def metrics(row, name):
    if name == "ready":
        return tuple(
            row["fresh"][field] + row["inspect"][field] for field in ("wall", "cpu")
        )
    if name == "peak_MiB":
        return (
            max(
                op["peak_kib"]
                for op in (row[k] for k in OPERATIONS if k != "persistence")
            )
            / 1024,
        )
    return row[name]["wall"], row[name]["cpu"]


def summarize(rows):
    for name in (*OPERATIONS, "ready", "peak_MiB"):
        values = [metrics(rows[leg], name) for leg in LEGS]
        pairs = [
            (mean((a1, a2)), mean((b1, b2)))
            for a1, b1, b2, a2 in zip(*values, strict=True)
        ]
        yield name, pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("reports", type=Path, nargs=4, metavar="ABBA")
    identity, rows = compare(parser.parse_args().reports)
    print("Saved", *identity["source"]["head"], "target", *identity["target"])
    print("operation         wall A     wall B    change    CPU A      CPU B")
    for operation, pairs in summarize(rows):
        a, b = pairs[0]
        cpu = "" if len(pairs) == 1 else f"{pairs[1][0]:10.4f} {pairs[1][1]:10.4f}"
        print(f"{operation:14} {a:10.4f} {b:10.4f} {(b / a - 1):+8.1%} {cpu}")
