"""Opt-in: do not repeat the complete verification of an archive that already passed it.

Loading a Saved head verifies every archived Edition, Draw and Finals of the
whole career again (``native_qmain.verify_live_sources``). That is nearly the
complete time of an open, it grows with every season, and Restore pays it twice.
The verification is a function of the exact Saved content, its ancestry and the
code. The root of a revision fixes the first two: it hashes the header, which
names every component by digest and its parent by root.

A proof records that one head passed. Loading the same head, or a Restore or
Fork whose content is identical to such an ancestor, then only walks and
authenticates the lineage, decodes, validates and fingerprints the open window
exactly as before, and proves the stored bytes of the archive again.

Anything missing or different falls back to the complete verification, which
reports real damage as it always did. A failure is never recorded. A Replay
neither uses nor creates proofs.

``SQUASH_GEN2_VERIFIED_HEADS`` selects one of:

``process``
    Only heads which this process itself loaded and verified completely. Nothing
    is stored. Every body the verification had read is read again.
``background``
    Like ``process``, but the Admin verifies the head it opens in a child process
    and saves nothing before that has passed. This CHANGES when damage in a past
    season is reported, see head_check.py.
``stored``
    Proofs also survive a restart, in ``<database>.verified`` next to the career,
    and a head Saved by a runtime which started from a proven head counts as
    proven. This CHANGES the trust model: see
    docs/testing/GEN2_VERIFIED_HEADS_20261224.md. In return every load proves the
    bytes of the complete closed history. Any change of the code, Python,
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

from beta_engine.experiment_gen2 import held_weeks
from beta_engine.experiment_gen2.l2 import TOUR_KEY
from beta_engine.experiment_gen2.l5store import _authenticated_bytes, packed_digest
from beta_engine.experiment_gen2.ledger import G2IntegrityError

FLAG = "SQUASH_GEN2_VERIFIED_HEADS"
KEY_FLAG = "SQUASH_GEN2_VERIFIED_HEADS_KEY"
MODES = ("process", "background", "stored", "verify")
IN_PROCESS = ("process", "background")  # nothing is stored
FORMAT = "g2.verified_heads.v2"
RESTORE = "branch_restore_saved_revision"
FORK = "g2_ledger_fork"
_CONTENT = ("top", "components", "summary", "tour_fingerprint", "checkpoint_fingerprint",
            "payload_schema_version")
_HEADS = 16  # heads remembered by one process
_PACKED_LIMIT = 200_000  # bodies whose encoding one process remembers
_DEPTH = 256  # Saves until a head records its complete set again
_AHEAD, _AHEAD_BYTES = 8, 32 * 1024 * 1024

_OUT_OF_REACH = (sqlite3.SQLITE_BUSY, sqlite3.SQLITE_LOCKED, sqlite3.SQLITE_READONLY, sqlite3.SQLITE_CANTOPEN,
                 sqlite3.SQLITE_FULL, sqlite3.SQLITE_IOERR, sqlite3.SQLITE_PERM, sqlite3.SQLITE_NOMEM)

_LOG = logging.getLogger(__name__)
_LOCK = threading.Lock()
_PROCESS = OrderedDict()  # (scope, root) -> digests outside the closed history the verification read
_PACKED = {}  # digest -> digest of the stored encoding that was inflated and proven


def mode():
    value = os.environ.get(FLAG)
    return value if value in MODES else None


def _scope(run_id, selected):
    """What must be equal besides the root."""
    # The other switch reads less while loading. A process proof covers what was
    # read, a stored one the whole closed history: neither may stand for the other.
    direct = os.environ.get("SQUASH_GEN2_FINALS_DIRECT_EVENTS") == "1"
    held = ":held" if os.environ.get(held_weeks.FLAG) == "1" else ""  # decodes less of the window
    return f"{run_id}:{'direct' if direct else 'complete'}:{'read' if selected in IN_PROCESS else 'closed'}{held}"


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


def _closed_history(rt):
    """Every page, segment and element of the closed history of this head, from its own directories."""
    found = {}
    for closed in {**rt.closed, "cp.events": held_weeks.stored_events(rt)}.values():
        found.update(dict.fromkeys(closed.pages))
        found.update(dict.fromkeys(closed.segments(rt.store)))
        found.update(dict.fromkeys(closed.element_digests(rt.store)))
    return found


def _prove_bytes(store, digests):
    """Every body is still stored and proves its digest. Returns the encodings proven anew.

    The packed digest only spares inflating an encoding that was inflated before.
    An unknown one, for example after a compaction, is inflated and compared.
    """
    def proves(digest, body):
        packed = packed_digest(body)
        if _PACKED.get(digest) == packed:
            return None
        _authenticated_bytes(digest, body)
        return packed

    waiting, size, proven = deque(), 0, {}

    def finish():
        nonlocal size
        length, digest, job = waiting.popleft()
        size -= length
        packed = job.result()
        if packed is not None:
            proven[digest] = packed

    with ThreadPoolExecutor(max_workers=3, thread_name_prefix="g2-l5-packed") as pool:
        try:
            for digest in digests:
                body = store._read_blob_body(digest)
                waiting.append((len(body), digest, pool.submit(proves, digest, body)))
                size += len(body)
                del body
                while len(waiting) > _AHEAD or size > _AHEAD_BYTES:
                    finish()
            while waiting:
                finish()
        finally:
            for _, _, job in waiting:
                job.cancel()
    _remember_packed(proven)
    return proven


def only_in_process():
    """True when proofs are kept by this process alone, which then may remember other checks of a load too."""
    return mode() in ("process", "background")


def prove_stored(store, digests):
    """Raise unless each of these bodies is still stored and proves its digest."""
    _prove_bytes(store, digests)


def _remember_packed(proven):
    with _LOCK:
        if len(_PACKED) + len(proven) > _PACKED_LIMIT:
            _PACKED.clear()
        _PACKED.update(proven)


def _remember(scope, root, extra):
    with _LOCK:
        _PROCESS[scope, root] = extra
        _PROCESS.move_to_end((scope, root))
        while len(_PROCESS) > _HEADS:
            _PROCESS.popitem(last=False)


def _known(rt, scope, root, *, stored):
    with _LOCK:
        extra = _PROCESS.get((scope, root))
    if extra is None and stored:
        extra = _Stored(rt.store).load(scope, root)
    return extra


def check(rt, chain, verify):
    """Run ``verify(chain)`` unless the loaded head has a proof. Raises exactly what it raises."""
    if not _deferred(rt, chain, verify) and getattr(rt, "verifies_in_background", False):
        rt.past_is_verified()


def _deferred(rt, chain, verify):
    """``check``. True if a child verifies this head instead, see head_check.py."""
    if rt._replay and getattr(rt, "_replay_continues", False):
        return  # a segment of a Replay, see l5audit.replay_range
    selected = mode()
    rt._head_proven = False
    if selected is None or rt._replay or not rt.closed["tour.editions"].base:
        verify(chain)
        return
    # The verification may only depend on what the root fixes, so not on later
    # revisions when an ancestor is loaded for a Restore, Fork or history view.
    start = next(i for i, (rid, root, _) in enumerate(chain) if (rid, root) == (rt.head_id, rt.head_root))
    chain, scope, stored = chain[start:], _scope(rt.run_id, selected), selected not in IN_PROCESS
    known = None
    for root in _equal_heads(chain):
        known = _known(rt, scope, root, stored=stored)
        if known is not None:
            break
    if known is not None and selected != "verify":
        try:
            required = {**_closed_history(rt), **dict.fromkeys(known)} if stored else known
            proven = _prove_bytes(rt.store, required)
        except Exception as failure:
            # A digest that does not match, but also a page SQLite cannot read. The
            # complete verification below decides, exactly as without a proof.
            _LOG.warning("The proof of this head does not hold: %s", failure)
        else:
            rt.store.assert_same_file()
            _adopt(rt, scope, known, "copy", proven, stored=stored)
            return
    if known is None and selected == "background" and rt.checks_in_background():
        return True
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
    _remember_packed(reads)
    extra = frozenset(reads)
    if stored:
        # A stored proof stands for the bytes of the whole closed history, also
        # for slots which the verification itself does not need. Damage there
        # does not prevent opening the career today, so it only prevents a proof.
        try:
            closed = _closed_history(rt)
            extra = extra.difference(closed)
            reads.update(_prove_bytes(store, closed))
        except Exception as failure:
            _LOG.warning("No head proof, part of the closed history is damaged: %s", failure)
            return
    _adopt(rt, scope, extra, "load", reads, stored=stored)


def _adopt(rt, scope, extra, source, proven, *, stored):
    _remember(scope, rt.head_root, extra)
    rt._head_proven = True
    if stored:
        _Stored(rt.store).add(scope, rt.head_root, extra, source, proven)


def exported(rt):
    """In a child: the process proof of the head it has just verified, for the process that asked."""
    scope = _scope(rt.run_id, "process")
    with _LOCK:
        extra = _PROCESS.get((scope, rt.head_root))
        return None if extra is None else (scope, extra, {d: _PACKED[d] for d in extra if d in _PACKED})


def imported(rt, head, answer):
    """Take over the proof of exactly this head from a child of this process."""
    scope, extra, packed = answer
    if scope != _scope(rt.run_id, "process"):
        return False
    _remember_packed(packed)
    _remember(scope, head[1], extra)
    return True


def saved(rt, previous_root, previous_header):
    """A Save on a proven head: the runtime computed every step since then itself.

    The Save is already committed, so no problem here may look like its failure.
    """
    if not getattr(rt, "_head_proven", False):
        return
    rt._head_proven = False
    if mode() in (None, *IN_PROCESS):
        return
    try:
        scope = _scope(rt.run_id, mode())
        with _LOCK:
            extra = _PROCESS.get((scope, previous_root))
        if extra is None:  # displaced by other heads of this process
            return
        # Outside the closed history a verification of later Finals reads the
        # commands of this Save and the Tour manifest they started from.
        added = {*rt.header["steps"], previous_header["components"][TOUR_KEY]} - extra
        _remember(scope, rt.head_root, extra | added)
        _Stored(rt.store).add(scope, rt.head_root, extra | added, "save", {}, previous=previous_root, added=added)
        rt._head_proven = True
    except Exception as failure:
        _LOG.warning("The Saved head stays without a proof: %s", type(failure).__name__)


_MANIFEST = []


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


if mode() in ("stored", "verify"):
    _manifest()  # when the code is loaded, not after an update under a running server


class _Damaged(Exception):
    """The proof file is not one of ours, or not intact."""


class _Stored:
    """The proof file. Every problem with it only means that nothing is known.

    ``heads`` names a proven root, the head it was Saved on and a fingerprint of
    its complete set of digests outside the closed history. ``extra`` holds what
    each head added to the set. Lost rows therefore make a head unknown, they
    never shorten what a load has to read. ``packed`` may lack anything.
    """

    TABLES = (
        "CREATE TABLE meta(format TEXT PRIMARY KEY)",
        ("CREATE TABLE heads(scope TEXT, root TEXT, manifest TEXT, source TEXT, previous TEXT, "
         "depth INTEGER, extra TEXT, mac TEXT, PRIMARY KEY (scope, root)) WITHOUT ROWID"),
        "CREATE TABLE extra(scope TEXT, root TEXT, digest TEXT, PRIMARY KEY (scope, root, digest)) WITHOUT ROWID",
        "CREATE TABLE packed(digest TEXT PRIMARY KEY, packed BLOB) WITHOUT ROWID",
    )

    def __init__(self, store):
        self.path, self.writable = f"{store.path}.verified", store.writable  # a reader may hold a Path

    @contextlib.contextmanager
    def _open(self, *, write):
        db = sqlite3.connect(self.path, isolation_level=None, timeout=2)
        try:
            db.execute("PRAGMA synchronous=OFF")
            if write:
                db.execute("BEGIN IMMEDIATE")
                if not db.execute("SELECT 1 FROM sqlite_schema LIMIT 1").fetchone():
                    for table in self.TABLES:
                        db.execute(table)
                    db.execute("INSERT INTO meta VALUES (?)", (FORMAT,))
            tables = tuple(sql for sql, in db.execute("SELECT sql FROM sqlite_schema WHERE type='table'"))
            if tables != self.TABLES or db.execute("SELECT format FROM meta").fetchall() != [(FORMAT,)]:
                raise _Damaged
            yield db
            if write:
                db.execute("COMMIT")
        finally:
            db.close()

    @staticmethod
    def _mac(*row):
        """Optional protection by a local key, which has to be kept outside the career folder."""
        path = os.environ.get(KEY_FLAG)
        if not path:
            return ""
        with open(path, "rb") as handle:
            key = handle.read()
        if len(key) < 32:
            raise ValueError(f"{KEY_FLAG} must name a file of at least 32 random bytes")
        return hmac.new(key, json.dumps([FORMAT, *row]).encode(), hashlib.sha256).hexdigest()

    @staticmethod
    def _fingerprint(extra):
        return hashlib.sha256("\n".join(sorted(extra)).encode()).hexdigest()

    def _find(self, db, scope, root):
        """The complete recorded set of one proven head, or None."""
        extra, seen, expected = set(), set(), None
        while root is not None:
            row = db.execute("SELECT manifest, source, previous, depth, extra, mac FROM heads "
                             "WHERE scope=? AND root=?", (scope, root)).fetchone()
            if row is None or root in seen or row[0] != _manifest() or not hmac.compare_digest(
                    str(row[5]).encode(), self._mac(scope, root, *row[:5]).encode()):
                return None
            seen.add(root)
            expected = expected or row[4]
            extra.update(d for d, in db.execute("SELECT digest FROM extra WHERE scope=? AND root=?", (scope, root)))
            root = row[2]
        return frozenset(extra) if self._fingerprint(extra) == expected else None

    def load(self, scope, root):
        if not os.path.exists(self.path):
            return None
        try:
            with self._open(write=False) as db:
                extra = self._find(db, scope, root)
                if extra is not None:
                    _remember_packed(dict(db.execute("SELECT digest, packed FROM packed")))
                return extra
        except Exception as failure:  # nothing about a cache may prevent opening the career
            _LOG.warning("Stored head proofs are not readable: %s", type(failure).__name__)
            self._discard(failure)
            return None

    def add(self, scope, root, extra, source, packed, *, previous=None, added=None):
        if not self.writable:
            return
        try:
            with self._open(write=True) as db:
                if db.execute("DELETE FROM heads WHERE manifest<>?", (_manifest(),)).rowcount:
                    db.execute("DELETE FROM extra WHERE (scope, root) NOT IN (SELECT scope, root FROM heads)")
                db.executemany("INSERT OR REPLACE INTO packed VALUES (?,?)", packed.items())
                if source == "copy" and self._find(db, scope, root) == extra:
                    pass  # keep how this head was proven first
                else:
                    # Usually only the few new digests. A load checks the whole result.
                    before = db.execute("SELECT depth, extra FROM heads WHERE scope=? AND root=?",
                                        (scope, previous)).fetchone()
                    if before is None or before[0] >= _DEPTH or before[1] != self._fingerprint(extra - added):
                        previous, added, before = None, extra, (-1,)
                    row = (scope, root, _manifest(), source, previous, before[0] + 1, self._fingerprint(extra))
                    db.execute("DELETE FROM extra WHERE scope=? AND root=?", (scope, root))
                    db.executemany("INSERT INTO extra VALUES (?,?,?)", ((scope, root, d) for d in added))
                    db.execute("INSERT OR REPLACE INTO heads VALUES (?,?,?,?,?,?,?,?)", (*row, self._mac(*row)))
        except Exception as failure:
            _LOG.warning("Head proof was not stored: %s", type(failure).__name__)
            self._discard(failure)

    def _discard(self, failure):
        """Start again after another format or damage, but not when the file is only locked or out of reach."""
        if isinstance(failure, sqlite3.Error):
            damaged = getattr(failure, "sqlite_errorcode", sqlite3.SQLITE_CORRUPT) & 0xFF not in _OUT_OF_REACH
        else:
            damaged = isinstance(failure, _Damaged)
        if damaged and self.writable:
            with contextlib.suppress(OSError):
                os.unlink(self.path)
