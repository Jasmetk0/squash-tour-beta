"""Measure the production L5 audit or the physical corpus of one offline Saved branch.

Use one fresh interpreter per operation. File copying, identity and lineage checks
are outside its interval. The corpus path checks each unique stored body once,
including non-checkpoint bodies. Its compression times are not Save times.
"""

import argparse
import gc
import json
import os
import platform
import shutil
import sqlite3
import tempfile
import zlib
from collections import Counter
from contextlib import closing
from pathlib import Path

from tools.audit_gen2_fax_saved_pilot import _closed_digest
from tools.gen2_benchmark_memory import current_rss_kib, peak_rss_kib
from tools.gen2_portable_cold_probe import elapsed, sample


def _bytes(store, digest, timings):
    from beta_engine.experiment_gen2 import threaded_deflate
    from beta_engine.experiment_gen2.l5store import _authenticated_bytes

    start = sample()
    body = store._read_blob_body(digest)
    read = sample()
    raw = store._inflate_bytes(digest, body)
    if not raw.isascii():
        raw.decode("utf-8")
    decoded = sample()
    result = threaded_deflate.compress(raw, 6)
    packed = sample()
    for name, left, right in (
        ("read", start, read),
        ("inflate_verify", read, decoded),
        ("deflate", decoded, packed),
    ):
        timings[name].update(elapsed(left, right))
    # The compressed envelope can vary with CPU count and historical codecs.
    if result != body and _authenticated_bytes(digest, result) != raw:
        raise RuntimeError("Recompression changed canonical bytes")
    return len(raw), len(body), len(result), int(result == body)


def _corpus(store):
    rows = store.db.execute("SELECT digest FROM l5_blobs ORDER BY rowid")
    timings = {name: Counter() for name in ("read", "inflate_verify", "deflate")}
    totals = Counter()
    largest = 0
    for (digest,) in rows:
        raw, body, packed, identical = _bytes(store, digest, timings)
        largest = max(largest, raw)
        totals.update(
            blobs=1,
            raw_bytes=raw,
            stored_bytes=body,
            deflated_bytes=packed,
            identical=identical,
        )
    if not totals["blobs"]:
        raise ValueError("An empty corpus has no compression throughput")
    for name, timing in timings.items():
        key = "stored_bytes" if name == "read" else "raw_bytes"
        timing["mib_per_s"] = round(totals[key] * 1e9 / timing["wall_ns"] / 2**20, 3)
    return {**totals, "max_raw_bytes": largest, "timings": timings}


def _measure(store, run, head, operation):
    from beta_engine.experiment_gen2.l5audit import audit_checkpoint

    gc.collect()
    before = store.counters.as_dict()
    rss = current_rss_kib()
    peak = peak_rss_kib()
    start = sample()
    if operation == "audit":
        result = audit_checkpoint(store, run, *head)
    else:
        result = _corpus(store)
    duration = elapsed(start, sample())
    counters = {
        k: v - before[k] for k, v in store.counters.as_dict().items() if v != before[k]
    }
    return {
        "result": result,
        "duration": duration,
        "rss_start_kib": rss,
        "peak_before_kib": peak,
        "peak_rss_kib": peak_rss_kib(),
        "counters": counters,
    }


def _owner(path):
    with closing(
        sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)
    ) as db:
        (run,) = db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()
        [(branch, head, root)] = db.execute(
            "SELECT branch_id,head_revision_id,head_root FROM l5_branches"
        )
        if db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
            raise ValueError("Use a clean Saved snapshot")
        return run, branch, (head, root)


def _inspect(path, operation):
    from beta_engine.experiment_gen2.inspection_budget import _cpu_budget
    from beta_engine.experiment_gen2.internal import configure_internal_runtime

    configure_internal_runtime()
    from beta_engine.experiment_gen2.l5store import L5Store

    cpus = _cpu_budget()
    configured = os.getenv("SQUASH_GEN2_THREADED_DEFLATE") == "1"
    run, branch, head = _owner(path)
    st = path.stat()
    with closing(
        L5Store.inspection_reader(path, run, (st.st_dev, st.st_ino), immutable=True)
    ) as store:
        store.db.execute("PRAGMA query_only=ON")
        store.authenticated_lineage(run, branch, expected_head=head)
        result = _measure(store, run, head, operation)
        if store.db.total_changes or tuple(store.branch_head(run, branch)) != head:
            raise RuntimeError("Benchmark changed the Saved snapshot")
        store.assert_same_file()
    return {
        "schema": "gen2.lab.checkpoint.v1",
        "operation": operation,
        "python": platform.python_version(),
        "sqlite": sqlite3.sqlite_version,
        "zlib": zlib.ZLIB_RUNTIME_VERSION,
        "cpus": cpus,
        "threaded_deflate": configured and cpus >= 2,
        "head": head,
        "db_bytes": st.st_size,
        **result,
    }


def run(source, operation):
    if operation not in {"audit", "corpus"} or source.is_symlink():
        raise ValueError("Expected audit or corpus on a regular SQLite snapshot")
    source = source.resolve(strict=True)
    identity = _closed_digest(source)
    with tempfile.TemporaryDirectory(prefix="gen2-checkpoint-") as directory:
        path = Path(directory).resolve() / "copy.sqlite"
        shutil.copyfile(source, path)
        if _closed_digest(path) != identity:
            raise RuntimeError("Copy differs")
        result = _inspect(path, operation)
        if _closed_digest(path) != identity or _closed_digest(source) != identity:
            raise RuntimeError("Input changed")
    return dict(result, source_sha256=identity)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("operation", choices=("audit", "corpus"))
    args = parser.parse_args()
    print(json.dumps(run(args.source, args.operation), sort_keys=True))
