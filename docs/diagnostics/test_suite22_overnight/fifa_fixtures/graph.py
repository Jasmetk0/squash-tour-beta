"""Reproduce the independent reviewer’s object graph check in a clean checkout."""

from __future__ import annotations

import collections
import contextlib
import hashlib
import importlib
import json
import os
import subprocess
import sys
import time
from pathlib import Path

from fixtures import BUILDERS, fixture_name
from pydantic import BaseModel
from series import read_artifact, workspace

from scripts.profile_native_week_ab import digest, file_sha, git, require
from tests.support.fifa_reports import _fingerprint, report_copies
from tools.check_fast_ci_python_lock import main as verify_lock


def tracked_config():
    blobs = {}
    for entry in git("ls-tree", "-r", "-z", "HEAD", "--", "config").split("\0"):
        if entry:
            header, name = entry.split("\t", 1)
            mode, kind, oid = header.split()
            if mode in ("100644", "100755") and kind == "blob":
                blobs[name] = oid
    return blobs


def check_inputs(files, tracked):
    require(
        files and all(path in tracked and "\n" not in path for path in files),
        "Expected tracked configuration files",
    )
    hashes = subprocess.run(
        ["git", "hash-object", "--no-filters", "--stdin-paths"],
        input="\n".join(files) + "\n",
        check=True,
        capture_output=True,
        text=True,
    ).stdout.splitlines()
    require(hashes == [tracked[p] for p in files], "Configuration differs from Git")


_WRITE_FLAGS = os.O_WRONLY | os.O_RDWR | os.O_CREAT | os.O_TRUNC | os.O_APPEND


def config_access(root, args):
    path, _, flags = args
    if isinstance(path, int):
        return None
    absolute = Path(os.path.abspath(os.fsdecode(path)))
    if not absolute.is_relative_to(root / "config"):
        return None
    return absolute.relative_to(root).as_posix(), bool(flags & _WRITE_FLAGS)


class ConfigReads:
    """Observe files opened by the builder itself. No instrumentation in timed runs."""

    def __init__(self):
        self.root = Path.cwd()
        self.tracked = tracked_config()
        self.active = False
        self.opens = collections.Counter()
        self.writes = set()
        sys.addaudithook(self.record)

    def record(self, event, args):
        if not self.active or event != "open":
            return
        observed = config_access(self.root, args)
        if observed is None:
            return
        name, writing = observed
        if writing:
            self.writes.add(name)
        self.opens[name] += 1

    def build(self, builder):
        self.opens.clear()
        self.active = True
        try:
            report = builder()
        finally:
            self.active = False
        require(not self.writes, "Builder opened configuration for writing")
        inputs = collections.defaultdict(list)
        paths = sorted(self.opens)
        check_inputs(paths, self.tracked)
        identities = [[name, file_sha(Path(name))] for name in paths]
        for name, fingerprint in identities:
            group = "/".join(Path(name).parts[:3])
            inputs[group].append([name, fingerprint, self.opens[name]])
        return (
            report,
            digest(identities),
            {
                group: {
                    "distinct_files": len(rows),
                    "opens": sum(row[-1] for row in rows),
                    "path_content_sha256": digest([row[:2] for row in rows]),
                    "path_content_count_sha256": digest(rows),
                }
                for group, rows in inputs.items()
            },
        )


class ObjectGraph:
    """Identify each mutable object once and preserve internal references."""

    scalars = (str, int, float, bytes, bool, type(None))

    def __init__(self):
        self.aliases = {}
        self.kinds = collections.Counter()
        self.repeats = collections.Counter()
        self.h = hashlib.sha256()

    def token(self, value):
        raw = repr(value).encode("utf-8")
        self.h.update(len(raw).to_bytes(4, "big") + raw)

    def repeated(self, value, name):
        if type(value) in (tuple, frozenset):
            return False
        key = id(value)
        if key in self.aliases:
            self.repeats[name] += 1
            self.token(("alias", self.aliases[key]))
            return True
        self.aliases[key] = len(self.aliases)
        return False

    def model(self, value, name):
        self.token((name, "model"))
        for key in (
            "__dict__",
            "__pydantic_fields_set__",
            "__pydantic_extra__",
            "__pydantic_private__",
        ):
            self.token(key)
            if hasattr(value, key):
                self.walk(getattr(value, key))
            else:
                self.token("absent")

    def collection(self, value, name):
        tp = type(value)
        self.token((name, len(value)))
        if tp is dict:
            for k, item in value.items():
                self.walk(k)
                self.walk(item)
            return
        if tp in (set, frozenset):
            require(all(type(x) in self.scalars for x in value), "Expected scalar set")
            value = sorted(value, key=repr)
        elif tp not in (tuple, list):
            raise TypeError(tp)
        for item in value:
            self.walk(item)

    def walk(self, value):
        tp = type(value)
        name = f"{tp.__module__}.{tp.__qualname__}"
        if tp in self.scalars:
            self.kinds[name] += 1
            self.token((name, value))
            return
        if self.repeated(value, name):
            return
        self.kinds[name] += 1
        if isinstance(value, BaseModel):
            self.model(value, name)
        else:
            self.collection(value, name)


def probe(report):
    graph = ObjectGraph()
    graph.walk(report)
    return {
        "graph": graph.h.hexdigest(),
        "kinds": graph.kinds,
        "aliases": graph.repeats,
        "identities": len(graph.aliases),
    }, set(graph.aliases)


def run(commit, path, spec, trace):
    name = BUILDERS[path]
    fixture = fixture_name(name)
    require(spec["fixture"] == fixture and spec["builder"] == name, "Unexpected factory")
    module = importlib.import_module(path.replace("/", ".")[:-3])
    factory = getattr(module, fixture).__wrapped__
    builder = getattr(module, name)
    start = time.process_time()
    source, inputs_digest, config = trace.build(builder)
    reference, source_ids = probe(source)
    with contextlib.contextmanager(report_copies)(source) as supply:
        first, second = factory(supply), factory(supply)
        left, left_ids = probe(first)
        right, right_ids = probe(second)
        overlaps = [
            len(left_ids & source_ids),
            len(right_ids & source_ids),
            len(left_ids & right_ids),
        ]
        equal = [reference == left, reference == right]
        row = {
            "commit": commit,
            "module": path,
            "builder": builder.__module__ + "." + builder.__name__,
            "fingerprint": _fingerprint(source).hex(),
            "configuration_path_content_sha256": inputs_digest,
            "configuration_opens": config,
            "reference": reference,
            "equal": equal,
            "mutable_shared_counts": overlaps,
            "cpu_seconds": round(time.process_time() - start, 3),
        }
        require(
            row["fingerprint"] == spec["report_sha256"], f"{path}: unexpected report"
        )
        require(
            not any(overlaps) and all(equal), f"{path}: changed type, alias or value"
        )
    return row


if __name__ == "__main__":
    checks = json.loads(read_artifact(workspace(), "measurements.json"))
    require(set(checks["modules"]) == set(BUILDERS), "Unexpected measurement modules")
    verify_lock()
    require(
        sys.flags.optimize == 0 and not git("status", "--porcelain"),
        "Expected clean checkout",
    )
    require(git("rev-parse", "HEAD") == checks["candidate"], "Expected exact candidate")
    observed = ConfigReads()
    for path in BUILDERS:
        spec = checks["modules"][path]
        print(json.dumps(run(checks["candidate"], path, spec, observed)), flush=True)
