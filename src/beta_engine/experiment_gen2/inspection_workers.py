"""Bounded read-only processing of already authenticated L5 event lists.

Workers receive digests, owner, file identity and, for cross-week checks,
the frozen portfolio from the authenticated opening. They open their own
read-only connection, verify the bytes and run the same domain projection
as a sequential read. They never inherit a live SQLite connection or write.
"""

from concurrent.futures import ProcessPoolExecutor, wait
from concurrent.futures.process import BrokenProcessPool
from contextlib import closing
from dataclasses import dataclass, field
import multiprocessing
import os
import logging

from beta_engine.experiment_gen2.finals_ahead import give_way
from beta_engine.experiment_gen2.inspection_budget import (
    STALL_SECONDS,
    end_readers,
    end_with_parent,
    held_mib,
    helpers_stalled,
    other_helpers,
    reader_limit,
)
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.experiment_gen2.runtime_l5 import _Sink

# Opt-in: divide a cross-week career among more than two readers.
FINE_FLAG = "SQUASH_GEN2_INSPECTION_FINE_PARTS"
TREE_MIB = 8192
PARENT_GROWTH_MIB = 256
WEEKLY_MIB = 1280  # an ordinary weekly reader, as reader_limit() budgets it
CHAIN_MIB = 1920  # measured at the end of a second FAX season: about 1,880 MiB per reader
POLL_SECONDS = 1.0
# A reader first imports the whole engine, which takes as long as reading about 40 matches.
FEW_MATCHES = 64
_progress = None  # in a reader: the counter it shares with the parent


@dataclass(frozen=True)
class _Source:
    path: str
    run_id: str
    branch_id: str
    identity: tuple
    ids: dict
    portfolio: object | None = None
    # The sporting stream whose arithmetic the career was played with. No default, so no reader can forget it.
    stream: object | None = field(kw_only=True)


@dataclass(frozen=True)
class _Read:
    run_id: str
    branch_id: str
    sink: _Sink
    native_qmain: object | None = None
    stream: object | None = field(kw_only=True)


def _begin(progress):
    global _progress
    end_with_parent()
    _progress = progress
    _tick()


def _tick():
    # Readers may overwrite each other's step. The parent only looks for a change.
    if _progress is not None:
        _progress.value += 1


def _counted(events):
    for event in events:
        _tick()
        yield event


def _worker(source, part):
    from beta_engine.experiment_gen2.edition_inspection import _Projection, _scan

    with closing(L5Store.inspection_reader(source.path, source.run_id, source.identity)) as store:
        reader = _Read(source.run_id, source.branch_id, _Sink(store), source.portfolio, stream=source.stream)
        projection = _Projection(reader, source.ids)
        # A physical segment is a hint, never permission to split a week.
        if not _scan(projection, _counted(part[1]), require_boundary=part[0] != 0, private_process=True):
            return None
        store.assert_same_file()
        _tick()
        return os.getpid(), projection.rows


def _tree_room(reader_mib):
    """How many readers fit beside this process and its known helpers, None if unknown.

    ``reader_limit`` knows the free memory of the machine. This is the other
    limit: a long career itself may already hold most of what the tree is allowed.
    """
    held = held_mib()
    return None if held is None else max(0, TREE_MIB - PARENT_GROWTH_MIB - held) // reader_mib


def _workers():
    room = _tree_room(WEEKLY_MIB)
    return reader_limit() if room is None else max(1, min(reader_limit(), room))


def _keyed_segments(runtime, events):
    """Every authenticated segment as ``(start, digests, keys)``, checked against the prefix."""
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
            parts.append((offset, values, row.get("keys", ())))
        offset += len(values)
    if offset != len(events):
        raise G2IntegrityError("Inspection segments do not cover the closed prefix")
    return parts


def few_matches(parts):
    """Whether this process reads ``(start, digests, keys)`` sooner than readers start.

    Counts of events say little: every week has its marker, played or not. The
    keys are hints for the time only. Without them a close of several events
    may hold any number of matches.
    """
    played = sum(key.startswith("match:") for _, _, keys in parts for key in keys)
    return played < FEW_MATCHES and (played > 0 or all(len(values) < 2 for _, values, _ in parts))


def _segments(runtime, events):
    return [(start, values) for start, values, _ in _keyed_segments(runtime, events)]


def reader_parts(runtime, events):
    """The same parts, or none where readers are not worth their start."""
    return () if few_matches(_keyed_segments(runtime, events)) else _segments(runtime, events)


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


def _fine_parts(parts, readers):
    """Whole close operations again, in several groups per reader and with the largest first.

    One long feeder chain keeps a reader busy much longer than a week. Small
    groups let the others take over the rest meanwhile.
    """
    weights = [max(0, len(events) - 1) for _, events in parts]
    goal = sum(weights) / (3 * readers)
    groups, group, load = [], [], 0  # (load, closes)
    for part, weight in zip(parts, weights, strict=True):
        if weight and load and load + weight > goal:
            groups.append((load, group))
            group, load = [], 0
        group.append(part)
        load += weight
    groups.append((load, group))
    groups.sort(key=lambda item: item[0], reverse=True)
    return [(group[0][0], tuple(d for _, events in group for d in events)) for _, group in groups]


def _fine_readers():
    """More than two readers only while parent and readers together fit into 8 GiB."""
    if os.environ.get(FINE_FLAG) != "1" or other_helpers():
        return 2  # other children, such as slot workers, already use the budget
    room = _tree_room(CHAIN_MIB)
    if room is None:
        return 2
    return max(2, min(reader_limit(worker_mib=CHAIN_MIB, reserve_mib=768), room))


def parallel_rows(runtime, ids, events):
    """Use only the full clean prefix. Drafts and incremental tails stay in-process."""
    if len(events) < 24 or runtime.sink.pending or len(events) != runtime.closed["cp.events"].base:
        return None
    give_way(runtime.store)
    if _workers() < 2:
        return None
    return segment_rows(runtime, ids, reader_parts(runtime, events))


def segment_rows(runtime, ids, parts):
    """The same bounded readers over whole Saved segments, each starting at a week boundary."""
    if len(parts) < 3 or runtime.sink.pending or sum(len(values) for _, values in parts) < 24:
        return None
    if runtime.store.read_trace is not None:
        # A proof of one projection must include every read. Other connections
        # cannot contribute their authenticated rows to this store's trace.
        return None
    give_way(runtime.store)
    workers = _workers()
    if workers < 2:
        return None
    package = getattr(runtime, "native_qmain", None)
    portfolio = None
    if getattr(package, "cross_week", False):
        from beta_engine.experiment_gen2.native_entry_portfolio import EntryPortfolio

        if type(package) is not EntryPortfolio:
            return None
        readers = _fine_readers()
        halves = _portfolio_parts(parts)
        if not halves:
            return None
        parts = _fine_parts(parts, readers) if readers > 2 else halves
        # Both readers must fit. Each can hold a complete Qualification
        # and Main chain, so charge more than an ordinary weekly reader.
        room = _tree_room(CHAIN_MIB)
        if reader_limit(worker_mib=1536, reserve_mib=768) < 2 or (room is not None and room < 2):
            return None
        portfolio = package
        workers = readers
    store = runtime.store
    from beta_engine.experiment_gen2.edition_inspection import sporting_stream

    source = _Source(store.path, runtime.run_id, runtime.branch_id, store.file_identity, ids, portfolio,
                     stream=sporting_stream(runtime))
    return run_segments(source, parts, workers)


def _answers(reads, progress):
    """The results in the given order, only while the readers make progress.

    Quiet polls count instead of a clock, so a computer that slept meanwhile
    does not look like a stuck reader.
    """
    seen, quiet = progress.value, 0
    for future in reads:
        while not wait((future,), timeout=POLL_SECONDS).done:
            now = progress.value
            seen, quiet = now, quiet + 1 if now == seen else 0
            if quiet * POLL_SECONDS >= STALL_SECONDS:
                helpers_stalled()
                raise BrokenProcessPool("Gen II history readers made no progress")
        quiet = 0
        yield future.result()


def run_segments(source, parts, workers):
    """No connection or live runtime crosses this boundary.

    Parts start in the given order. Their results count in ledger order, so the
    earliest incomplete or failing part decides, whichever reader ends first.
    """
    context = multiprocessing.get_context("spawn")
    try:
        progress = context.RawValue("Q", 0)
        with ProcessPoolExecutor(max_workers=min(workers, len(parts)), mp_context=context,
                                 initializer=_begin, initargs=(progress,)) as pool:
            pids = set()
            try:
                reads = [(part[0], pool.submit(_worker, source, part)) for part in parts]
                reads.sort(key=lambda read: read[0])
                result = _collect(_payloads(_answers([future for _, future in reads], progress), pids))
            finally:
                # Whatever the outcome, no reader has anything left to tell. A stuck
                # one would otherwise hold the end of this block.
                end_readers(pool)
            logging.getLogger(__name__).info(
                "Gen II closed prefix: requested=%d actual=%d segments=%d complete=%s",
                workers, len(pids), len(parts), result is not None,
            )
            return result
    except (BrokenProcessPool, OSError) as failure:
        # Resource limits can prevent child creation, and a child can die or hang.
        # Retry the full verification serially. Domain, integrity and conflict
        # errors are never partial hits.
        logging.getLogger(__name__).warning(
            "Gen II history readers stopped, reading in this process: %s", type(failure).__name__)
        return None
