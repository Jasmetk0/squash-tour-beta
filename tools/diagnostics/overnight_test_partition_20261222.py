"""Deterministic file-level shard selection and aggregate coverage evidence."""
import hashlib
import json
import os
from pathlib import Path
import pytest


_RESULTS = {}
_RANK = {"passed": 0, "skipped": 1, "failed": 2}


def digest(items):
    return hashlib.sha256("\n".join(sorted(items)).encode()).hexdigest()


def pytest_collection_modifyitems(config, items):
    n = int(os.environ["NIGHT_SHARDS"])
    k = int(os.environ["NIGHT_SHARD"])
    def bucket(item):
        filename = item.nodeid.split("::", 1)[0]
        return int(hashlib.sha256(filename.encode()).hexdigest(), 16) % n
    eligible = [i for i in items if i.get_closest_marker("long_season") is None]
    selected = [i for i in eligible if bucket(i) == k]
    selected_ids = {id(i) for i in selected}
    removed = [i for i in items if id(i) not in selected_ids]
    # The per-file partition intentionally retains fixture locality.
    counts = [sum(bucket(i) == j for i in eligible) for j in range(n)]
    report = {"all": len(eligible), "all_digest": digest(i.nodeid for i in eligible),
              "shard": k, "shards": n, "selected": len(selected), "expected_counts": counts,
              "selected_digest": digest(i.nodeid for i in selected),
              "selected_ids": sorted(i.nodeid for i in selected)}
    Path(os.environ["NIGHT_MANIFEST"]).write_text(json.dumps(report), encoding="utf-8")
    brief = {key: value for key, value in report.items() if key != "selected_ids"}
    print("OVERNIGHT_COLLECTION", json.dumps(brief), flush=True)
    if not selected or sum(counts) != len(eligible):
        raise pytest.UsageError("Empty or inconsistent partition")
    config.hook.pytest_deselected(items=removed)
    items[:] = selected


def pytest_runtest_logreport(report):
    """Keep the worst outcome of a test's phases and subtests under its own identity."""
    if report.when == "call" or report.outcome != "passed":
        current = _RESULTS.get(report.nodeid, "passed")
        _RESULTS[report.nodeid] = max(current, report.outcome, key=_RANK.__getitem__)


def pytest_sessionfinish(session):
    path = Path(os.environ["NIGHT_MANIFEST"])
    if path.exists():
        manifest = json.loads(path.read_text(encoding="utf-8"))
        path.write_text(json.dumps({**manifest, "results": _RESULTS}), encoding="utf-8")
