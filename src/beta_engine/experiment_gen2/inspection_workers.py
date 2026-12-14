"""Bounded read-only processing of already authenticated L5 event lists.

Workers receive only digests, owner and file identity. They open their own
read-only connection, verify the bytes and run the same domain projection
as a sequential read. They never inherit a live SQLite connection or write.
"""

from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import closing
from dataclasses import dataclass
import multiprocessing
import os

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import _Sink


@dataclass(frozen=True)
class _Source:
    path: str
    run_id: str
    branch_id: str
    identity: tuple
    ids: dict


@dataclass(frozen=True)
class _Read:
    run_id: str
    branch_id: str
    sink: _Sink


def _worker(source, part):
    from beta_engine.experiment_gen2.edition_inspection import _Projection, _scan

    with closing(L5Store.inspection_reader(source.path, source.run_id, source.identity)) as store:
        reader = _Read(source.run_id, source.branch_id, _Sink(store))
        projection = _Projection(reader, source.ids)
        # A physical segment is a hint, never permission to split a week.
        if not _scan(projection, part[1], require_boundary=part[0] != 0):
            return None
        store.assert_same_file()
        return projection.rows


def _workers():
    if multiprocessing.current_process().daemon:
        return 1
    cpus = len(os.sched_getaffinity(0)) if hasattr(os, "sched_getaffinity") else os.cpu_count()
    return min(4, cpus or 1)


def _segments(runtime, events):
    seq = runtime.closed["cp.events"]
    parts = []
    offset = 0
    for digest in seq.segments(runtime.sink):
        row = runtime.sink.get_json(digest)
        seq._check_segment(row)
        values = tuple(row["elements"])
        if row["start"] != offset or values != events[offset:offset + len(values)]:
            raise G2IntegrityError("Inspection segments differ from authenticated events")
        if values:
            parts.append((offset, values))
        offset += len(values)
    if offset != len(events):
        raise G2IntegrityError("Inspection segments do not cover the closed prefix")
    return parts


def _collect(chunks):
    result = {}
    for chunk in chunks:
        if chunk is None:
            return None
        if result.keys() & chunk.keys():
            raise G2IntegrityError("Duplicated closed tournament evidence")
        result.update(chunk)
    return result


def parallel_rows(runtime, ids, events):
    """Use only the full clean prefix. Drafts and incremental tails stay in-process."""
    if len(events) < 24 or runtime.sink.pending or len(events) != runtime.closed["cp.events"].base:
        return None
    workers = _workers()
    if workers < 2:
        return None
    parts = _segments(runtime, events)
    if len(parts) < 3:
        return None
    store = runtime.store
    source = _Source(store.path, runtime.run_id, runtime.branch_id, store.file_identity, ids)
    try:
        with ProcessPoolExecutor(max_workers=min(workers, len(parts)),
                                 mp_context=multiprocessing.get_context("spawn")) as pool:
            return _collect(pool.map(_worker, [source] * len(parts), parts))
    except (BrokenProcessPool, OSError):
        # Resource limits can prevent child creation. Retry the full verification
        # serially. Domain, integrity and conflict errors are never partial hits.
        return None
