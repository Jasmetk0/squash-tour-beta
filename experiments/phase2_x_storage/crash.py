"""Deterministic process-death and transaction probes on private scratch stores.

Run as python -m experiments.phase2_x_storage.crash. Process kills leave the
OS and its page cache running. Errno probes throw in the writer at a hook,
without filling a disk or modifying any filesystem or SQLite settings globally.
"""
from contextlib import contextmanager
from dataclasses import dataclass
import errno
import json
import multiprocessing as mp
from pathlib import Path
import sqlite3
import tempfile

from .store import EMPTY, Conflict, Store, check, sha


def _blobs(*values):
    return {sha(value): value for value in values}


# A repeated match ID in a different source blob must not replace its ancestor.
_COMMON = b'{"shared":"X-D-1"}'
_INITIAL = _blobs(_COMMON, b'{"accepted":[{"match_id":"m","score":0}]}')
_SAVE = _blobs(_COMMON, b'{"accepted":[{"match_id":"m","score":1},{"match_id":"n"}]}',
               b'{"history":"closed"}')
_RIVAL = _blobs(b'{"other":"independent"}')
_PARTIAL = ("segment_create", "partial", "flush", "fsync")
_PACK = (*_PARTIAL, "published")
_DURABLE = ("commit", "ack", "reply")
_CATALOG = ("before_manifest", "manifest", "before_catalog", "catalog", "before_commit")
_TIMEOUT = 30


@dataclass(frozen=True)
class _State:
    root: str
    blobs: dict
    tables: tuple


def _tables(store):
    """Include every frame, manifest and receipt, catching unreferenced SQL rows."""
    return tuple(tuple(store.db.execute(query)) for query in (
        "SELECT * FROM frames ORDER BY id",
        "SELECT * FROM manifests ORDER BY id",
        "SELECT * FROM commits ORDER BY seq",
    ))


def _expect(store, state):
    check(store.head() == state.root, "unexpected head")
    check(store.verify(state.root) == len(state.blobs), "coverage")
    check({key: store.get(key) for key in store} == state.blobs, "hybrid history")
    check(_tables(store) == state.tables, "physical SQL state differs from control")


def _control(directory, mib):
    """Known uninterrupted receipts plus independent expected source bytes."""
    states = []
    blobs, parent = {}, EMPTY
    with Store(directory, segment_mib=mib) as store:
        for cmd, delta in (("initial", _INITIAL), ("save", _SAVE), ("rival", _RIVAL)):
            parent = store.put(cmd, parent, delta)
            blobs = blobs | delta
            state = _State(parent, blobs, _tables(store))
            _expect(store, state)
            states.append(state)
    return states


def _prepare(path, mib, before):
    with Store(path, segment_mib=mib) as store:
        check(store.put("initial", EMPTY, _INITIAL) == before.root, "setup")
        _expect(store, before)


def _receive(pipe):
    check(pipe.poll(_TIMEOUT), "child handshake timeout")
    return pipe.recv()


@contextmanager
def _worker(target, *args):
    ctx = mp.get_context("spawn")
    local, remote = ctx.Pipe()
    child = ctx.Process(target=target, args=(remote, *args))
    child.start()
    remote.close()
    try:
        yield child, local
    finally:
        if child.is_alive():
            child.kill()
        child.join(_TIMEOUT)
        local.close()
        check(not child.is_alive(), "child did not exit")
        child.close()


def _finished(process):
    process.join(_TIMEOUT)
    check(process.exitcode == 0, "child failed")


def _writer(pipe, directory, mib, parent, cut, error):
    def intercept(stage):
        if stage == cut:
            if error:
                raise OSError(error, "injected at " + stage)
            pipe.send(("paused", stage))
            check(_receive(pipe) == "continue", "unexpected release")

    try:
        with Store(directory, segment_mib=mib, hook=intercept) as store:
            result = store.put("save", parent, _SAVE)
            intercept("reply")  # put has actually returned to its caller
    except OSError as exc:
        if not error or error != exc.errno or exc.strerror != "injected at " + cut:
            raise
        pipe.send(("injected", exc.errno))
    else:
        pipe.send(("saved", result))


def _interrupt(path, mib, parent, stage, error):
    with _worker(_writer, path, mib, parent, stage, error) as (proc, pipe):
        signal = _receive(pipe)
        if error:
            check(signal == ("injected", error), "injection missed")
            _finished(proc)
        else:
            check(signal == ("paused", stage), "cut missed")
            proc.kill()
            proc.join(_TIMEOUT)
            check(proc.exitcode not in (0, None), "writer was not killed")


def _orphans(store):
    return sorted(Path(name).suffix for name in store.orphans())


def _case(path, mib, states, stage, error=None):
    before, after, _ = states
    _prepare(path, mib, before)
    _interrupt(path, mib, before.root, stage, error)
    committed = stage in _DURABLE
    expected = after if committed else before
    debris = []
    if mib and not committed and stage != "begin":
        debris = [".part" if stage in _PARTIAL else ".pack"]
    with Store(path, segment_mib=mib) as store:
        _expect(store, expected)
        found = _orphans(store)
        check(found == debris, "orphan report")
        # Same command always converges to the same receipt, even with lost ACK.
        for _ in range(2):
            check(store.put("save", before.root, _SAVE) == after.root, "retry changed receipt")
            _expect(store, after)
        check(_orphans(store) == [s for s in debris if s == ".part"], "orphan reuse")
    with Store(path, segment_mib=mib) as reopened:
        _expect(reopened, after)
    return {"cut": stage, "fault": errno.errorcode[error] if error else "kill",
            "expected": "after" if committed else "before",
            "verified": True, "orphans": found, "retry": "after"}


def _contender(pipe, path, mib, parent):
    with Store(path, segment_mib=mib) as store:
        # Force proof of real overlap before allowing the first writer to commit.
        store.db.execute("PRAGMA busy_timeout=0")
        try:
            store.put("rival", parent, _RIVAL)
        except sqlite3.OperationalError as exc:
            if exc.sqlite_errorcode != sqlite3.SQLITE_BUSY:
                raise
            pipe.send("busy")
        else:
            raise AssertionError("second writer escaped lock")
        check(_receive(pipe) == "retry", "retry order")
        try:
            store.put("rival", parent, _RIVAL)
        except Conflict:
            pipe.send("stale")
        else:
            raise AssertionError("stale CAS accepted")
        new_parent = _receive(pipe)
        check(store.put("save", parent, _SAVE) == new_parent, "lost receipt")
        pipe.send(store.put("rival", new_parent, _RIVAL))


def _concurrency(path, mib, states):
    """Two spawned writers, two independent WAL read transactions."""
    before, after, final = states
    _prepare(path, mib, before)
    with Store(path, segment_mib=mib) as first, Store(path, segment_mib=mib) as second:
        first.db.execute("BEGIN")
        _expect(first, before)
        with _worker(_writer, path, mib, before.root, "before_commit", None) as (a, pa):
            check(_receive(pa) == ("paused", "before_commit"), "writer order")
            _expect(second, before)
            with _worker(_contender, path, mib, before.root) as (b, pb):
                check(_receive(pb) == "busy", "writer overlap")
                pa.send("continue")
                check(_receive(pa) == ("saved", after.root), "winning receipt")
                _finished(a)
                _expect(first, before)
                second.db.execute("BEGIN")
                _expect(second, after)
                pb.send("retry")
                check(_receive(pb) == "stale", "stale CAS")
                pb.send(after.root)
                check(_receive(pb) == final.root, "rebased receipt")
                _finished(b)
        for reader, state in ((first, before), (second, after)):
            _expect(reader, state)
            reader.db.rollback()
            _expect(reader, final)
        check(first.put("save", before.root, _SAVE) == after.root, "historical retry")
        try:
            first.put("save", before.root, _RIVAL)
        except Conflict:
            pass
        else:
            raise AssertionError("command reused with different body")
        _expect(first, final)
        check(not _orphans(first), "unexpected contention debris")
    return {"overlap": "SQLITE_BUSY", "stale": "conflict", "rebased": "verified",
            "readers": ["before", "after"], "fresh": "final", "old_retry": "after"}


def run():
    report = {}
    with tempfile.TemporaryDirectory(prefix="x-crash-") as tmp:
        for mib in (0, 16):
            path = Path(tmp) / str(mib)
            states = _control(path / "control", mib)
            stages = ("begin", *(_PACK if mib else ()), *_CATALOG, *_DURABLE)
            probes = [(stage, None) for stage in stages]
            probes.extend((("partial" if mib else "manifest", errno.ENOSPC),
                           ("fsync" if mib else "before_commit", errno.EIO),
                           ("commit", errno.EIO)))
            cases = [_case(path / str(i), mib, states, stage, error)
                     for i, (stage, error) in enumerate(probes)]
            report["pack16" if mib else "sqlite"] = {
                "roots": [state.root for state in states],
                "cases": cases, "concurrent": _concurrency(path / "race", mib, states)}
    return report


if __name__ == "__main__":
    print(json.dumps(run(), indent=2))
