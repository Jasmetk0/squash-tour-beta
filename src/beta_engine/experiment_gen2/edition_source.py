"""Bind a read-only Edition projection to this local, quiescent L5 ledger.

Only exact files are accepted. Copies and restored files need their own audit.
A stream over SQLite rows includes the compressed bodies themselves, not just
the digest columns. The scan uses the store connection, not a second file
handle that might interfere with SQLite's advisory locks.
"""

from __future__ import annotations

from contextlib import contextmanager
import hashlib
import os
import sqlite3

from beta_engine.experiment_gen2.attest import validator_manifest
from beta_engine.experiment_gen2.l5store import FORMAT_L5
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError

SCHEMA = "g2.l5.closed-edition-view.v1"
# Fixed SQL, rowid order. Any new store layout also needs a schema bump.
_QUERIES = (
    "SELECT rowid,* FROM main.sqlite_schema ORDER BY rowid",
    "SELECT rowid,* FROM main.l5_meta ORDER BY rowid",
    "SELECT rowid,* FROM main.l5_branches ORDER BY rowid",
    "SELECT rowid,* FROM main.l5_revisions ORDER BY rowid",
    "SELECT rowid,* FROM main.l5_drafts ORDER BY rowid",
    "SELECT rowid,* FROM main.l5_index ORDER BY rowid",
)


def stamp(path):
    stat = os.stat(path, follow_symlinks=False)
    return stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns


def _sidecar(path):
    try:
        return stamp(path)
    except FileNotFoundError:
        return None


def generation(store):
    """Cheap in-process invalidation, including file replacement and WAL commits."""
    store.assert_same_file()
    db = store.db
    if db.in_transaction:
        raise G2ConflictError("Edition proof requires an idle database")
    return (stamp(store.path), _sidecar(store.path + "-wal"),
            db.execute("PRAGMA data_version").fetchone()[0], db.total_changes)


@contextmanager
def snapshot(store):
    """One read transaction and optimistic change detection on both sides."""
    before = generation(store)
    if before[1] and before[1][2]:
        raise G2ConflictError("Reopen a checkpointed ledger before using an Edition proof")
    db = store.db
    db.execute("BEGIN")
    try:
        if db.execute("SELECT 1 FROM l5_drafts LIMIT 1").fetchone():
            raise G2ConflictError("Edition proof does not cover Working Drafts")
        yield before
    finally:
        db.rollback()
    if generation(store) != before:
        raise G2ConflictError("Edition proof source changed during inspection")


def _field(digest, value):
    if type(value) is bytes:
        tag, raw = b"b", value
    elif type(value) is str:
        tag, raw = b"s", value.encode()
    elif type(value) is int:
        tag, raw = b"i", str(value).encode("ascii")
    elif value is None:
        tag, raw = b"n", b""
    else:
        raise G2IntegrityError("Unexpected SQLite value in Edition source")
    digest.update(tag + len(raw).to_bytes(8, "big"))
    digest.update(raw)


def _stream_blob(db, digest, rowid, size):
    with db.blobopen("l5_blobs", "body", rowid, readonly=True) as blob:
        if len(blob) != size:
            raise G2IntegrityError("Invalid SQLite blob size")
        while chunk := blob.read(1 << 20):
            digest.update(chunk)


def _ledger(db, *, verify):
    digest = hashlib.sha256()
    for sql in _QUERIES:
        _field(digest, sql)
        for row in db.execute(sql):
            for value in row:
                _field(digest, value)
    _field(digest, "l5_blobs")
    rows = db.execute("SELECT rowid,digest,length(body) FROM main.l5_blobs ORDER BY rowid")
    for rowid, key, size in rows:
        _field(digest, rowid)
        _field(digest, key)
        _field(digest, size)
        if verify is not None:
            verify(key)  # Inflate and authenticate every stored body once on issuance.
        _stream_blob(db, digest, rowid, size)
    return digest.hexdigest()


def binding(runtime, *, certify=False):
    if os.environ.get("G2_ATTEST_MANIFEST_OVERRIDE"):
        raise G2IntegrityError("Edition proof cannot use a validator override")
    store = runtime.store
    return {
        "schema": SCHEMA, "format": FORMAT_L5, "payload": runtime.header["payload_schema_version"],
        "validator": validator_manifest(), "sqlite": sqlite3.sqlite_version,
        "run": runtime.run_id, "branch": runtime.branch_id, "pointer": runtime.pointer_id,
        "revision": runtime.head_id, "root": runtime.head_root, "tour": runtime.tour_fingerprint,
        "checkpoint": runtime.cp_fp, "path": store.path, "file": list(stamp(store.path)),
        "ledger": _ledger(store.db, verify=store.get_blob if certify else None),
    }
