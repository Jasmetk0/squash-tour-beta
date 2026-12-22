"""Deterministic file-level shard selection and aggregate coverage evidence."""
import hashlib
import json
import os
from pathlib import Path
import pytest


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
              "selected_digest": digest(i.nodeid for i in selected)}
    Path(os.environ["NIGHT_MANIFEST"]).write_text(json.dumps(report), encoding="utf-8")
    print("OVERNIGHT_COLLECTION", json.dumps(report), flush=True)
    if not selected or sum(counts) != len(eligible):
        raise pytest.UsageError("Empty or inconsistent partition")
    config.hook.pytest_deselected(items=removed)
    items[:] = selected
