"""Diagnostic only: inventory a locked Linux host or diff two snapshots.

From the same clean checkout and installed Fast CI venv on each host:
    PYTHONPATH=src python -m tools.probe_fast_ci_host > /tmp/host-a.json
    python -m tools.probe_fast_ci_host --compare /tmp/host-a.json /tmp/host-b.json

Use a distinct destination per host outside the checkout. No workflow consumes
these reports. The diff exits nonzero even on image-only rotation. Neither a
match nor this inventory certifies a run, a trusted runner, or a benchmark.
Exit 0 = recorded/identical inventory, 1 = drift, 2 = not comparable.
Only the observed Ubuntu 26.04, x86_64, CPython 3.11 format is supported.
Never use either command to override the production aggregate.

For a fixed-runtime control, repeat on the same pinned runtime. For the
rollout diagnostic, compare against a second hosted image on the same tree
and lock. Even if only image differs, keep the exact image gate; unmeasured
dynamic libraries and runner behavior remain outside this probe.
"""
from __future__ import annotations

import _sqlite3
import argparse
import hashlib
import json
import os
import platform
import re
import shutil
import sqlite3
import subprocess
import sys
import sysconfig
from contextlib import closing
from importlib.metadata import distributions
from pathlib import Path

import pytest

from tools.pytest_telemetry import require_complete_checkout, settings_digest
from tools.verify_critical_matrix import decode_record, runner_image, valid_sha

# A separate evidence format, not a new critical matrix telemetry schema.
SCHEMA = "fast-ci-host-probe.v1"
HASHES = (
    "lock", "installed", "settings", "python_binary", "sqlite_extension",
    "sqlite_build", "git_binary",
)
VERSIONS = {
    "python": r"3\.11\.[0-9]+",
    "pytest": r"[0-9]+\.[0-9]+\.[0-9]+",
    "sqlite": r"[0-9]+\.[0-9]+\.[0-9]+",
    "libc": r"glibc [0-9]+\.[0-9]+",
    "soabi": r"cpython-311-x86_64-linux-gnu",
}
FIXED = {
    "schema": SCHEMA, "diagnostic_only": True, "os": "Linux", "arch": "x86_64",
    "distro": "ubuntu", "release": "26.04", "implementation": "CPython",
    "optimization": 0,
}


def file_digest(path):
    with open(path, "rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def sqlite_build():
    with closing(sqlite3.connect(":memory:")) as db:
        source = db.execute("SELECT sqlite_source_id()").fetchone()[0]
        options = sorted(row[0] for row in db.execute("PRAGMA compile_options"))
    if not source or not options:
        raise ValueError("Missing SQLite build evidence")
    return hashlib.sha256(json.dumps([source, options]).encode()).hexdigest()


def capture():
    require_complete_checkout()
    release = platform.freedesktop_os_release()
    installed = sorted((dist.name, dist.version) for dist in distributions())
    git = shutil.which("git")
    if not git:
        raise ValueError("git unavailable")
    image = os.environ.get("ImageVersion")
    return {
        "schema": SCHEMA, "diagnostic_only": True,
        "checkout": subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip(),
        "image": None if image is None else runner_image(image),
        "os": platform.system(), "arch": platform.machine(),
        "distro": release["ID"], "release": release["VERSION_ID"],
        "libc": os.confstr("CS_GNU_LIBC_VERSION"), "soabi": sysconfig.get_config_var("SOABI"),
        "implementation": platform.python_implementation(), "optimization": sys.flags.optimize,
        "python": platform.python_version(), "pytest": pytest.__version__,
        "sqlite": sqlite3.sqlite_version, "sqlite_build": sqlite_build(),
        "sqlite_extension": file_digest(_sqlite3.__file__),
        "python_binary": file_digest(sys.executable), "git_binary": file_digest(git),
        "lock": file_digest(".github/requirements/fast-ci-linux.lock.txt"),
        "installed": hashlib.sha256(json.dumps(installed).encode()).hexdigest(),
        "settings": settings_digest(),
    }


def validate(row, *, fixed_runtime=False):
    if set(row) != {*HASHES, *FIXED, *VERSIONS, "image", "checkout"}:
        raise ValueError("Unexpected or missing probe fields")
    if not valid_sha(row["checkout"]):
        raise ValueError("Invalid probe checkout")
    runner_image(row["image"])
    fields = {**FIXED, "distro": "debian", "release": "12"} if fixed_runtime else FIXED
    for key, expected in fields.items():
        if type(row[key]) is not type(expected) or row[key] != expected:
            raise ValueError(f"Outside observed hosted reference: {key}")
    patterns = {**VERSIONS, **dict.fromkeys(HASHES, r"[a-f0-9]{64}")}
    for key, pattern in patterns.items():
        if not isinstance(row[key], str) or not re.fullmatch(pattern, row[key]):
            raise ValueError(f"Invalid probe field: {key}")


def compare(left, right):
    validate(left)
    validate(right)
    changes = sorted(key for key in left if left[key] != right[key])
    return {"diagnostic_only": True, "changed_fields": changes,
            "images": [left["image"], right["image"]]}


def run():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--compare", nargs=2, type=Path)
    args = parser.parse_args()
    if args.compare:
        result = compare(*(decode_record(path.read_bytes()) for path in args.compare))
        print(json.dumps(result, sort_keys=True))
        return int(bool(result["changed_fields"]))
    if sys.platform != "linux":
        raise ValueError("Linux only")
    record = capture()
    validate(record)
    print(json.dumps(record, sort_keys=True))
    return 0


def main():
    try:
        return run()
    except (OSError, KeyError, ValueError, sqlite3.Error, subprocess.SubprocessError):
        # Do not echo paths, arbitrary identifiers or raw evidence on failure.
        print(json.dumps({"diagnostic_only": True, "not_comparable": True}))
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
