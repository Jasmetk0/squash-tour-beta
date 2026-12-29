"""Observe authenticated checkpoint reads and re-encodings in one offline Restore.

Run in a fresh process with the native writer and process-local verified heads.
This diagnostic hashes every encoded event again. Use the plain recovery worker
with --restore-phases for latency comparisons. No raw event leaves the worker.
"""

import argparse
import hashlib
import json
import os
import time
from collections import Counter
from contextlib import ExitStack
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from tools import bench_gen2_recovery as recovery
from tools.gen2_benchmark_memory import current_rss_kib, peak_rss_kib


def _check_window(expected, read, encoded, events, previous):
    if read != expected or encoded != expected or len(events) != len(expected):
        raise ValueError(
            "Read order, event count or re-encoded bytes differ from the checkpoint"
        )
    if previous is not None and any(
        item is not previous[0].get(digest)
        for digest, item in zip(expected, events, strict=True)
    ):
        raise ValueError("Restore did not adopt the models it just verified")


def _check_phases(rows):
    positions = [i for i, row in enumerate(rows) if row["restore"]]
    if len(positions) != 1 or not 0 < positions[0] < len(rows) - 1:
        raise ValueError("Expected ancestor verification, adoption and reopen")
    i = positions[0]
    first, adopt, fresh = rows[i - 1 : i + 2]
    for key in (
        "owner",
        "pointer",
        "before_position",
        "events",
        "reads_sha256",
        "encoded_sha256",
    ):
        if first[key] != adopt[key] or adopt[key] != fresh[key]:
            raise ValueError(f"Different checkpoint {key} after Restore")
    if (
        not first["borrowed"]
        or adopt["borrowed"]
        or fresh["borrowed"]
        or not adopt["events"]
    ):
        raise ValueError(
            "Expected a non-empty window and a disposable verification reader"
        )
    for row in (first, adopt, fresh):
        parsed = 0 if row is adopt else row["events"]
        if (
            row["extra"].get("decoded_events", 0) != parsed
            or row["predecoded"] != row["events"] - parsed
        ):
            raise ValueError("Unexpected event validation count")


def _stamp():
    return time.perf_counter(), time.process_time(), current_rss_kib(), peak_rss_kib()


def observe(source, *, age, fork=False):
    recovery.bench.configure_benchmark_runtime()
    from beta_engine.experiment_gen2 import (
        archive_facts,
        history_lookup,
        runtime_l5,
        verified_heads,
    )
    from beta_engine.experiment_gen2.l5store import L5Store
    from beta_engine.experiment_gen2.runtime_l5 import L5Runtime

    if verified_heads.mode() != "process":
        raise ValueError("Select the process-local verified heads mode")
    checks = []
    active = None
    load, write = L5Runtime._decode_cp, L5Runtime._decoded_event_bytes
    read, note = L5Store._read_blob_body, L5Store._note_proof
    parse, prove = (
        history_lookup.decode_checkpoint_event,
        archive_facts.ArchiveFacts.prove_row,
    )

    def measure(rt, manifest, part):
        nonlocal active
        if active is not None or rt._native_writer is None:
            raise ValueError(
                "Expected one local checkpoint reader and the native writer"
            )
        ids = list(part["window"])
        cache, previous = rt.store.archive_facts, rt._decoded_before
        known = cache._packed if cache is not None else {}
        packed = {d: known[d] for d in ids if d in known}
        row = {
            "owner": rt.branch_id,
            "pointer": rt.pointer_id,
            "before_position": part["base"],
            "restore": previous is not None,
            "borrowed": bool(rt.borrows_heap),
            "events": len(ids),
            "predecoded": sum(d in previous[0] for d in ids)
            if previous is not None
            else 0,
            "previous_packed": sum(d in packed for d in ids),
            "facts": cache is not None,
            "verify": cache.verify if cache is not None else None,
            "notes_proofs": rt.store._notes_proofs(),
        }
        readings, encoded, counts = [], [], Counter()
        start = Counter(rt.store.counters.as_dict())
        active = SimpleNamespace(
            ids=frozenset(ids),
            readings=readings,
            encoded=encoded,
            counts=counts,
            packed=packed,
        )
        wall, cpu, rss, peak = _stamp()
        try:
            cp = load(rt, manifest, part)
        finally:
            active = None
        end, total, current, high = _stamp()
        _check_window(ids, readings, encoded, cp.events, previous)
        row.update(
            wall=end - wall,
            cpu=total - cpu,
            rss_before=rss,
            peak_before=peak,
            rss_after=current,
            peak_after=high,
            extra=dict(counts),
            counters=dict(Counter(rt.store.counters.as_dict()) - start),
            reads_sha256=hashlib.sha256(json.dumps(readings).encode()).hexdigest(),
            encoded_sha256=hashlib.sha256(json.dumps(encoded).encode()).hexdigest(),
        )
        checks.append(row)
        return cp

    def body(store, digest):
        data = read(store, digest)
        if active is not None and digest in active.ids:
            active.readings.append(digest)
            active.counts["packed_bytes"] += len(data)
        return data

    def noted(store, digest, packed):
        if active is not None and digest in active.ids:
            active.counts["noted"] += 1
            if active.packed.get(digest) == packed:
                active.counts["same_packed"] += 1
        return note(store, digest, packed)

    def observe_proof(facts, store, digest):
        if active is not None and digest in active.ids:
            active.counts["proof_reads"] += 1
        return prove(facts, store, digest)

    def timed(label, method):
        def measured(*args, **kwargs):
            if active is None:
                return method(*args, **kwargs)
            wall, cpu = time.perf_counter_ns(), time.process_time_ns()
            result = method(*args, **kwargs)
            end, total = time.perf_counter_ns(), time.process_time_ns()
            counts = active.counts
            counts[label + "_wall_ns"] += end - wall
            counts[label + "_cpu_ns"] += total - cpu
            if label == "writer":
                active.encoded.append(hashlib.sha256(result).hexdigest())
                counts["extra_hash_cpu_ns"] += time.process_time_ns() - total
                counts["encoded_bytes"] += len(result)
            else:
                counts["decoded_events"] += 1
            return result

        return measured

    args = argparse.Namespace(
        source=source, mode="time", age=age, fork=fork, replay=False, keep=None
    )
    with ExitStack() as stack:
        for obj, name, observer in (
            (L5Runtime, "_decode_cp", measure),
            (L5Store, "_read_blob_body", body),
            (L5Store, "_note_proof", noted),
            (L5Runtime, "_decoded_event_bytes", timed("writer", write)),
            (history_lookup, "decode_checkpoint_event", timed("parse", parse)),
            (archive_facts.ArchiveFacts, "prove_row", observe_proof),
        ):
            stack.enter_context(patch.object(obj, name, observer))
        report = recovery._worker(args)
    _check_phases(checks)
    return {
        "report": report,
        "checks": checks,
        "fork": fork,
        "mode": verified_heads.mode(),
        "age": age,
        "affinity": sorted(os.sched_getaffinity(0))
        if hasattr(os, "sched_getaffinity")
        else None,
        "runtime_sha256": hashlib.sha256(
            Path(runtime_l5.__file__).read_bytes()
        ).hexdigest(),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--age", type=int, default=9)
    parser.add_argument("--fork", action="store_true")
    print(json.dumps(observe(**vars(parser.parse_args())), sort_keys=True))
