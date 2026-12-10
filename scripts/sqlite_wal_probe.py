"""Physical SQLite/WAL persistence probe for one diagnostic process.

Used by scripts/profile_w16_sqlite_wal.py; diagnostic only, never imported by
the engine, pytest or CI. See docs/SQLITE_WAL_PHYSICAL_PERSISTENCE_V1.md.

Observation only: it never changes SQL, PRAGMAs, transaction boundaries or
payloads. Installed in the measured process before the production app is
created. Records, per SQLite transaction of the production engine:

* thread, request label, BEGIN kind, writer-lock wait (BEGIN IMMEDIATE) and
  hold time (lock acquired -> COMMIT/ROLLBACK returned);
* SQL statement counts per (verb, table), executemany rows, bound parameter
  bytes (lengths only, never values) and cumulative statement time;
* Session.flush time inside the transaction;
* the COMMIT call itself, WAL frames appended by it (from the wal-index
  header in -shm, read without a lock), frames backfilled into the main DB
  during the same call (wal_autocheckpoint runs inside COMMIT), WAL/DB file
  size, and the committing thread's /proc I/O delta;
* optionally (PROBE_FRAMES=1) the page numbers of those frames: distinct
  pages, pages beyond the pre-commit DB size (new), pages already present
  earlier in the same WAL generation (re-written), and optionally
  (PROBE_FRAME_HASH=1) whether a frame's page bytes equal the previous
  version of that page (identical re-write);
* optionally (PROBE_DBSTAT=1) the owning table/index of each written page,
  via a separate read-only connection's dbstat after the commit.
"""
from __future__ import annotations

import collections
import hashlib
import json
import os
import re
import struct
import threading
import time
from pathlib import Path

LABEL = {"value": "startup"}
TXNS: list[dict] = []
_STATE: dict[int, dict] = {}
_LOCK = threading.Lock()
DB_PATH: dict[str, Path | None] = {"path": None}
STREAM: dict = {"file": None}
FRAMES = os.environ.get("PROBE_FRAMES") == "1"
FRAME_HASH = os.environ.get("PROBE_FRAME_HASH") == "1"
DBSTAT = os.environ.get("PROBE_DBSTAT") == "1"
_WAL_SEEN: dict[tuple, dict[int, str | None]] = {}

_VERB = re.compile(r"^\s*(\w+)", re.S)
_TABLE = re.compile(r"\b(?:INTO|UPDATE|FROM|DELETE\s+FROM)\s+\"?(\w+)", re.I)


def set_label(label: str) -> None:
    LABEL["value"] = label


def thread_io() -> dict:
    out = {}
    try:
        for line in Path("/proc/thread-self/io").read_text().splitlines():
            key, _, value = line.partition(":")
            out[key] = int(value)
    except OSError:
        pass
    return out


def process_io() -> dict:
    out = {}
    try:
        for line in Path("/proc/self/io").read_text().splitlines():
            key, _, value = line.partition(":")
            out[key] = int(value)
    except OSError:
        pass
    return out


def shm_header(db: Path) -> dict | None:
    """wal-index header (native byte order) + checkpoint info, lock-free read."""
    shm = Path(str(db) + "-shm")
    try:
        with shm.open("rb") as stream:
            raw = stream.read(136)
    except OSError:
        return None
    if len(raw) < 136:
        return None
    first, second = raw[0:48], raw[48:96]
    (iversion, _u, ichange, isinit, _be, szpage, mxframe, npage,
     _fc1, _fc2, salt1, salt2, _c1, _c2) = struct.unpack("<IIIBBHII2I2I2I", first)
    nbackfill = struct.unpack_from("<I", raw, 96)[0]
    readmarks = list(struct.unpack_from("<5I", raw, 100))
    nbackfill_attempted = struct.unpack_from("<I", raw, 128)[0]
    return {"consistent": first == second, "change": ichange, "page_size": szpage or 65536,
            "mx_frame": mxframe, "db_pages": npage, "salt": (salt1, salt2),
            "n_backfill": nbackfill, "n_backfill_attempted": nbackfill_attempted,
            "read_marks": readmarks}


def file_sizes(db: Path) -> dict:
    wal = Path(str(db) + "-wal")
    return {"db_bytes": db.stat().st_size if db.exists() else None,
            "wal_bytes": wal.stat().st_size if wal.exists() else 0}


def wal_frames(db: Path, first: int, last: int, page_size: int, *, with_hash: bool) -> list[tuple[int, int, str | None]]:
    """(frame index, page number, sha256 of page) for frames first..last (1-based)."""
    wal = Path(str(db) + "-wal")
    rows = []
    if last < first:
        return rows
    frame_size = 24 + page_size
    with wal.open("rb") as stream:
        for index in range(first, last + 1):
            stream.seek(32 + (index - 1) * frame_size)
            header = stream.read(24)
            if len(header) < 24:
                break
            pgno = struct.unpack(">I", header[:4])[0]
            digest = None
            if with_hash:
                digest = hashlib.sha256(stream.read(page_size)).hexdigest()
            rows.append((index, pgno, digest))
    return rows


def _main_page_hash(db: Path, pgno: int, page_size: int) -> str | None:
    try:
        with db.open("rb") as stream:
            stream.seek((pgno - 1) * page_size)
            data = stream.read(page_size)
    except OSError:
        return None
    return hashlib.sha256(data).hexdigest() if len(data) == page_size else None


def _dbstat_owner(db: Path) -> dict[int, str]:
    import sqlite3
    owner = {}
    with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as connection:
        for name, pageno in connection.execute("SELECT name, pageno FROM dbstat"):
            owner[pageno] = name
    return owner


def _analyse_frames(db: Path, before: dict, after: dict, row: dict) -> None:
    if before is None or after is None:
        return
    page_size = after["page_size"]
    generation = tuple(after["salt"])
    first = before["mx_frame"] + 1 if tuple(before["salt"]) == generation else 1
    frames = wal_frames(db, first, after["mx_frame"], page_size, with_hash=FRAME_HASH)
    seen = _WAL_SEEN.setdefault(generation, {})
    if first == 1:
        seen.clear()
    pages = collections.Counter(p for _i, p, _h in frames)
    old_db_pages = before["db_pages"] if tuple(before["salt"]) == generation else before["db_pages"]
    rewritten_prior_txn = sum(1 for p in pages if p in seen)
    identical = 0
    compared = 0
    if FRAME_HASH:
        last_hash: dict[int, str | None] = {}
        for _index, pgno, digest in frames:
            previous = last_hash.get(pgno, seen.get(pgno))
            if previous is None and pgno <= old_db_pages:
                previous = _main_page_hash(db, pgno, page_size)
            if previous is not None:
                compared += 1
                identical += previous == digest
            last_hash[pgno] = digest
        seen.update(last_hash)
    else:
        for pgno in pages:
            seen.setdefault(pgno, None)
    row["frames"] = {
        "frames": len(frames), "distinct_pages": len(pages),
        "frames_rewriting_page_in_same_txn": len(frames) - len(pages),
        "pages_already_in_wal_generation": rewritten_prior_txn,
        "pages_beyond_previous_db_size": sum(1 for p in pages if p > old_db_pages),
        # Invalid when the same COMMIT already backfilled these frames into
        # the main file (the comparison would then see the new bytes).
        "identical_page_rewrites": identical if FRAME_HASH and after["n_backfill"] == 0 else None,
        "compared_page_versions": compared if FRAME_HASH and after["n_backfill"] == 0 else None,
    }
    if DBSTAT and frames:
        owner = _dbstat_owner(db)
        by_owner = collections.Counter(owner.get(p, "<free/unmapped>") for p in pages)
        row["frames"]["pages_by_owner"] = dict(by_owner.most_common(20))


def _state(dbapi_connection) -> dict:
    raw = getattr(dbapi_connection, "dbapi_connection", None)
    key = id(raw if raw is not None else dbapi_connection)
    state = _STATE.get(key)
    if state is None:
        state = _STATE[key] = {"txn": None}
    return state


def _new_txn(kind: str, now: float) -> dict:
    return {"label": LABEL["value"], "thread": threading.current_thread().name,
            "begin": kind, "t_begin": now, "lock_wait_s": None, "t_lock": None,
            "stmts": collections.Counter(), "rows": 0, "param_bytes": 0,
            "sql_s": 0.0, "flush_s": 0.0, "first_write_t": None}


def _param_bytes(parameters) -> tuple[int, int]:
    total = 0
    rows = 1
    seq = parameters
    if isinstance(parameters, (list, tuple)) and parameters and isinstance(parameters[0], (list, tuple, dict)):
        rows = len(parameters)
    else:
        seq = [parameters]
    for item in seq:
        values = item.values() if isinstance(item, dict) else (item or ())
        for value in values:
            if isinstance(value, (str, bytes, bytearray, memoryview)):
                total += len(value)
    return total, rows


def install(db_path: Path) -> None:
    from sqlalchemy import event
    from sqlalchemy.engine import Engine
    from sqlalchemy.engine.default import DefaultDialect
    from sqlalchemy.orm import Session

    DB_PATH["path"] = db_path

    @event.listens_for(Engine, "before_cursor_execute")
    def before(conn, cursor, statement, parameters, context, executemany):
        state = _state(conn.connection.dbapi_connection)
        now = time.perf_counter()
        head = statement.lstrip()[:20].upper()
        if head.startswith("BEGIN"):
            state["txn"] = _new_txn(head.split("--")[0].strip(), now)
        elif state["txn"] is None:
            state["txn"] = _new_txn("implicit", now)
        state["t_stmt"] = now

    @event.listens_for(Engine, "after_cursor_execute")
    def after(conn, cursor, statement, parameters, context, executemany):
        state = _state(conn.connection.dbapi_connection)
        now = time.perf_counter()
        txn = state["txn"]
        elapsed = now - state.get("t_stmt", now)
        verb_match = _VERB.match(statement)
        verb = verb_match.group(1).upper() if verb_match else "?"
        if verb == "BEGIN":
            if "IMMEDIATE" in statement.upper():
                txn["lock_wait_s"] = elapsed
                txn["t_lock"] = now
            return
        table_match = _TABLE.search(statement)
        table = table_match.group(1) if table_match else "-"
        nbytes, rows = _param_bytes(parameters)
        txn["stmts"][f"{verb} {table}"] += 1
        txn["rows"] += rows
        txn["param_bytes"] += nbytes
        txn["sql_s"] += elapsed
        if verb in ("INSERT", "UPDATE", "DELETE", "REPLACE") and txn["first_write_t"] is None:
            txn["first_write_t"] = now - elapsed
            if txn["t_lock"] is None:  # deferred: lock taken by first write
                txn["t_lock"] = now - elapsed

    original_flush = Session.flush

    def flush(self, *args, **kwargs):
        t0 = time.perf_counter()
        try:
            return original_flush(self, *args, **kwargs)
        finally:
            elapsed = time.perf_counter() - t0
            try:
                dbapi = self.connection().connection.dbapi_connection
                txn = _state(dbapi)["txn"]
                if txn is not None:
                    txn["flush_s"] += elapsed
            except Exception:
                pass

    Session.flush = flush

    def finish(dbapi_connection, call, kind: str):
        state = _state(dbapi_connection)
        txn = state["txn"]
        db = DB_PATH["path"]
        before = shm_header(db) if db else None
        sizes_before = file_sizes(db) if db else {}
        io_before = thread_io()
        t0 = time.perf_counter()
        error = None
        try:
            return call(dbapi_connection)
        except BaseException as exc:
            error = type(exc).__name__
            raise
        finally:
            t1 = time.perf_counter()
            after_hdr = shm_header(db) if db else None
            io_after = thread_io()
            state["txn"] = None
            if txn is not None:
                row = {k: v for k, v in txn.items() if k not in ("stmts",)}
                row["end"] = kind
                row["error"] = error
                row["stmts"] = dict(txn["stmts"])
                row["end_call_s"] = t1 - t0
                row["txn_s"] = t1 - txn["t_begin"]
                row["lock_hold_s"] = (t1 - txn["t_lock"]) if txn["t_lock"] is not None else None
                row["t_end"] = t1
                row["writes"] = any(k.split()[0] in ("INSERT", "UPDATE", "DELETE", "REPLACE") for k in txn["stmts"])
                if before and after_hdr:
                    same = tuple(before["salt"]) == tuple(after_hdr["salt"])
                    row["wal"] = {
                        "mx_before": before["mx_frame"], "mx_after": after_hdr["mx_frame"],
                        "frames_appended": after_hdr["mx_frame"] - (before["mx_frame"] if same else 0),
                        "backfill_before": before["n_backfill"], "backfill_after": after_hdr["n_backfill"],
                        "backfilled_in_call": after_hdr["n_backfill"] - (before["n_backfill"] if same else 0),
                        "wal_generation_changed": not same,
                        "db_pages_after": after_hdr["db_pages"],
                        "read_marks_after": after_hdr["read_marks"],
                    }
                    sizes_after = file_sizes(db)
                    row["sizes_before"] = sizes_before
                    row["sizes_after"] = sizes_after
                    row["thread_io"] = {k: io_after.get(k, 0) - io_before.get(k, 0)
                                        for k in ("wchar", "write_bytes", "syscw", "rchar", "read_bytes")}
                    if FRAMES and kind == "commit" and row["writes"]:
                        try:
                            _analyse_frames(db, before, after_hdr, row)
                        except Exception as exc:  # diagnostics never fail the request
                            row["frames_error"] = repr(exc)
                with _LOCK:
                    TXNS.append(row)
                    if STREAM["file"] is not None:
                        STREAM["file"].write(json.dumps(row, sort_keys=True, default=str) + "\n")
                        STREAM["file"].flush()
                exit_label = os.environ.get("PROBE_EXIT_AFTER_COMMIT")
                if (exit_label and kind == "commit" and error is None and row["writes"]
                        and exit_label in row["label"]):
                    # Controlled termination right after a committed write:
                    # no HTTP response, no post-commit Python, no explicit
                    # checkpoint and no connection close.
                    os._exit(86)

    original_commit = DefaultDialect.do_commit
    original_rollback = DefaultDialect.do_rollback

    def do_commit(self, dbapi_connection):
        return finish(dbapi_connection, lambda c: original_commit(self, c), "commit")

    def do_rollback(self, dbapi_connection):
        return finish(dbapi_connection, lambda c: original_rollback(self, c), "rollback")

    DefaultDialect.do_commit = do_commit
    DefaultDialect.do_rollback = do_rollback


def summarize(label_prefix: str | None = None) -> dict:
    rows = [r for r in TXNS if label_prefix is None or r["label"].startswith(label_prefix)]
    out = {"transactions": len(rows), "writers": sum(r["writes"] for r in rows)}
    return out


def stream_to(path: Path) -> None:
    STREAM["file"] = path.open("x", buffering=1)


def dump(path: Path) -> None:
    if STREAM["file"] is not None:
        STREAM["file"].close()
        STREAM["file"] = None
        return
    path.write_text("\n".join(json.dumps(row, sort_keys=True, default=str) for row in TXNS) + "\n")
