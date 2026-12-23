"""Opt-in: do not repeat the complete verification of an archive that already passed it.

Loading a Saved head verifies every archived Edition, Draw and Finals of the
whole career again (``native_qmain.verify_live_sources``). That is nearly the
complete time of an open, it grows with every season, and Restore pays it twice.
The verification is a function of the exact Saved content, its ancestry and the
code. The root of a revision fixes the first two: it hashes the header, which
names every component by digest and its parent by root.

A proof records that one head passed. Loading the same head, or a Restore or
Fork whose content is identical to such an ancestor, then only

* walks and authenticates the lineage and decodes, validates and fingerprints
  the open window exactly as before, and
* reads again every stored body the verification had read, and requires the same
  packed bytes. Bytes in another encoding must inflate to their digest.

Anything missing or different falls back to the complete verification, which
reports real damage as it always did. A failure is never recorded. A Replay
neither uses nor creates proofs.

``SQUASH_GEN2_VERIFIED_HEADS`` selects one of:

``process``
    Only heads which this process itself loaded and verified completely. Nothing
    is stored, a new process verifies everything again.
``stored``
    Proofs also survive a restart, in ``<database>.verified`` next to the career,
    and a head Saved by a runtime which started from a proven head counts as
    proven. This CHANGES the trust model: see
    docs/testing/GEN2_VERIFIED_HEADS_20261224.md. Any change of the code, Python,
    pydantic or of the compiled module makes all stored proofs unusable. The file
    is a cache, it can be deleted at any time and never holds sporting data.
``verify``
    Keeps the same records as ``stored``, but always verifies completely and
    reports a recorded head that does not pass.
"""

import contextlib
import hashlib
import hmac
import json
import logging
import os
import sqlite3
import threading
from collections import OrderedDict, deque
from concurrent.futures import ThreadPoolExecutor

from beta_engine.experiment_gen2.l5store import _authenticated_bytes, packed_digest
from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_VERIFIED_HEADS"
MODES = ("process", "stored", "verify")
FORMAT = "g2.verified_heads.v1"
# Closed sequences the complete verification reads from their first element on.
SEQUENCES = ("tour.receipts", "tour.editions", "tour.transitions", "tour.rankings")
RESTORE = "branch_restore_saved_revision"
FORK = "g2_ledger_fork"
_CONTENT = ("top", "components", "summary", "tour_fingerprint", "checkpoint_fingerprint",
            "payload_schema_version")
_HEADS = 16  # heads remembered by one process
_AHEAD, _AHEAD_BYTES = 8, 32 * 1024 * 1024

_LOG = logging.getLogger(__name__)
_LOCK = threading.Lock()
_PROCESS = OrderedDict()  # (scope, root) -> {digest: packed digest}


def mode():
    value = os.environ.get(FLAG)
    return value if value in MODES else None


def _scope(run_id):
    """What must be equal besides the root. The other switch reads less while loading."""
    direct = os.environ.get("SQUASH_GEN2_FINALS_DIRECT_EVENTS") == "1"
    return f"{run_id}:{'direct' if direct else 'complete'}"


def _equal_heads(chain):
    """Roots of the loaded head and of the ancestors it is an exact content copy of."""
    by_id = {rid: (root, header) for rid, root, header in chain}
    _, root, header = chain[0]
    yield root
    while True:
        if header["kind"] == RESTORE:
            source = header["change_summary"].get("target_saved_revision_id")
        elif header["kind"] == FORK:
            source = header["parent_revision_id"]
        else:
            return
        found = by_id.pop(source, None)  # each ancestor once, whatever the headers claim
        if found is None or header["steps"] or any(header.get(k) != found[1].get(k) for k in _CONTENT):
            return
        root, header = found
        yield root


def _unchanged(store, reads):
    """Every recorded body is still stored and still proves its digest."""
    def proves(digest, packed, body):
        if packed_digest(body) != packed:
            _authenticated_bytes(digest, body)  # recompressed, or damaged

    waiting, size = deque(), 0
    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="g2-l5-packed") as pool:
        try:
            for digest, packed in reads.items():
                body = store._read_blob_body(digest)
                waiting.append((len(body), pool.submit(proves, digest, packed, body)))
                size += len(body)
                del body
                while len(waiting) > _AHEAD or size > _AHEAD_BYTES:
                    length, job = waiting.popleft()
                    size -= length
                    job.result()
            for _, job in waiting:
                job.result()
        except G2IntegrityError:
            return False
        finally:
            for _, job in waiting:
                job.cancel()
    store.counters.blob_exact_reuses += len(reads)
    return True


def _remember(scope, root, reads):
    with _LOCK:
        _PROCESS[scope, root] = reads
        _PROCESS.move_to_end((scope, root))
        while len(_PROCESS) > _HEADS:
            _PROCESS.popitem(last=False)


def _known(rt, scope, root, *, stored):
    with _LOCK:
        reads = _PROCESS.get((scope, root))
    if reads is None and stored:
        reads = _Stored(rt.store).reads(scope, root)
    return reads


def check(rt, chain, verify):
    """Run ``verify(chain)`` unless the loaded head has a proof. Raises exactly what it raises."""
    if rt._replay and getattr(rt, "_replay_continues", False):
        return  # a segment of a Replay, see l5audit.replay_range
    selected = mode()
    if selected is None or rt._replay or not rt.closed["tour.editions"].base:
        rt._head_proven = False
        verify(chain)
        return
    rt._head_proven = False
    # The verification may only depend on what the root fixes, so not on later
    # revisions when an ancestor is loaded for a Restore, Fork or history view.
    start = next(i for i, (rid, root, _) in enumerate(chain) if (rid, root) == (rt.head_id, rt.head_root))
    chain, scope, stored = chain[start:], _scope(rt.run_id), selected != "process"
    known = None
    for root in _equal_heads(chain):
        known = _known(rt, scope, root, stored=stored)
        if known is not None:
            break
    if known is not None and selected != "verify" and _unchanged(rt.store, known):
        rt.store.assert_same_file()
        _adopt(rt, scope, known, "copy", stored=stored)
        return
    store, reads = rt.store, {}
    outer, store.read_trace = store.read_trace, reads
    try:
        verify(chain)
    except G2IntegrityError as exc:
        if known is not None and selected == "verify":
            raise G2IntegrityError("A head recorded as verified does not pass its verification") from exc
        raise
    finally:
        store.read_trace = outer
    _adopt(rt, scope, reads, "load", stored=stored)


def _adopt(rt, scope, reads, source, *, stored):
    _remember(scope, rt.head_root, reads)
    rt._head_proven = True
    rt._proof_segments = {name: tuple(rt.closed[name].segments(rt.sink)) for name in SEQUENCES} if stored else None
    if stored:
        _Stored(rt.store).add(scope, rt.head_root, reads, source)


def saved(rt, previous_root):
    """A Save on a proven head: the runtime computed every step since then itself.

    The Save is already committed, so no problem here may look like its failure.
    """
    if not getattr(rt, "_head_proven", False):
        return
    rt._head_proven = False
    if mode() in (None, "process") or rt._proof_segments is None:
        return
    try:
        rt._head_proven = _extend(rt, previous_root)
    except (G2IntegrityError, sqlite3.Error) as failure:
        _LOG.warning("The Saved head stays without a proof: %s", type(failure).__name__)


def _extend(rt, previous_root):
    scope, store = _scope(rt.run_id), rt.store
    with _LOCK:
        previous = _PROCESS.get((scope, previous_root))
    segments, added = {}, {}
    for name in SEQUENCES:
        before, now = rt._proof_segments[name], tuple(rt.closed[name].segments(rt.sink))
        if now[:len(before)] != before:
            return False
        segments[name] = now
        for segment in now[len(before):]:
            elements = json.loads(store.get_blob(segment))["elements"]
            for digest in (segment, *elements):
                body = store._read_blob_body(digest)
                _authenticated_bytes(digest, body)
                added[digest] = packed_digest(body)
    if previous is None:  # displaced by other heads of this process
        return False
    rt._proof_segments = segments
    _remember(scope, rt.head_root, {**previous, **added} if added else previous)
    _Stored(store).add(scope, rt.head_root, added, "save")
    return True


def _manifest():
    """Everything that decides the verdict, including the compiled module."""
    if not _MANIFEST:
        from pathlib import Path

        from beta_engine.experiment_gen2.attest import validator_manifest

        digest = hashlib.sha256(validator_manifest().encode())
        for path in sorted(Path(__file__).parent.iterdir()):
            if path.suffix in (".so", ".pyd"):
                digest.update(path.name.encode() + b"\0" + hashlib.sha256(path.read_bytes()).digest())
        _MANIFEST.append(digest.hexdigest())
    return _MANIFEST[0]


_MANIFEST = []


class _Stored:
    """The proof file. Every problem with it only means that nothing is known."""

    def __init__(self, store):
        self.path, self.writable = store.path + ".verified", store.writable

    @contextlib.contextmanager
    def _open(self, *, create=False):
        if not create and not os.path.exists(self.path):
            yield None
            return
        db = sqlite3.connect(self.path, isolation_level=None, timeout=2)
        try:
            db.execute("PRAGMA synchronous=OFF")
            if create:
                db.execute("BEGIN IMMEDIATE")
                db.execute("CREATE TABLE IF NOT EXISTS meta(format TEXT PRIMARY KEY)")
                db.execute("CREATE TABLE IF NOT EXISTS heads(scope TEXT, root TEXT, manifest TEXT, "
                           "source TEXT, mac TEXT, PRIMARY KEY (scope, root)) WITHOUT ROWID")
                db.execute("CREATE TABLE IF NOT EXISTS reads(digest TEXT PRIMARY KEY, packed BLOB) WITHOUT ROWID")
                db.execute("INSERT OR IGNORE INTO meta VALUES (?)", (FORMAT,))
            yield db if db.execute("SELECT format FROM meta").fetchall() == [(FORMAT,)] else None
            if create:
                db.execute("COMMIT")
        finally:
            db.close()

    @staticmethod
    def _mac(scope, root, manifest, source):
        """Optional protection by the local key of attest.py, kept outside the career folder."""
        from beta_engine.experiment_gen2.attest import attest_key

        key = attest_key()
        if key is None:
            return ""
        return hmac.new(key, json.dumps([FORMAT, scope, root, manifest, source]).encode(), hashlib.sha256).hexdigest()

    def reads(self, scope, root):
        try:
            with self._open() as db:
                row = db and db.execute("SELECT manifest, source, mac FROM heads WHERE scope=? AND root=?",
                                        (scope, root)).fetchone()
                if (not row or row[0] != _manifest()
                        or not hmac.compare_digest(row[2], self._mac(scope, root, row[0], row[1]))):
                    return None
                # One set for all heads. A body of another Branch that is gone
                # again costs a complete verification, never a wrong answer.
                return dict(db.execute("SELECT digest, packed FROM reads"))
        except (sqlite3.Error, OSError) as failure:
            _LOG.warning("Stored head proofs are not readable: %s", type(failure).__name__)
            return None

    def add(self, scope, root, reads, source):
        if not self.writable:
            return
        try:
            manifest = _manifest()
            with self._open(create=True) as db:
                if db is None:
                    return
                db.execute("DELETE FROM heads WHERE manifest<>?", (manifest,))
                db.executemany("INSERT OR REPLACE INTO reads VALUES (?,?)", reads.items())
                # A complete verification is the strongest record of a head.
                db.execute(f"INSERT OR {'REPLACE' if source == 'load' else 'IGNORE'} INTO heads VALUES (?,?,?,?,?)",
                           (scope, root, manifest, source, self._mac(scope, root, manifest, source)))
        except (sqlite3.Error, OSError) as failure:
            _LOG.warning("Head proof was not stored: %s", type(failure).__name__)
            if type(failure) is sqlite3.DatabaseError:  # not one of its subclasses: the cache file is damaged
                with contextlib.suppress(OSError):
                    os.unlink(self.path)
