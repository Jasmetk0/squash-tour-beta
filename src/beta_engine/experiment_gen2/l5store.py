"""EXPERIMENT — DO NOT MERGE. Gen II-L5 store: a content-addressed Merkle DAG.

Physical layer of Gen II-L5 (Phase 8). Unlike the L2 hash chains, nothing has
to be walked from the genesis to authenticate HEAD:

* ``l5_blobs``: every value is stored once under ``sha256(canonical text)``,
  zlib-compressed (lossless, variant B of Phase 7). Every read re-hashes the
  inflated text against the digest it was asked for. ``compact_cold`` moves
  closed (cold) blobs to xz/lzma: the digest is over the text, not the body, so
  re-compression changes no root, no header and no fingerprint (Phase 8, §3).
* A revision header names its parent root, the digest of each component
  manifest and of the closed-history summary. ``root = sha256(header text)``;
  the branch pointer stores (revision, root). Opening HEAD reads ONE header.
* A component manifest lists the digests of its CURRENT window elements and,
  per sequence, the closed prefix as ``base`` (element count) plus segment
  pages. Closed elements are never loaded to open or step the runtime.
* ``l5_index`` is an UNAUTHENTICATED locator cache (key -> segment). A hit is
  always verified against an authenticated segment; a miss is never a proof of
  absence (absence is decided by the authenticated per-page Bloom filters and
  the exact key lists of the open page).
"""

from __future__ import annotations

from collections import deque
from concurrent.futures import ThreadPoolExecutor
import hashlib
from itertools import islice
import json
import lzma
import os
import sqlite3
import sys
from pathlib import Path
import zlib

from beta_engine.experiment_gen2 import threaded_deflate
from beta_engine.experiment_gen2.dense_archive import dense_archive, week_body
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError, u_text

FORMAT_L5 = "g2.ledger.l5.v1"
HEADER_L5 = "g2.l5.header.v1"
NATIVE_CREATION = "g2_l5_creation"
NATIVE_SCHEMA = "gen2.native_run.v1"
EMPTY_SCHEMA = "gen2.native_manual_run.v1"
EMPTY_CREATION = "g2_l5_manual_creation"
EMPTY_SAVE = "g2_l5_manual_save"
FAX_SETUP_SCHEMA = "gen2.native_fax_setup.v1"
FAX_SETUP_CREATION = "g2_l5_fax_setup_creation"
FAX_SETUP_SOURCES = "g2_l5_fax_setup_sources"
FAX_SETUP_PACKAGES = "g2_l5_fax_setup_packages"
FAX_SETUP_POPULATION = "g2_l5_fax_setup_population"
FAX_SETUP_PRESTART_HISTORY = "g2_l5_fax_setup_prestart_history"
FAX_SETUP_FOUR_PRESTART_HISTORY = "g2_l5_fax_setup_four_prestart_history"
FAX_SETUP_FOUR_PRESTART_ENTRY = "g2_l5_fax_setup_four_prestart_entry"
FAX_SETUP_PRESTART_ENTRY = "g2_l5_fax_setup_prestart_entry"
FAX_SETUP_FOUR_PRESTART_DRAW = "g2_l5_fax_setup_four_prestart_draw"
FAX_SETUP_PRESTART_DRAW = "g2_l5_fax_setup_prestart_draw"
FAX_SETUP_FRESH_HEALTH = "g2_l5_fax_setup_fresh_health"
FAX_SETUP_FOUR_FRESH_HEALTH = "g2_l5_fax_setup_four_fresh_health"
FAX_SETUP_FOUR_OPENING_FRAME = "g2_l5_fax_setup_four_opening_frame"
FAX_SETUP_OPENING_FRAME = "g2_l5_fax_setup_opening_frame"
FAX_W1_PILOT_SAVE = "g2_l5_fax_w1_pilot_save"
FAX_FOUR_W1_PILOT_SAVE = "g2_l5_fax_four_w1_pilot_save"
FAX_FOUR_W1_COMPLETION_SAVE = "g2_l5_fax_four_w1_completion_save"
FAX_FOUR_W2_PUBLICATION_SAVE = "g2_l5_fax_four_w2_publication_save"
FAX_FOUR_W2_FIRST_PLAY_SAVE = "g2_l5_fax_four_w2_first_play_save"
FAX_FOUR_W2_COMPLETION_SAVE = "g2_l5_fax_four_w2_completion_save"
FAX_FOUR_W3_PUBLICATION_SAVE = "g2_l5_fax_four_w3_publication_save"
FAX_FOUR_W3_COMPLETION_SAVE = "g2_l5_fax_four_w3_completion_save"
FAX_FOUR_W3_RESTORE_SAVE = "g2_l5_fax_four_w3_restore_save"
FAX_FOUR_W3_RESUME_SAVE = "g2_l5_fax_four_w3_resume_save"
FAX_FOUR_W3_MAX_SEQUENCE = 52
FAX_W1_COMPLETION_SAVE = "g2_l5_fax_w1_completion_save"
FAX_W2_PUBLICATION_SAVE = "g2_l5_fax_w2_publication_save"
# Structural cap before replay; the experimental reducer derives the much
# narrower horizon from the two reviewed W1 round schedules.
FAX_W1_COMPLETION_MAX_SEQUENCE = 32
FAX_SETUP_CHILDREN = (
    FAX_SETUP_SOURCES, FAX_SETUP_PACKAGES, FAX_SETUP_POPULATION, FAX_SETUP_PRESTART_HISTORY,
    FAX_SETUP_FOUR_PRESTART_HISTORY, FAX_SETUP_FOUR_PRESTART_ENTRY, FAX_SETUP_PRESTART_ENTRY, FAX_SETUP_FOUR_PRESTART_DRAW, FAX_SETUP_PRESTART_DRAW, FAX_SETUP_FRESH_HEALTH, FAX_SETUP_OPENING_FRAME, FAX_W1_PILOT_SAVE,
    FAX_W1_COMPLETION_SAVE, FAX_W2_PUBLICATION_SAVE,
    FAX_SETUP_FOUR_FRESH_HEALTH, FAX_SETUP_FOUR_OPENING_FRAME,
    FAX_FOUR_W1_PILOT_SAVE, FAX_FOUR_W1_COMPLETION_SAVE, FAX_FOUR_W2_PUBLICATION_SAVE,
    FAX_FOUR_W2_FIRST_PLAY_SAVE, FAX_FOUR_W2_COMPLETION_SAVE, FAX_FOUR_W3_PUBLICATION_SAVE,
    FAX_FOUR_W3_COMPLETION_SAVE, FAX_FOUR_W3_RESTORE_SAVE, FAX_FOUR_W3_RESUME_SAVE,
)
COMPACT_SNAPSHOT_BASE = "g2_l5_compact_snapshot_base"
ROOT_KINDS = ("g2_l5_migration", NATIVE_CREATION, EMPTY_CREATION, FAX_SETUP_CREATION, COMPACT_SNAPSHOT_BASE)
NATIVE_SCHEMAS = (NATIVE_SCHEMA, EMPTY_SCHEMA, FAX_SETUP_SCHEMA)
NATIVE_FORK_AUTHORITY = "g2.l5.native_fork.v1"
NATIVE_FORK_MIGRATION = "g2_l5_native_fork_migration"
NATIVE_FORK_SAVED = "g2_l5_native_fork_save"
NATIVE_FORK_RESTORE = "g2_l5_native_fork_restore"


def is_native_fork_header(header):
    return (header.get("authority") == NATIVE_FORK_AUTHORITY
            or header.get("kind") in {NATIVE_FORK_MIGRATION, NATIVE_FORK_SAVED, NATIVE_FORK_RESTORE})

MAX_BODY_BYTES = 1 << 31
READ_AHEAD = 3  # texts inflated and authenticated ahead of a sequential reader
_END = object()
PAGE = int(os.environ.get("G2_L5_PAGE", "64"))  # segments per frozen page
XZ_MAGIC = b"\xfd7zXZ\x00"  # cold-tier body; a zlib body starts with 0x78

SCHEMA_L5 = """
CREATE TABLE IF NOT EXISTS l5_meta(key TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS l5_blobs(digest TEXT PRIMARY KEY, body BLOB NOT NULL);
CREATE TABLE IF NOT EXISTS l5_revisions(
  revision_id TEXT PRIMARY KEY, branch_id TEXT NOT NULL, sequence INTEGER NOT NULL,
  root TEXT NOT NULL, header BLOB NOT NULL, UNIQUE (branch_id, sequence));
CREATE TABLE IF NOT EXISTS l5_branches(
  branch_id TEXT PRIMARY KEY, head_revision_id TEXT NOT NULL, head_root TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS l5_drafts(
  branch_id TEXT NOT NULL, seq INTEGER NOT NULL, base_root TEXT NOT NULL,
  parent_link TEXT NOT NULL, link TEXT NOT NULL, body BLOB NOT NULL, PRIMARY KEY (branch_id, seq));
CREATE TABLE IF NOT EXISTS l5_index(
  kind TEXT NOT NULL, key TEXT NOT NULL, segment TEXT NOT NULL, position INTEGER NOT NULL,
  PRIMARY KEY (kind, key, segment));
"""


def digest_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _authenticated_bytes(digest, body):
    """Inflate one stored body completely and compare it with the digest it was asked for."""
    try:
        if body[:6] == XZ_MAGIC:
            inflater = lzma.LZMADecompressor(format=lzma.FORMAT_XZ)
            raw = inflater.decompress(body, MAX_BODY_BYTES)
            if not inflater.eof or inflater.unused_data:
                raise G2IntegrityError(f"Blob {digest[:12]} is truncated or has trailing bytes")
        else:
            inflater = zlib.decompressobj()
            raw = inflater.decompress(body, MAX_BODY_BYTES)
            if inflater.unconsumed_tail or not inflater.eof or inflater.unused_data:
                raise G2IntegrityError(f"Blob {digest[:12]} is truncated or has trailing bytes")
    except (zlib.error, lzma.LZMAError) as exc:
        raise G2IntegrityError(f"Blob {digest[:12]} does not inflate") from exc
    return _check_digest(digest, raw)


def _check_digest(digest, raw):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise G2IntegrityError(f"Blob {digest[:12]} does not match its digest")
    return raw


def packed_digest(body):
    """Digest of a stored body as it is, without inflating it."""
    return hashlib.sha256(body).digest()


class Counters:
    __slots__ = (
        "blobs_read",
        "blobs_written",
        "blob_exact_reuses",
        "bloom_positive",
        "bytes_read",
        "bytes_written",
        "headers_read",
        "index_hits",
        "index_misses",
        "scans",
        "segments_loaded",
    )

    def __init__(self):
        for name in self.__slots__:
            setattr(self, name, 0)

    def as_dict(self):
        return {name: getattr(self, name) for name in self.__slots__}


class L5Store:
    archive_facts = None  # see archive_facts.py
    write_guard = None  # refuses every new revision while it raises, see head_check.py
    read_trace = None  # see verified_heads.py: digest -> packed digest of each authenticated body
    writable = False  # a read-only inspection never writes next to the career either
    finals_ahead = None  # see finals_ahead.py
    load_readers = None  # see load_readers.py, only while a load verifies past Finals
    dense = None  # see dense_archive.py, only an opened writable store has one

    def __init__(self, path, *, create=False, run_id="run", compression_level=6):
        # Internal opt-in experiment. Keep level 6 as the default and always
        # hash the uncompressed canonical bytes. The zlib envelope already
        # carries everything the unchanged, strict reader needs.
        if type(compression_level) is not int or not 1 <= compression_level <= 9:
            raise ValueError("L5 compression level must be an integer from 1 to 9")
        self._compression_level = compression_level
        if not create and not os.path.exists(path):
            raise FileNotFoundError(path)
        self.path, self.run_id, self.writable = str(Path(path).resolve()), run_id, True
        self.db = sqlite3.connect(self.path, isolation_level=None)
        try:
            if not create:
                self._require_format()
            self.db.execute("PRAGMA synchronous=FULL")
            self.db.execute("PRAGMA journal_mode=WAL")
            self._segment_bytes = {}
            self.counters = Counters()
            self.serial_encoding_stats = {}
            if os.environ.get("G2_L5_MAX_PAGES"):  # resilience test: a disk that is full
                self.db.execute(f"PRAGMA max_page_count={int(os.environ['G2_L5_MAX_PAGES'])}")
            if create:
                self.db.executescript(SCHEMA_L5)
                self.db.execute("INSERT OR IGNORE INTO l5_meta VALUES ('format', ?)", (FORMAT_L5,))
                self.db.execute("INSERT OR IGNORE INTO l5_meta VALUES ('run_id', ?)", (run_id,))
                self._require_format()
        except BaseException:
            self.db.close()
            raise
        stat = os.stat(self.path)
        self.file_identity = (stat.st_dev, stat.st_ino)
        self.dense = dense_archive()

    def _require_format(self):
        row = self.db.execute("SELECT value FROM l5_meta WHERE key='format'").fetchone()
        if row is None or row[0] != FORMAT_L5:
            raise G2IntegrityError("Not a Gen II-L5 store")
        stored_run = self.db.execute("SELECT value FROM l5_meta WHERE key='run_id'").fetchone()
        if stored_run is None or stored_run[0] != self.run_id:
            raise G2IntegrityError("Gen II-L5 store belongs to another Run")

    # ------------------------------------------------------------ files
    def assert_same_file(self):
        try:
            stat = os.stat(self.path)
        except FileNotFoundError as exc:
            raise G2ConflictError("Gen II-L5 store file was removed underneath this runtime") from exc
        if (stat.st_dev, stat.st_ino) != self.file_identity:
            raise G2ConflictError("Gen II-L5 store file was replaced underneath this runtime; reopen")

    def fresh_reader(self):
        reader = self._reader(self.path, self.run_id, self.file_identity)
        reader.counters = self.counters
        return reader

    @classmethod
    def inspection_reader(cls, path, run_id, identity, *, immutable=False):
        # Only a caller that owns a closed staging copy may ignore WAL.
        reader = cls._reader(path, run_id, identity, immutable=immutable)
        try:
            reader.assert_same_file()
            reader._require_format()
        except BaseException:
            reader.close()
            raise
        return reader

    @classmethod
    def _reader(cls, path, run_id, identity, *, immutable=False):
        reader = object.__new__(cls)
        reader.path, reader.run_id = path, run_id
        reader.file_identity = identity
        reader._segment_bytes = {}
        reader.counters = Counters()
        reader.serial_encoding_stats = {}
        reader._compression_level = 6
        uri = Path(path).as_uri() + "?mode=ro" + ("&immutable=1" if immutable else "")
        reader.db = sqlite3.connect(uri, uri=True, isolation_level=None)
        return reader

    def close(self):
        # A process that never played has nothing to release, and must not load the engine here.
        match_workers = sys.modules.get("beta_engine.experiment_gen2.match_workers")
        ahead, self.finals_ahead = self.finals_ahead, None
        try:
            if match_workers is not None:
                match_workers.release(self)
            if ahead is not None:
                ahead.close()
        finally:
            try:
                if self.dense is not None:
                    self.dense.close()
            finally:
                self._segment_bytes.clear()
                self.db.close()

    # ------------------------------------------------------------ blobs
    def put_blob(self, text: str, digest: str | None = None) -> str:
        return self._put_utf8(text.encode(), digest)

    def _put_utf8(self, raw: bytes, digest: str | None) -> str:
        digest = digest or hashlib.sha256(raw).hexdigest()
        body = week_body(raw) if self.dense is not None else None
        packed = body is not None
        if not packed:
            body = threaded_deflate.compress(raw, self._compression_level)
        if self._put_body(digest, body) and self.dense is not None and not packed:
            self.dense.offer(digest, raw, len(body))
        return digest

    def _put_body(self, digest, body):
        cur = self.db.execute("INSERT OR IGNORE INTO l5_blobs VALUES (?, ?)", (digest, body))
        if cur.rowcount:
            self.counters.blobs_written += 1
            self.counters.bytes_written += len(body)
        return bool(cur.rowcount)

    def has_blob(self, digest):
        return self.db.execute("SELECT 1 FROM l5_blobs WHERE digest=?", (digest,)).fetchone() is not None

    def _notes_proofs(self):
        return self.read_trace is not None or self.archive_facts is not None

    def _note_proof(self, digest, packed):
        """These stored bytes were just inflated and proven to hold the text of ``digest``."""
        if self.read_trace is not None:
            self.read_trace[digest] = packed
        if self.archive_facts is not None:
            self.archive_facts.learn_packed(digest, packed)

    def _inflate(self, digest, body):
        return self._inflate_bytes(digest, body).decode()

    def _directory_bytes(self, digest, body):
        """Per connection, up to 3 MiB of payload, plus Python object overhead.

        The marker only controls admission. Callers parse and validate the
        directory again, including sequence ownership, bounds and continuity.
        No event model, pending write or parsed JSON is shared.
        """
        # SQLite still supplies this row on every read. Only skip decompression
        # of an identical compressed segment. Authenticate the raw bytes anew.
        if type(body) is not bytes or len(body) > 1024:
            return _authenticated_bytes(digest, body)
        cache = self._segment_bytes
        raw = cache.get(body)
        if raw is not None:
            return _check_digest(digest, raw)
        raw = _authenticated_bytes(digest, body)
        if len(raw) <= 2048 and b'"kind":"g2.l5.segment.v1"' in raw:
            if len(cache) >= 1024:
                cache.clear()
            cache[body] = raw
        return raw

    def _inflate_bytes(self, digest, body):
        raw = self._directory_bytes(digest, body)
        if self._notes_proofs():
            self._note_proof(digest, packed_digest(body))
        self.counters.blobs_read += 1
        self.counters.bytes_read += len(raw)
        return raw

    def iter_utf8_bytes(self, digests):
        """``get_utf8_bytes`` of every digest in order, reading slightly ahead.

        zlib and SHA-256 release the GIL for these large texts, so the next few
        can be inflated and authenticated while the consumer handles the current
        one. SQLite and the counters stay on the calling thread. An error, also
        one of the ``digests`` source, is raised at its own position in the
        sequence, and nothing after it is yielded. At most ``READ_AHEAD``
        finished texts wait for the consumer.
        """
        source = iter(digests)
        waiting = deque()
        with ThreadPoolExecutor(max_workers=READ_AHEAD, thread_name_prefix="g2-l5-read") as pool:
            try:
                while True:
                    while len(waiting) < READ_AHEAD:
                        try:
                            digest = next(source, _END)
                            if digest is _END:
                                break
                            body = self._read_blob_body(digest)
                        except Exception as failure:
                            waiting.append((None, None, None, failure))
                            source = iter(())
                            break
                        packed = pool.submit(packed_digest, body) if self._notes_proofs() else None
                        waiting.append((digest, pool.submit(_authenticated_bytes, digest, body), packed, None))
                    if not waiting:
                        return
                    digest, future, packed, error = waiting.popleft()
                    if error is not None:
                        raise error
                    raw = future.result()
                    if packed is not None:
                        self._note_proof(digest, packed.result())
                    del future
                    self.counters.blobs_read += 1
                    self.counters.bytes_read += len(raw)
                    if not raw.isascii():
                        raw.decode("utf-8")
                    # The consumer may drop the bytes while it builds a large model.
                    own = [raw]
                    del raw
                    yield digest, own.pop()
            finally:
                # The traceback of a raised error refers to this frame. Drop the
                # way back, or the cycle keeps everything decoded so far alive.
                error = future = None
                while waiting:
                    future = waiting.popleft()[1]
                    if future is not None:
                        future.cancel()
                future = None

    def get_utf8_bytes(self, digest: str) -> bytes:
        """Same authenticated UTF-8 input as get_blob(digest).encode(), without a round trip."""
        raw = self._inflate_bytes(digest, self._read_blob_body(digest))
        if not raw.isascii():
            raw.decode("utf-8")  # require strict UTF-8 also for the byte-oriented audit
        return raw

    def compact_cold(self, digests, *, preset=6, batch=64):
        """Re-compress ``digests`` (closed history) as xz; lossless, root-neutral.

        Each body is inflated and checked against its digest first; the new body is
        verified to inflate to the same text before it replaces the old one. Batches
        commit atomically, so an interruption leaves every blob in one valid codec.
        """
        before = after = done = 0
        wanted = sorted(set(digests))
        for i in range(0, len(wanted), batch):
            chunk = wanted[i:i + batch]
            marks = ",".join("?" * len(chunk))
            rows = self.db.execute(f"SELECT digest, body FROM l5_blobs WHERE digest IN ({marks})", chunk).fetchall()
            updates = []
            for digest, body in rows:
                before += len(body)
                packed = self._recompress_cold_blob(digest, body, preset)
                if packed is None:
                    after += len(body)
                    continue
                updates.append((packed, digest))
                after += len(packed)
            if updates:
                self._commit_cold_blobs(updates)
                done += len(updates)
        return {"blobs": len(wanted), "recompressed": done, "bytes_before": before, "bytes_after": after}

    def _recompress_cold_blob(self, digest, body, preset):
        if body[:6] == XZ_MAGIC:
            return None
        text = self._inflate(digest, body)
        packed = lzma.compress(text.encode(), format=lzma.FORMAT_XZ, check=lzma.CHECK_NONE,
                               preset=preset)
        if len(packed) >= len(body) or self._inflate(digest, packed) != text:
            return None
        return packed

    def _commit_cold_blobs(self, updates):
        # If BEGIN fails, any existing transaction belongs to the caller.
        self.db.execute("BEGIN IMMEDIATE")
        try:
            self.db.executemany("UPDATE l5_blobs SET body=? WHERE digest=?", updates)
            self.db.execute("COMMIT")
        except BaseException:
            if self.db.in_transaction:
                self.db.execute("ROLLBACK")
            raise

    def _read_blob_body(self, digest: str) -> bytes:
        row = self.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()
        if row is None:
            raise G2IntegrityError(f"Blob {str(digest)[:12]} is missing")
        return row[0]

    def get_blob(self, digest: str) -> str:
        return self._inflate(digest, self._read_blob_body(digest))

    def get_blobs(self, digests) -> dict:
        out, wanted = {}, sorted(set(digests))
        for i in range(0, len(wanted), 500):
            chunk = wanted[i:i + 500]
            marks = ",".join("?" * len(chunk))
            rows = self.db.execute(f"SELECT digest, body FROM l5_blobs WHERE digest IN ({marks})", chunk)
            for digest, body in rows:
                out[digest] = self._inflate(digest, body)
        missing = [d for d in wanted if d not in out]
        if missing:
            raise G2IntegrityError(f"Blob {missing[0][:12]} is missing")
        return out

    def iter_blobs(self, digests, *, batch_size=8):
        """Yield authenticated text in request order, retaining one small batch.

        Each batch uses the existing checked reader. Repeated digests retain
        their sequence positions; no global inflated-text cache is needed.
        A single large blob can still dominate memory, so this bounds the
        number of simultaneously retained texts, not their absolute byte size.
        """
        if type(batch_size) is not int or not 1 <= batch_size <= 500:
            raise ValueError("Blob batch size must be an integer from 1 to 500")
        source = iter(digests)
        while chunk := list(islice(source, batch_size)):
            blobs = self.get_blobs(chunk)
            for digest in chunk:
                yield digest, blobs[digest]
            del blobs

    def get_json(self, digest):
        return json.loads(self.get_blob(digest))

    # ------------------------------------------------------------ revisions
    def put_revision(self, header: dict) -> str:
        if self.write_guard is not None:
            self.write_guard()
        text = u_text(header)
        root = digest_text(text)
        self.db.execute("INSERT INTO l5_revisions VALUES (?,?,?,?,?)",
                        (header["revision_id"], header["branch_id"], header["sequence"], root, text.encode()))
        return root

    def read_header(self, run_id, revision_id, expected_root):
        row = self.db.execute("SELECT branch_id, sequence, root, header FROM l5_revisions WHERE revision_id=?",
                              (revision_id,)).fetchone()
        if row is None:
            raise G2IntegrityError(f"Revision {revision_id} is missing")
        branch_id, sequence, root, raw = row
        raw = raw.decode() if isinstance(raw, bytes) else raw
        if digest_text(raw) != root or root != expected_root:
            raise G2IntegrityError(f"Revision {revision_id} header does not match its bound root")
        header = json.loads(raw)
        if (header.get("format") != HEADER_L5 or header.get("run_id") != run_id
                or header.get("revision_id") != revision_id or header.get("branch_id") != branch_id
                or header.get("sequence") != sequence or u_text(header) != raw):
            raise G2IntegrityError(f"Revision {revision_id} header identity is invalid")
        self.counters.headers_read += 1
        return header

    def _check_creation(self, header):
        summary = self.get_json(header["summary"])
        facts = summary.get("facts") if isinstance(summary, dict) else None
        origin = facts.get("native_creation") if isinstance(facts, dict) else None
        if (header.get("payload_schema_version") != NATIVE_SCHEMA or header.get("steps") != []
                or not isinstance(origin, dict) or "migrated_from" in facts
                or origin.get("revision_id") != header["revision_id"]
                or origin.get("run_id") != self.run_id or origin.get("branch_id") != header["branch_id"]
                or header.get("change_summary") != {"kind": NATIVE_CREATION, "native_creation": origin}):
            raise G2IntegrityError("Invalid native creation history")

    def _check_compact_snapshot_base(self, header):
        summary = self.get_json(header["summary"])
        facts = summary.get("facts") if isinstance(summary, dict) else None
        origin = facts.get("native_creation") if isinstance(facts, dict) else None
        change = header.get("change_summary")
        cs = change.get("compact_snapshot_origin") if isinstance(change, dict) else None
        if (
            header.get("payload_schema_version") != NATIVE_SCHEMA
            or header.get("steps") != []
            or not isinstance(origin, dict)
            or "migrated_from" in facts
            or origin.get("run_id") != self.run_id
            or origin.get("branch_id") != header.get("sporting_branch_id")
            or not isinstance(change, dict)
            or set(change) != {"kind", "compact_snapshot_origin"}
            or change.get("kind") != COMPACT_SNAPSHOT_BASE
            or not isinstance(cs, dict)
            or cs.get("schema_version") != "gen2_l5_compact_snapshot_origin.v1"
            or cs.get("native_creation") != origin
            or not isinstance(cs.get("source_branch_id"), str)
            or not cs["source_branch_id"]
            or not isinstance(cs.get("source_revision_id"), str)
            or not cs["source_revision_id"]
            or not isinstance(cs.get("source_root"), str)
            or len(cs["source_root"]) != 64
            or type(cs.get("source_sequence")) is not int
            or cs["source_sequence"] < 1
        ):
            raise G2IntegrityError("Invalid compact snapshot base history")

    def authenticated_lineage(self, run_id, branch_id, *, expected_head=None):
        """Newest-first L5 header chain, with explicit pointer / sporting owner edges.

        A creation or migration root bounds the available L5 history. No payload reconstruction
        or replay here. Never infer ancestry from sequence alone (forks reset it).
        """
        head = self.branch_head(run_id, branch_id)
        if expected_head is not None and head != tuple(expected_head):
            raise G2ConflictError("Saved Branch HEAD changed; review again")
        rid, root = head
        chain, seen = [], set()
        child = None
        sporting = None
        while rid is not None:
            if rid in seen:
                raise G2IntegrityError("Cycle in Saved revision lineage")
            seen.add(rid)
            header = self.read_header(run_id, rid, root)
            if is_native_fork_header(header):
                raise G2IntegrityError("Native fork migration needs its dedicated internal draft reader")
            if header.get("payload_schema_version") == FAX_SETUP_SCHEMA and (
                header["kind"] not in (FAX_SETUP_CREATION, *FAX_SETUP_CHILDREN)
                or header["branch_id"] != branch_id
            ):
                raise G2IntegrityError("Unsupported native FAX setup history")
            if (header["kind"] in FAX_SETUP_CHILDREN
                    and header.get("payload_schema_version") != FAX_SETUP_SCHEMA):
                raise G2IntegrityError("Invalid native FAX source admission schema")
            if header["kind"] == FAX_SETUP_FOUR_PRESTART_DRAW and (
                header["sequence"] != 7 or len(header["steps"]) != 1
                or (child is not None and child["kind"] != FAX_SETUP_FOUR_FRESH_HEALTH)
            ):
                raise G2IntegrityError("Four-Edition Draw requires its exact separate Health successor")
            if header["kind"] == FAX_SETUP_FOUR_FRESH_HEALTH and (
                header["sequence"] != 8 or len(header["steps"]) != 1
                or (child is not None and child["kind"] != FAX_SETUP_FOUR_OPENING_FRAME)
            ):
                raise G2IntegrityError("Four-Edition Health requires its exact inert frame successor")
            if header["kind"] == FAX_SETUP_FOUR_OPENING_FRAME and (
                header["sequence"] != 9 or (child is not None and child["kind"] != FAX_FOUR_W1_PILOT_SAVE) or len(header["steps"]) != 1
            ):
                raise G2IntegrityError("Four-Edition opening frame is terminal and inert")
            if header["kind"] == FAX_FOUR_W1_PILOT_SAVE and (
                header["sequence"] not in (10, 11, 12, 13)
                or len(header["steps"]) != 1
                or (child is not None and child["kind"] != (
                    FAX_FOUR_W1_COMPLETION_SAVE if header["sequence"] == 13 else FAX_FOUR_W1_PILOT_SAVE
                ))
            ):
                raise G2IntegrityError("Four-Edition W1 requires exactly four bounded Saved steps")
            if header["kind"] == FAX_FOUR_W1_COMPLETION_SAVE and (
                not 14 <= header["sequence"] <= 22
                or len(header["steps"]) != 1
                or (child is not None and child["kind"] != (
                    FAX_FOUR_W2_PUBLICATION_SAVE
                    if header["sequence"] == 22 else FAX_FOUR_W1_COMPLETION_SAVE
                ))
            ):
                raise G2IntegrityError("Four-Edition W1 completion requires one bounded Saved step")
            if header["kind"] == FAX_FOUR_W2_PUBLICATION_SAVE and (
                header["sequence"] != 23
                or len(header["steps"]) != 1
                or (child is not None and child["kind"] != FAX_FOUR_W2_FIRST_PLAY_SAVE)
            ):
                raise G2IntegrityError("Four-Edition W2 publication requires its exact Saved step")
            if header["kind"] == FAX_FOUR_W2_FIRST_PLAY_SAVE and (
                header["sequence"] not in (24, 25)
                or len(header["steps"]) != 1
                or (child is not None and child["kind"] != (
                    FAX_FOUR_W2_COMPLETION_SAVE
                    if header["sequence"] == 25 else FAX_FOUR_W2_FIRST_PLAY_SAVE
                ))
            ):
                raise G2IntegrityError("Four-Edition W2 first play requires exactly two bounded Saved steps")
            if header["kind"] == FAX_FOUR_W2_COMPLETION_SAVE and (
                not 26 <= header["sequence"] <= 32
                or len(header["steps"]) != 1
                or (child is not None and child["kind"] != (
                    FAX_FOUR_W3_PUBLICATION_SAVE if header["sequence"] == 32 else FAX_FOUR_W2_COMPLETION_SAVE
                ))
            ):
                raise G2IntegrityError("Four-Edition W2 completion requires one bounded Saved step")
            if header["kind"] == FAX_FOUR_W3_PUBLICATION_SAVE and (
                header["sequence"] != 33
                or len(header["steps"]) != 1
                or (child is not None and child["kind"] != FAX_FOUR_W3_COMPLETION_SAVE)
            ):
                raise G2IntegrityError("Four-Edition W3 publication requires its exact Saved step")
            if header["kind"] == FAX_FOUR_W3_COMPLETION_SAVE and (
                not 34 <= header["sequence"] <= 42
                or len(header["steps"]) != 1
                or (child is not None and child["kind"] not in (
                    (FAX_FOUR_W3_RESTORE_SAVE,) if header["sequence"] == 42
                    else (FAX_FOUR_W3_COMPLETION_SAVE, FAX_FOUR_W3_RESTORE_SAVE)
                ))
            ):
                raise G2IntegrityError("Four-Edition W3 completion requires one bounded Saved step")
            if header["kind"] == FAX_FOUR_W3_RESTORE_SAVE and (
                not 35 <= header["sequence"] <= 43
                or header["steps"]
                or (child is not None and child["kind"] != FAX_FOUR_W3_RESUME_SAVE)
            ):
                raise G2IntegrityError("Four-Edition W3 permits one exact append-only Restore")
            if header["kind"] == FAX_FOUR_W3_RESUME_SAVE and (
                not 36 <= header["sequence"] <= FAX_FOUR_W3_MAX_SEQUENCE
                or len(header["steps"]) != 1
                or (child is not None and child["kind"] != FAX_FOUR_W3_RESUME_SAVE)
            ):
                raise G2IntegrityError("Four-Edition W3 resume requires one bounded Saved step")
            if child is not None and (
                (child["kind"] == FAX_FOUR_W3_RESTORE_SAVE
                 and header["kind"] != FAX_FOUR_W3_COMPLETION_SAVE)
                or (child["kind"] == FAX_FOUR_W3_RESUME_SAVE
                    and header["kind"] not in (FAX_FOUR_W3_RESTORE_SAVE, FAX_FOUR_W3_RESUME_SAVE))
            ):
                raise G2IntegrityError("Four-Edition W3 Restore/resume does not have its exact own predecessor")
            if child is not None and child["kind"] == FAX_FOUR_W3_COMPLETION_SAVE and (
                header["kind"] != (
                    FAX_FOUR_W3_PUBLICATION_SAVE if child["sequence"] == 34 else FAX_FOUR_W3_COMPLETION_SAVE
                )
            ):
                raise G2IntegrityError("Four-Edition W3 completion requires its own previous verified Saved source")
            if child is not None and child["kind"] == FAX_FOUR_W3_PUBLICATION_SAVE and (
                header["kind"] != FAX_FOUR_W2_COMPLETION_SAVE or header["sequence"] != 32
            ):
                raise G2IntegrityError("Four-Edition W3 publication requires its own completed W2 parent")
            if child is not None and child["kind"] == FAX_FOUR_W2_COMPLETION_SAVE and (
                header["kind"] != (
                    FAX_FOUR_W2_FIRST_PLAY_SAVE if child["sequence"] == 26 else FAX_FOUR_W2_COMPLETION_SAVE
                )
            ):
                raise G2IntegrityError("Four-Edition W2 completion requires its own previous verified slot")
            if child is not None and child["kind"] == FAX_FOUR_W2_FIRST_PLAY_SAVE and (
                header["kind"] != (
                    FAX_FOUR_W2_PUBLICATION_SAVE if child["sequence"] == 24 else FAX_FOUR_W2_FIRST_PLAY_SAVE
                )
            ):
                raise G2IntegrityError("Four-Edition W2 first play requires its original publication")
            if child is not None and child["kind"] == FAX_FOUR_W2_PUBLICATION_SAVE and (
                header["kind"] != FAX_FOUR_W1_COMPLETION_SAVE or header["sequence"] != 22
            ):
                raise G2IntegrityError("Four-Edition W2 publication requires exact completed W1 parent")
            if child is not None and child["kind"] == FAX_FOUR_W1_COMPLETION_SAVE and (
                header["kind"] != (
                    FAX_FOUR_W1_PILOT_SAVE if child["sequence"] == 14 else FAX_FOUR_W1_COMPLETION_SAVE
                )
            ):
                raise G2IntegrityError("Four-Edition W1 completion requires the true first-slot ancestor")
            if child is not None and child["kind"] == FAX_FOUR_W1_PILOT_SAVE and (
                header["kind"] != (
                    FAX_SETUP_FOUR_OPENING_FRAME
                    if child["sequence"] == 10 else FAX_FOUR_W1_PILOT_SAVE
                )
            ):
                raise G2IntegrityError("Four-Edition W1 Save does not follow its own inert opening frame")
            if child is not None and (
                (child["kind"] == FAX_SETUP_FOUR_FRESH_HEALTH and header["kind"] != FAX_SETUP_FOUR_PRESTART_DRAW)
                or (child["kind"] == FAX_SETUP_FOUR_OPENING_FRAME and header["kind"] != FAX_SETUP_FOUR_FRESH_HEALTH)
            ):
                raise G2IntegrityError("Four-Edition opening requires its exact separate lineage")
            if header["kind"] == FAX_SETUP_OPENING_FRAME and (
                header["sequence"] != 9
                or (child is not None and child["kind"] != FAX_W1_PILOT_SAVE)
            ):
                raise G2IntegrityError("Native FAX opening frame must be the ninth Saved revision")
            if header["kind"] == FAX_W1_PILOT_SAVE and (
                header["sequence"] not in (10, 11, 12) or len(header["steps"]) != 1
            ):
                raise G2IntegrityError("Experimental W1 requires exactly one step per bounded Save")
            if child is not None and child["kind"] == FAX_W1_PILOT_SAVE and (
                header["kind"] != (FAX_SETUP_OPENING_FRAME if child["sequence"] == 10 else FAX_W1_PILOT_SAVE)
            ):
                raise G2IntegrityError("Experimental W1 Save does not follow the authenticated frame")
            if header["kind"] == FAX_W1_COMPLETION_SAVE and (
                type(header["sequence"]) is not int
                or not 13 <= header["sequence"] <= FAX_W1_COMPLETION_MAX_SEQUENCE
                or len(header["steps"]) != 1
            ):
                raise G2IntegrityError("Experimental W1 completion requires one bounded Saved step")
            if child is not None and child["kind"] == FAX_W1_COMPLETION_SAVE and (
                header["kind"] != (
                    FAX_W1_PILOT_SAVE if child["sequence"] == 13 else FAX_W1_COMPLETION_SAVE
                )
            ):
                raise G2IntegrityError("Experimental W1 completion requires the original three-step pilot")
            if header["kind"] == FAX_W2_PUBLICATION_SAVE and (
                header["sequence"] != 22 or child is not None or len(header["steps"]) != 1
            ):
                raise G2IntegrityError("Experimental W2 publication must be one terminal Saved step at sequence 22")
            if child is not None and child["kind"] == FAX_W2_PUBLICATION_SAVE and (
                header["kind"] != FAX_W1_COMPLETION_SAVE or header["sequence"] != 21
            ):
                raise G2IntegrityError("Experimental W2 publication requires exact completed W1 parent")
            if child is not None and child["kind"] == FAX_SETUP_OPENING_FRAME and header["kind"] != FAX_SETUP_FRESH_HEALTH:
                raise G2IntegrityError("Native FAX opening frame requires its fresh Health parent")
            owner = header.get("sporting_branch_id", header["branch_id"])
            if sporting is None:
                sporting = owner
            if (owner != sporting or type(header["sequence"]) is not int
                    or header["sequence"] < 1):
                raise G2IntegrityError("Saved revision has a foreign sporting owner or sequence")
            if child is not None:
                child_schema, parent_schema = child.get("payload_schema_version"), header.get("payload_schema_version")
                if child_schema != parent_schema and (child_schema in NATIVE_SCHEMAS or parent_schema in NATIVE_SCHEMAS):
                    raise G2IntegrityError("Saved history crosses a native creation boundary")
                if child["kind"] == "g2_ledger_fork":
                    fork, change = child.get("fork") or {}, child["change_summary"]
                    if (not isinstance(fork, dict) or not isinstance(change, dict)
                            or child["sequence"] != 1 or child["branch_id"] == header["branch_id"]
                            or child["steps"]
                            or any(child[k] != header[k] for k in ("top", "components", "summary",
                                                                  "tour_fingerprint", "checkpoint_fingerprint"))
                            or fork.get("sporting_branch_id") != sporting
                            or fork.get("source_pointer") != header["branch_id"]
                            or change.get("forked_from_pointer") != header["branch_id"]
                            or change.get("forked_from_revision_id") != rid):
                        raise G2IntegrityError("Saved fork does not bind its actual source pointer")
                elif (child["branch_id"] != header["branch_id"]
                      or child["sequence"] != header["sequence"] + 1):
                    raise G2IntegrityError("Saved revision does not extend its own pointer sequence")
            chain.append((rid, root, header))
            parent, parent_root = header["parent_revision_id"], header["parent_root"]
            if header["kind"] in ROOT_KINDS:
                if header["kind"] == NATIVE_CREATION:
                    self._check_creation(header)
                elif header["kind"] == COMPACT_SNAPSHOT_BASE:
                    self._check_compact_snapshot_base(header)
                elif header["kind"] == EMPTY_CREATION:
                    if header["payload_schema_version"] != EMPTY_SCHEMA or header["steps"]:
                        raise G2IntegrityError("Invalid native manual creation history")
                elif header["kind"] == FAX_SETUP_CREATION:
                    if header["payload_schema_version"] != FAX_SETUP_SCHEMA or header["steps"]:
                        raise G2IntegrityError("Invalid neutral native FAX setup history")
                elif header.get("payload_schema_version") in NATIVE_SCHEMAS:
                    raise G2IntegrityError("Native creation cannot be relabelled as migration")
                if (parent is not None or parent_root is not None or header["sequence"] != 1
                        or (header["kind"] != COMPACT_SNAPSHOT_BASE and header["branch_id"] != sporting)):
                    if header["kind"] in (NATIVE_CREATION, EMPTY_CREATION, FAX_SETUP_CREATION, COMPACT_SNAPSHOT_BASE):
                        raise G2IntegrityError("Native creation has a foreign lineage")
                    raise G2IntegrityError("Migration revision has a foreign lineage")
                break
            if not isinstance(parent, str) or not parent or not isinstance(parent_root, str) or not parent_root:
                raise G2IntegrityError("Saved lineage does not reach its migration base")
            child, rid, root = header, parent, parent_root
        if not chain or chain[-1][2]["kind"] not in ROOT_KINDS:
            raise G2IntegrityError("Saved lineage does not reach its migration base")
        if sporting == branch_id and chain[0][2]["kind"] in (
            FAX_FOUR_W3_RESTORE_SAVE, FAX_FOUR_W3_RESUME_SAVE,
        ):
            from beta_engine.experiment_gen2.fax_four_w3_restore import restore_header

            indices = [i for i, (_, _, row) in enumerate(chain)
                       if row["kind"] == FAX_FOUR_W3_RESTORE_SAVE]
            if len(indices) != 1 or indices[0] > 9:
                raise G2IntegrityError("Four-Edition W3 resume exceeds its exact Restore scope")
            index = indices[0]
            rid_restore, _, restored = chain[index]
            # Physical ancestry reaches the original publication at sequence 33.
            target = chain[-33]
            if restored != restore_header(chain[index + 1], target, rid_restore):
                raise G2IntegrityError("Four-Edition W3 Restore differs from its owned publication")
        return chain

    def revision_root(self, revision_id):
        row = self.db.execute("SELECT root FROM l5_revisions WHERE revision_id=?", (revision_id,)).fetchone()
        return row[0] if row else None

    def branch_head(self, run_id, branch_id):
        """A sporting Branch can be shared across forks, a Saved HEAD cannot."""
        if run_id != self.run_id:
            raise G2IntegrityError("Branch lookup belongs to another Run")
        row = self.db.execute(
            "SELECT b.head_revision_id, b.head_root FROM l5_branches AS b "
            "JOIN l5_revisions AS r ON r.revision_id=b.head_revision_id "
            "AND r.root=b.head_root AND r.branch_id=b.branch_id WHERE b.branch_id=?",
            (branch_id,),
        ).fetchone()
        if row is None:
            raise G2IntegrityError(f"Branch {branch_id} has no HEAD with its own bound root")
        return row

    def move_branch(self, run_id, branch_id, revision_id, root, *, expected=None):
        if expected is None:
            self.db.execute("INSERT INTO l5_branches VALUES (?,?,?)", (branch_id, revision_id, root))
            return
        cur = self.db.execute(
            "UPDATE l5_branches SET head_revision_id=?, head_root=? WHERE branch_id=? AND head_revision_id=? "
            "AND head_root=?", (revision_id, root, branch_id, *expected))
        if cur.rowcount != 1:
            raise G2ConflictError("Branch HEAD changed; reopen and review again")

    def revision_count(self):
        return self.db.execute("SELECT count(*) FROM l5_revisions").fetchone()[0]

    def revision_numbering(self):
        """Revisions since the Run began: those of a migrated source count too."""
        row = self.db.execute("SELECT value FROM l5_meta WHERE key='revision_offset'").fetchone()
        return (int(row[0]) if row else 0) + self.revision_count()

    def set_revision_offset(self, offset):
        self.db.execute("INSERT OR REPLACE INTO l5_meta VALUES ('revision_offset', ?)", (str(int(offset)),))

    # ------------------------------------------------------------ locator cache
    def index_put(self, rows):
        self.db.executemany("INSERT OR IGNORE INTO l5_index VALUES (?,?,?,?)", rows)

    def index_get(self, kind, key):
        return self.db.execute("SELECT segment, position FROM l5_index WHERE kind=? AND key=?",
                               (kind, key)).fetchall()


# ---------------------------------------------------------------- Bloom filter

class Bloom:
    """Deterministic Bloom filter; its bytes are part of an authenticated page."""

    def __init__(self, m_bits, k, bits=None):
        self.m, self.k = m_bits, k
        self.bits = bytearray(bits) if bits is not None else bytearray((m_bits + 7) // 8)

    @classmethod
    def for_keys(cls, keys):
        n = max(1, len(keys))
        m = max(1024, n * 16)  # ~0.05 % false positives at k = 11
        bloom = cls(m, 11)
        for key in keys:
            bloom.add(key)
        return bloom

    def _positions(self, key):
        h = hashlib.sha256(key.encode()).digest()
        a, b = int.from_bytes(h[:8], "big"), int.from_bytes(h[8:16], "big") | 1
        return ((a + i * b) % self.m for i in range(self.k))

    def add(self, key):
        for p in self._positions(key):
            self.bits[p >> 3] |= 1 << (p & 7)

    def __contains__(self, key):
        return all(self.bits[p >> 3] & (1 << (p & 7)) for p in self._positions(key))

    def to_json(self):
        import base64

        return {"m": self.m, "k": self.k, "bits": base64.b64encode(bytes(self.bits)).decode()}

    @classmethod
    def from_json(cls, data):
        import base64

        return cls(data["m"], data["k"], base64.b64decode(data["bits"]))


# ---------------------------------------------------------------- closed sequences

class ClosedSeq:
    """Authenticated closed prefix of one logical sequence.

    ``base`` closed elements in segments; ``pages`` are frozen page digests
    (each page: ``PAGE`` segment digests + a Bloom filter of their keys);
    ``tail`` the segment digests of the open page. ``root`` commits to all.
    ``tail_keys`` (RAM) are the exact keys of the open page's segments.
    """

    __slots__ = ("base", "blooms", "name", "pages", "tail", "tail_keys")

    def __init__(self, name, base=0, pages=(), tail=()):
        self.name, self.base = name, base
        self.pages, self.tail = list(pages), list(tail)
        self.tail_keys = set()
        self.blooms = []  # (page digest, Bloom)

    def to_json(self):
        return {"base": self.base, "pages": list(self.pages), "tail": list(self.tail)}

    @property
    def root(self):
        return digest_text(u_text({"seq": self.name, **self.to_json()}))

    def copy(self):
        out = ClosedSeq(self.name, self.base, self.pages, self.tail)
        out.tail_keys, out.blooms = set(self.tail_keys), list(self.blooms)
        return out

    def load(self, store, *, keys=True):
        """Authenticate and load the open page's keys and the frozen pages' Bloom filters."""
        if not keys:
            return
        for digest in self.tail:
            segment = store.get_json(digest)
            self._check_segment(segment)
            self.tail_keys.update(segment.get("keys", ()))
        for digest in self.pages:
            page = store.get_json(digest)
            if page.get("kind") != "g2.l5.page.v1" or page.get("seq") != self.name:
                raise G2IntegrityError("Segment page has a foreign identity")
            self.blooms.append((digest, Bloom.from_json(page["bloom"])))

    def _check_segment(self, segment):
        if segment.get("kind") != "g2.l5.segment.v1" or segment.get("seq") != self.name:
            raise G2IntegrityError("Closed segment has a foreign identity")

    def append(self, store, elements, keys, *, start):
        """Close ``elements`` (digests) as one new segment; returns the segment digest."""
        if start != self.base:
            raise G2IntegrityError("Closed segment does not continue its sequence")
        segment = {"kind": "g2.l5.segment.v1", "seq": self.name, "start": start,
                   "elements": list(elements), "keys": sorted(keys)}
        digest = store.put_blob(u_text(segment))
        self.tail.append(digest)
        self.tail_keys.update(keys)
        self.base += len(elements)
        if len(self.tail) >= PAGE:
            self._freeze(store)
        return digest

    def _freeze(self, store):
        keys = sorted(self.tail_keys)
        bloom = Bloom.for_keys(keys)
        page = {"kind": "g2.l5.page.v1", "seq": self.name, "segments": list(self.tail), "bloom": bloom.to_json()}
        digest = store.put_blob(u_text(page))
        self.pages.append(digest)
        self.blooms.append((digest, bloom))
        self.tail, self.tail_keys = [], set()

    def contains(self, store, key, *, likely=()):
        """Exact, authenticated membership of ``key`` among the closed keys.

        ``likely`` segments of a page are read first. No other segment counts, and an
        absent key still needs the whole page. The search ends at the segment that holds
        the key, so damage in the page's other segments may stay unseen here. The answer
        itself always comes from an authenticated segment of this page.
        """
        if key in self.tail_keys:
            return True
        for digest, bloom in self.blooms:
            if key in bloom:
                store.counters.bloom_positive += 1
                page = store.get_json(digest)
                for seg_digest in sorted(page["segments"], key=lambda digest: digest not in likely):
                    segment = store.get_json(seg_digest)
                    store.counters.segments_loaded += 1
                    if key in segment.get("keys", ()):
                        return True
        return False

    def segments(self, store):
        """All closed segment digests in order (reads the frozen pages)."""
        out = []
        for digest in self.pages:
            out.extend(store.get_json(digest)["segments"])
        return out + list(self.tail)

    def element_digests(self, store):
        """All closed element digests in order (O(H): audit / replay only)."""
        out = []
        for digest in self.segments(store):
            segment = store.get_json(digest)
            self._check_segment(segment)
            if segment["start"] != len(out):
                raise G2IntegrityError("Closed segments are not contiguous")
            out.extend(segment["elements"])
        if len(out) != self.base:
            raise G2IntegrityError("Closed segments do not add up to their base")
        return out


def closed_digests(store, run_id, branch_id):
    """Element digests of every closed sequence at a branch HEAD (cold tier; O(H) listing)."""
    rid, root = store.branch_head(run_id, branch_id)
    summary = store.get_json(store.read_header(run_id, rid, root)["summary"])
    out = []
    for name, data in summary["closed"].items():
        out.extend(ClosedSeq(name, data["base"], data["pages"], data["tail"]).element_digests(store))
    return out
