"""Identify owners of Saved v2 joined text after a normal cold Inspect."""

from __future__ import annotations

import argparse
import ctypes
import functools
import gc
import hashlib
import json
import sqlite3
import sys
import time
import tracemalloc
from contextlib import closing
from pathlib import Path

from diagnostic_native_save_rss import field_differences, persisted_authority, repro, tour, write_record
from beta_engine.infrastructure.db import canonical_text, saved_v2_store
from beta_engine.infrastructure.db.models import BranchSavedRevisionModel


def digest(value):
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


def trim():
    gc.collect()
    allocator = ctypes.CDLL(None)
    allocator.malloc_trim.argtypes = (ctypes.c_size_t,)
    allocator.malloc_trim.restype = ctypes.c_int
    allocator.malloc_trim(0)
    return repro.status_kib()


def observe_joins():
    # Keep metadata only. An address alone could be recycled: verify content
    # again when looking at an actual owner. The traced arm verifies source line.
    metadata = {}
    original = saved_v2_store.materialize

    @functools.wraps(original)
    def measured(fetch, **kwargs):
        derived = getattr(kwargs.get("verified"), "derived", None)
        joined = (kwargs.get("on_value_node") is None and derived is not None
                  and derived.get(kwargs["root"]) is not None)
        value = original(fetch, **kwargs)
        if joined and len(value) >= 1024:
            metadata[id(value)] = (kwargs["root"], len(value), digest(value))
        else:
            metadata.pop(id(value), None)
        return value

    saved_v2_store.materialize = measured
    return metadata


def owner_inventory(metadata, trace):
    pool = canonical_text.PROOFS
    report = {"canonical_cache": [], "snapshot_caches": [], "orm_rows": []}

    def describe(value):
        entry = metadata.get(id(value))
        if entry is None or len(value) != entry[1] or digest(value) != entry[2]:
            return None
        allocation = tracemalloc.get_object_traceback(value) if trace else None
        return {"root": entry[0], "characters": entry[1], "sha256": entry[2],
                "size": sys.getsizeof(value), "allocation": str(allocation) if allocation else None}

    with pool._lock:
        for scope, proof in pool._entries:
            item = describe(proof.text)
            report["canonical_cache"].append({
                "scope": repr(scope), "text_chars": len(proof.text),
                "joined": item,
                # getrefcount creates one temporary reference to its argument.
                "strong_text_references": sys.getrefcount(proof.text) - 1,
                "proof_referrer_types": sorted(type(owner).__name__ for owner in gc.get_referrers(proof)),
            })

    for obj in gc.get_objects():
        if type(obj) is saved_v2_store.SnapshotCache:
            report["snapshot_caches"].append({
                "texts": len(obj.texts), "chars": obj.chars, "joined": [
                    item for value in obj.texts.values() if (item := describe(value)) is not None]})
        elif type(obj) is BranchSavedRevisionModel:
            value = vars(obj).get("payload_json")
            if type(value) is str and (item := describe(value)) is not None:
                report["orm_rows"].append(item)
    return report


def remove_observed_references(metadata):
    # Diagnostic only. Evict precisely the joined strings held by the global
    # canonical proof cache, leaving all other entries and all validators intact.
    pool = canonical_text.PROOFS
    removed = []
    with pool._lock:
        keep = []
        for scope, proof in pool._entries:
            value = proof.text
            entry = metadata.get(id(value))
            if entry is not None and len(value) == entry[1] and digest(value) == entry[2]:
                removed.append(entry[2])
            else:
                keep.append((scope, proof))
        pool._entries[:] = keep
    return removed


def inspect_response(server, fixture):
    started = time.perf_counter()
    view = tour.inspect(server)
    elapsed = time.perf_counter() - started
    if (view["saved"] or view["saved_head_revision_id"] != fixture["saved_head"]
            or view["checkpoint_fingerprint"] != fixture["checkpoint"]):
        raise ValueError("Unexpected Working authority returned by Inspect")
    # Include the complete response, including list and dictionary iteration order.
    return {"wall_s": elapsed, "response_sha256": digest(json.dumps(view, separators=(",", ":")))}


def run(out, arm):
    fixture = json.loads((out / "fixture.json").read_text())
    source = out / "input.sqlite"
    database = out / f"{arm}.sqlite"
    repro.copy_input(source, fixture["sha256"], database)
    repro.install_request_log(setup_timeout=600)
    repro.deterministic_ids("native-inspect-rss-512-measure")
    trace = arm == "traced-drop"
    metadata = observe_joins()
    samples = {}
    responses = []
    versions = []
    record = {"arm": arm, "fixture_sha256": fixture["sha256"], "samples": samples,
              "responses": responses, "sqlite_versions": versions}
    uri = database.resolve().as_uri() + "?mode=ro"
    with closing(sqlite3.connect(uri, uri=True)) as observer, repro.start(database) as server:
        def version():
            return observer.execute("PRAGMA data_version").fetchone()[0]

        versions.append(version())
        if trace:
            tracemalloc.start(1)
        samples["idle"] = repro.status_kib()
        responses.append(inspect_response(server, fixture))
        samples["cold_after_trim"] = trim()
        record["cold_owners"] = owner_inventory(metadata, trace)
        if trace:
            record["cold_join_trace"] = join_trace()
        samples["pre_intervention"] = trim()
        record["evicted"] = [] if arm == "control" else remove_observed_references(metadata)
        samples["post_intervention"] = trim()
        if trace:
            record["post_intervention_join_trace"] = join_trace()
        record["after_intervention_owners"] = owner_inventory(metadata, trace)
        versions.append(version())
        for _ in range(3):
            responses.append(inspect_response(server, fixture))
            versions.append(version())
        samples["warm_after_trim"] = trim()
        record["warm_owners"] = owner_inventory(metadata, trace)
        if trace:
            tracemalloc.stop()
    before = persisted_authority(source)
    after = persisted_authority(database)
    record["before"] = before
    record["after"] = after
    record["persisted_field_differences"] = field_differences(before, after)
    record["fixture_history_differences"] = field_differences(fixture["before"], before["history"])
    write_record(out / f"{arm}.json", "OWNER_RESULT", record)
    if (record["persisted_field_differences"] or record["fixture_history_differences"]
            or len(set(versions)) != 1 or len({row["response_sha256"] for row in responses}) != 1):
        raise ValueError("Inspect changed persisted state or returned inconsistent data")


def join_trace():
    snapshot = tracemalloc.take_snapshot()
    for entry in snapshot.statistics("lineno"):
        frame = entry.traceback[0]
        if frame.filename.endswith("/saved_v2_store.py") and frame.lineno == 213:
            return {"bytes": entry.size, "count": entry.count}
    return {"bytes": 0, "count": 0}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("arm", choices=("control", "drop", "traced-drop"))
    parser.add_argument("path", type=Path)
    args = parser.parse_args()
    run(args.path, args.arm)
