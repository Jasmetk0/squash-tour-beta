"""Experimental byte-identical replay-only memo for an L5 inspection reader.

Only a strictly inflated and digest-checked blob can enter. Every retrieval
still selects the real SQLite body and compares its exact compressed bytes.
No component, typed model, ancestry or replay proof is cached, and no caller
can share the memo across a writer or across a read transaction.
"""

from collections import OrderedDict
from contextlib import contextmanager
from sys import getsizeof


@contextmanager
def memoized_replay_blobs(store, *, max_bytes=32 * 1024 * 1024, max_entries=512):
    """Use only on a fresh query-only store, for one known read transaction."""
    if type(max_bytes) is not int or not 1 <= max_bytes <= 64 * 1024 * 1024:
        raise ValueError("The replay memo must have a small explicit byte bound")
    if type(max_entries) is not int or not 1 <= max_entries <= 1024:
        raise ValueError("The replay memo must have a small explicit entry bound")
    if store.db.execute("PRAGMA query_only").fetchone() != (1,) or "_inflate" in vars(
        store
    ):
        raise ValueError("Replay memo requires a fresh query-only L5 reader")

    original = store._inflate
    entries = OrderedDict()
    report = {"hits": 0, "misses": 0, "peak_bytes": 0, "peak_entries": 0}
    size = 0

    def _checked_memo(digest, body):
        nonlocal size
        # The benchmark opens just one read transaction. Outside it never
        # validate via the memo, even if a caller mistakenly reuses the reader.
        if not store.db.in_transaction:
            entries.clear()
            size = 0
            return original(digest, body)
        former = entries.get(digest)
        if former is not None and former[0] == body:
            entries.move_to_end(digest)
            report["hits"] += 1
            # Keep the existing counters logical. Use this report for avoided
            # inflates rather than redefining existing per-blob telemetry.
            store.counters.blobs_read += 1
            store.counters.bytes_read += former[2]
            return former[1]
        report["misses"] += 1
        read_before = store.counters.bytes_read
        text = original(digest, body)  # all canonical codec/digest checks
        raw_size = store.counters.bytes_read - read_before
        if former is not None:
            entries.pop(digest)
            size -= former[3]
        charge = getsizeof(digest) + getsizeof(body) + getsizeof(text) + 256
        if charge <= max_bytes:
            while entries and (
                size + charge > max_bytes or len(entries) >= max_entries
            ):
                _, row = entries.popitem(last=False)
                size -= row[3]
            size += charge
            entries[digest] = (body, text, raw_size, charge)
            report["peak_bytes"] = max(report["peak_bytes"], size)
            report["peak_entries"] = max(report["peak_entries"], len(entries))
        return text

    try:
        # Keep the memo tied to the exact read transaction, without asking
        # callers to preserve a custom context when a retry commits/rolls back.
        # No later transaction may reuse entries after COMMIT/ROLLBACK.
        def trace(sql):
            nonlocal size
            if (
                sql.lstrip()
                .upper()
                .startswith(
                    ("BEGIN", "COMMIT", "ROLLBACK", "END", "SAVEPOINT", "RELEASE")
                )
            ):
                entries.clear()
                size = 0

        store.db.set_trace_callback(trace)
        store._inflate = _checked_memo
        yield report
    finally:
        if "_inflate" in vars(store):
            del store._inflate
        store.db.set_trace_callback(None)
        entries.clear()
