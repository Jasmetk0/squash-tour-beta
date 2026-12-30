"""Companion read-only page-cache probe, independent of timed sqlite3 cursors.

Replay the two single-row SELECTs observed on a verified SQLite detail path.
Use only our freshly created database and the SQLite shipped with this Python.
Never peek inside a Python Connection or share handles between libraries.
"""
from contextlib import contextmanager
import ctypes as c
from ctypes.util import find_library
import json
import os
from pathlib import Path
import sqlite3
import sys
import tempfile

from . import snapshot
from .store import EMPTY, Store, check, sha

HIT, MISS = 7, 8  # SQLITE_DBSTATUS_CACHE_HIT / CACHE_MISS
ROW, DONE = 100, 101


def api():
    path = (str(Path(sys.base_prefix) / "DLLs" / "sqlite3.dll")
            if os.name == "nt" else find_library("sqlite3"))
    check(path, "SQLite C library unavailable")
    lib = c.CDLL(path)
    ptr, text, integer = c.c_void_p, c.c_char_p, c.c_int
    out, number = c.POINTER(ptr), c.POINTER(integer)
    signatures = {
        "libversion": (text,),
        "open_v2": (integer, text, out, integer, text),
        "close": (integer, ptr),
        "prepare_v2": (integer, ptr, text, integer, out, ptr),
        "step": (integer, ptr),
        "column_blob": (ptr, ptr, integer),
        "column_bytes": (integer, ptr, integer),
        "finalize": (integer, ptr),
        "db_status": (integer, ptr, integer, number, number, integer),
    }
    for name, (returns, *args) in signatures.items():
        fn = getattr(lib, "sqlite3_" + name)
        fn.restype, fn.argtypes = returns, args
    check(lib.sqlite3_libversion().decode() == sqlite3.sqlite_version, "SQLite version mismatch")
    return lib


@contextmanager
def _reader(path):
    lib = api()
    handle = c.c_void_p()
    try:
        # SQLITE_OPEN_READONLY, default VFS. The laboratory writer is closed.
        check(lib.sqlite3_open_v2(str(path.resolve()).encode(), c.byref(handle), 1, None) == 0,
              "cannot open page probe")
        yield lib, handle
    finally:
        if handle:
            check(lib.sqlite3_close(handle) == 0, "probe close")


def _counts(lib, handle):
    result = []
    for metric in (HIT, MISS):
        count, high = c.c_int(), c.c_int()
        check(lib.sqlite3_db_status(handle, metric, c.byref(count), c.byref(high), 0) == 0,
              "cache counter unavailable")
        result.append(count.value)
    return result


def _select(lib, handle, sql):
    statement = c.c_void_p()
    check(sql.startswith(("SELECT layout FROM manifests WHERE id=",
                          "SELECT body FROM frames WHERE id=")), "unexpected statement")
    check(lib.sqlite3_prepare_v2(handle, sql.encode(), -1, c.byref(statement), None) == 0,
          "prepare SELECT")
    try:
        check(lib.sqlite3_step(statement) == ROW, "missing row")
        address = lib.sqlite3_column_blob(statement, 0)
        size = lib.sqlite3_column_bytes(statement, 0)
        check(address and 0 < size <= 130 << 20, "invalid body")
        result = c.string_at(address, size)
        check(lib.sqlite3_step(statement) == DONE, "ambiguous result")
        return result
    finally:
        check(lib.sqlite3_finalize(statement) == 0, "SELECT failed")


def probe(path, pin, samples):
    """Trace exact requests and compare every returned layout and compressed body."""
    traces = []
    with Store(path) as source:
        source.verify(pin)
        for key, mid in samples:
            sql = []
            source.db.set_trace_callback(sql.append)
            try:
                source.detail(key, mid)
            finally:
                source.db.set_trace_callback(None)
            check(len(sql) == 2, "expected layout and body")
            groups = source._layout(key)[3]
            packed, = [ref[2] for ref, entries in groups if any(e[0] == mid for e in entries)]
            traces.append([(sql[0], source.pins[key]), (sql[1], packed)])
    with _reader(path / "index.sqlite") as db:
        series = []
        for _ in range(2):
            before = _counts(*db)
            for pair in traces:
                for sql, digest in pair:
                    check(sha(_select(*db, sql)) == digest, "different physical read")
            after = _counts(*db)
            series.append(dict(statements=2 * len(samples), hits=after[0] - before[0],
                               misses=after[1] - before[1]))
    return dict(first=series[0], repeated=series[1])


def main():
    from .corpus import generate
    from .bench import memory
    from .__main__ import _git

    check(memory()[1] >= 1 << 30, "memory pressure")
    with tempfile.TemporaryDirectory(prefix="x-pages-") as work:
        root = Path(work)
        case = generate(root, 61)
        blobs, _, inventory = snapshot.extract(case)
        view = next(v for v in case.views if v["revision"] == "x-published")
        samples = [(m["digest"], m["mid"]) for m in view["matches"]]
        result = dict(git=_git("rev-parse", "HEAD"), tree=_git("rev-parse", "HEAD^{tree}"),
                      dirty=bool(_git("status", "--porcelain", "--untracked-files=all")),
                      command="python -m experiments.phase2_x_storage.page_probe",
                      physical_input_sha256=inventory["physical_input_sha256"],
                      sqlite=sqlite3.sqlite_version, weeks=61, matches=len(samples),
                      scope="Fresh connection and immediate repeat in Saved order. Cache misses are not device reads.")
        for width in (0, 1, 2, 4, 8):
            path = root / str(width)
            with Store(path, width=width) as writer:
                pin = writer.put("corpus", EMPTY, blobs)
                result["page_size"] = writer.db.execute("PRAGMA page_size").fetchone()[0]
                result["cache_size"] = writer.db.execute("PRAGMA cache_size").fetchone()[0]
            result[f"sql-{width}"] = probe(path, pin, samples)
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
