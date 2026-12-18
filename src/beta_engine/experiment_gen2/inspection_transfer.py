"""Private, one-use handoff between two complete Admin reads around one Save.

Never transfer live rows, partial weeks, a response, or a verification status.
The next caller must independently verify the current directory and every body.
"""
from __future__ import annotations

import asyncio
from contextlib import contextmanager


def _owner(rt):
    return rt.store.db, rt.store.file_identity, rt.run_id, rt.pointer_id, rt.branch_id


def _roots(rt):
    return rt.closed["tour.editions"].root, rt.closed["cp.events"].root


def _clean(rt):
    return not (rt.store.db.in_transaction or rt.pending or rt.sink.pending)


class PendingScan:
    """Follow successful owner-thread appends only during the parallel read."""

    def __init__(self, rt):
        self.owner = _owner(rt)
        self.closed = rt.closed
        self.roots = _roots(rt)
        self.head = rt.head_id, rt.head_root
        self.changes = rt.store.db.total_changes

    def matches(self, rt):
        return (self.closed is rt.closed and self.owner == _owner(rt)
                and self.changes == rt.store.db.total_changes and not rt.store.db.in_transaction)

    def saved_child(self, rt):
        if not self.matches(rt) or not _clean(rt) or self.roots != _roots(rt):
            return False
        if rt.head_id == self.head[0]:
            return False
        header = rt.store.read_header(rt.run_id, rt.head_id, rt.head_root)
        return (header["kind"] == "calendar_tour_authority"
                and header["branch_id"] == rt.pointer_id
                and header["sporting_branch_id"] == rt.branch_id
                and (header["parent_revision_id"], header["parent_root"]) == self.head)


@contextmanager
def observe(reader, rt):
    """The Admin lock admits one scan. A failed/interrupted append breaks the chain."""
    scan = PendingScan(rt)
    reader.scanning = scan
    try:
        yield scan
    finally:
        reader.scanning = None


class SavedRows:
    def __init__(self, scan, token, editions, events, rows):
        self.scan, self.token = scan, token
        self.editions, self.events, self.rows = editions, events, rows

    async def verify(self, rt, token, editions, events, check):
        # The current request has already authenticated both directories and
        # the Edition bodies. Do not retain a second copy of the large events.
        if (self.token != token or self.editions != editions or self.events != events
                or not self.scan.saved_child(rt)):
            return None
        for digest in events:
            rt.store.get_blob(digest)
            await asyncio.sleep(0)
            check()
        if not self.scan.saved_child(rt):
            return None
        return self.rows
