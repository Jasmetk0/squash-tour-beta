"""Inputs and outputs for a private, reproducible FIFA measurement series."""

from __future__ import annotations

import json
import math
import os
import stat
from collections import Counter
from itertools import product
from pathlib import Path

from scripts.profile_native_week_ab import require

LABELS = ("a1", "b1", "b2", "a2", "ae", "be")
ROOT_VARIABLE = "FIFA_MEASUREMENT_ROOT"


def private_directory(path):
    require(path.is_absolute(), "Use an absolute measurement path")
    require(path == path.resolve(), "Use an existing path without links or traversal")
    require(path.is_dir(), "Create the private measurement directory first")
    info = path.lstat()
    require(info.st_uid == os.getuid(), "Use a directory you own")
    require(info.st_mode & 0o077 == 0, "Measurement directory must be private")


def workspace():
    """Use one explicitly selected private directory across all six clean runs."""
    return measurement_root(os.environ.get(ROOT_VARIABLE))


def measurement_root(name):
    require(name, f"Set {ROOT_VARIABLE} to a fresh private directory")
    root = Path(name)
    for tree in (Path.cwd(), Path(__file__).resolve().parents[4]):
        require(not root.is_relative_to(tree), "Keep results outside the checkout")
        require(not tree.is_relative_to(root), "Use a dedicated measurement directory")
    private_directory(root)
    return root


def capture(root, label):
    require(label in LABELS, "Unknown measurement")
    path = root / f"fx-{label}"
    require(not path.is_symlink(), "Invalid measurement directory")
    if path.exists():
        private_directory(path)
    return path


def open_artifact(path, flags):
    if os.name == "posix":
        flags |= os.O_NOFOLLOW | os.O_NONBLOCK
    return os.open(path, flags)


def read_artifact(root, name):
    require(name in {"measurements.json", "run.json", "events.jsonl"}, "Unknown file")
    require(root.resolve() == root, "Use a canonical directory")
    path = root / name
    require(path.is_file(), f"Expected a regular {name}")
    info = path.lstat()
    require(stat.S_ISREG(info.st_mode), f"Expected a regular {name}")
    require(info.st_nlink == 1, f"Unexpected hard link to {name}")
    with open(path, encoding="utf-8", opener=open_artifact) as stream:
        require(os.path.samestat(info, os.fstat(stream.fileno())), "Artifact changed")
        return stream.read()


def verify_seconds(rows, key, expected):
    measured = Counter()
    for row in rows:
        seconds = row["seconds"]
        require(math.isfinite(seconds) and seconds >= 0, "Invalid elapsed time")
        measured[row[key]] += seconds
    require(dict(measured) == expected, f"Inconsistent {key} totals")


def verify_phases(run, rows):
    expected = product(run["nodes"], ("setup", "call", "teardown"))
    actual = [(r["node_id"], r["phase"]) for r in rows]
    require(actual == list(expected), "Missing, reordered or extra pytest phases")
    for row in rows:
        require(
            row["outcome"] == "passed" and row["xfail"] is False, "Unexpected outcome"
        )
    verify_seconds(rows, "phase", run["phases"])
    verify_seconds(rows, "node_id", run["node_seconds"])


def verify_events(run, events):
    require(
        events[0] == {"kind": "selection", "node_ids": run["nodes"]}, "Wrong selection"
    )
    phases = [e for e in events if e["kind"] == "phase"]
    fixtures = [e for e in events if e["kind"] == "fixture_setup"]
    require(len(events) == 1 + len(phases) + len(fixtures), "Unexpected pytest event")
    verify_phases(run, phases)
    counts = Counter(f["fixture"] for f in fixtures)
    require(dict(counts) == run["fixture_invocations"], "Wrong fixture count")
    verify_seconds(fixtures, "fixture", run["fixture_seconds"])
    return fixtures


def fixture_events(directory, run):
    records = read_artifact(directory, "events.jsonl")
    events = list(map(json.loads, records.splitlines()))
    require(events, "Missing pytest events")
    return verify_events(run, events)
