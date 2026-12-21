"""Bounded read-only processing of already authenticated L5 event lists.

Workers receive digests, owner, file identity and, for cross-week checks,
the frozen portfolio from the authenticated opening. They open their own
read-only connection, verify the bytes and run the same domain projection
as a sequential read. They never inherit a live SQLite connection or write.
"""

from concurrent.futures import ProcessPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from contextlib import closing
from dataclasses import dataclass
import multiprocessing
import os
import logging

from beta_engine.experiment_gen2.inspection_budget import reader_limit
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
    portfolio: object | None = None


@dataclass(frozen=True)
class _Read:
    run_id: str
    branch_id: str
    sink: _Sink
    native_qmain: object | None = None


def _worker(source, part):
    from beta_engine.experiment_gen2.edition_inspection import _Projection, _scan

    with closing(L5Store.inspection_reader(source.path, source.run_id, source.identity)) as store:
        reader = _Read(source.run_id, source.branch_id, _Sink(store), source.portfolio)
        projection = _Projection(reader, source.ids)
        # A physical segment is a hint, never permission to split a week.
        if not _scan(projection, part[1], require_boundary=part[0] != 0, private_process=True):
            return None
        store.assert_same_file()
        return os.getpid(), projection.rows


def _workers():
    return reader_limit()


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


def _payloads(chunks, pids):
    for item in chunks:
        if item is None:
            yield None
            return
        pid, rows = item
        pids.add(pid)
        yield rows


def _portfolio_parts(parts):
    """Split once between close operations, balancing non-marker events.

    A long preseason can have dozens of one-marker segments. Spawning
    readers for those alone adds startup and portfolio copies without
    dividing any match work. The estimates never authorize a boundary.
    """
    weights = [max(0, len(events) - 1) for _, events in parts]
    total = sum(weights)
    left = 0
    best = None
    for index, count in enumerate(weights[:-1], 1):
        left += count
        if left and left < total:
            score = abs(total - 2 * left)
            if best is None or score < best[0]:
                best = score, index
    if best is None:
        return None
    cut = best[1]
    return [
        (group[0][0], tuple(d for _, events in group for d in events))
        for group in (parts[:cut], parts[cut:])
    ]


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
    package = getattr(runtime, "native_qmain", None)
    portfolio = None
    if getattr(package, "cross_week", False):
        from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio

        if type(package) is not EntryPortfolio:
            return None
        parts = _portfolio_parts(parts)
        if not parts:
            return None
        # Both readers must fit. Each can hold a complete Qualification
        # and Main chain, so charge more than an ordinary weekly reader.
        if reader_limit(worker_mib=1536, reserve_mib=1024) < 2:
            return None
        portfolio = package
        workers = 2
    store = runtime.store
    source = _Source(store.path, runtime.run_id, runtime.branch_id, store.file_identity, ids, portfolio)
    return run_segments(source, parts, workers)


def run_segments(source, parts, workers):
    """No connection or live runtime crosses this boundary."""
    try:
        with ProcessPoolExecutor(max_workers=min(workers, len(parts)),
                                 mp_context=multiprocessing.get_context("spawn")) as pool:
            pids = set()
            chunks = pool.map(_worker, [source] * len(parts), parts)
            result = _collect(_payloads(chunks, pids))
            logging.getLogger(__name__).info(
                "Gen II closed prefix: requested=%d actual=%d segments=%d complete=%s",
                workers, len(pids), len(parts), result is not None,
            )
            return result
    except (BrokenProcessPool, OSError):
        # Resource limits can prevent child creation. Retry the full verification
        # serially. Domain, integrity and conflict errors are never partial hits.
        return None
