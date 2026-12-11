"""SHA-256 of exact stored Saved Revision text, computed once per read snapshot.

One Saved read walks the complete lineage and needs the digest of every physical
``payload_json``/``change_summary_json`` in several independent gates (routing,
validation signature, actual dependency graph, origin projections). Those gates
re-encoded and re-hashed the same multi-megabyte strings three or more times per
revision per request.

This is a pure function cache, never an authority:

* every returned value is ``sha256(text.encode('utf-8')).digest()`` of the text
  passed in;
* the only stored digests belong to texts that the native physical read cache
  of the current SQLite snapshot already holds (the actual row it just read).
  A caller's text reuses such a digest only when it is that same ``str`` object
  or byte-for-byte equal to it (``==`` of two exact ``str`` values). A different,
  stale or tampered text is hashed on its own;
* nothing is stored for any other text (besides the text of an ORM row that the
  same snapshot cache already retains), so no additional string is kept alive,
  and the memo disappears with its read snapshot/proof scope. No identifier,
  declared hash or earlier request can supply a digest for different bytes.
"""

import hashlib
import threading
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager, nullcontext
from contextvars import ContextVar

DIGESTS = "exact_text_sha256"

# Characters per update. hashlib releases the GIL while it hashes one update of
# more than 2 KiB, so a helper thread hashes while the caller keeps working; it
# needs the GIL only to copy and encode each chunk. A 1 MiB chunk and its
# encoding stay in the CPU cache: on the cold W16 lineage (~10 GB of text) 8 MiB
# chunks spent more than half of the helper's time copying through memory, and
# the caller waited for the GIL during each of those longer copies.
_BACKGROUND_CHUNK_CHARACTERS = 1024 * 1024


def physical_text_sha256(cache, *, run_id, revision_id, column, text):
    """Digest one text of an ACTUAL row the physical read cache now retains."""
    known = cache.get(DIGESTS, {}).get((run_id, revision_id, column)) if cache is not None else None
    if known is not None and known[0] is text:
        return known[1]  # this exact string object was hashed in this snapshot
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    if cache is not None and type(text) is str:
        cache.setdefault(DIGESTS, {})[(run_id, revision_id, column)] = (text, digest)
    return digest


def sha256_in_background(text, *, framed=None):
    """Start ``sha256(text.encode('utf-8')).digest()`` of this exact ``str``.

    Returns a callable that waits for and returns that digest, or raises what
    the same computation raises (e.g. ``UnicodeEncodeError``). The helper
    thread holds the string object itself, so the digest is of exactly these
    characters. Encoding code-point chunks separately yields exactly the bytes
    of encoding the whole text (UTF-8 encodes each code point independently).
    Nothing is retained after the result is taken.

    With ``framed=(prefix, suffix)`` (two ``bytes``) the same encoded chunks
    also feed ``sha256(prefix + text.encode('utf-8') + suffix)``, and the
    callable returns ``(digest, framed_hexdigest)``: both digests of exactly
    these characters from one pass over them.
    """
    if type(text) is not str:
        raise TypeError("sha256_in_background requires a str")
    if framed is not None and (
            type(framed) is not tuple or len(framed) != 2 or any(type(part) is not bytes for part in framed)):
        raise TypeError("framed must be a (prefix, suffix) tuple of bytes")
    outcome = {}

    def run():
        try:
            digest = hashlib.sha256()
            frame = hashlib.sha256(framed[0]) if framed is not None else None
            # Independent SHA streams over the very same immutable UTF-8 bytes.
            # Only one update per stream may be in flight, preserving order and
            # bounding scratch space to a chunk. Small or unframed inputs keep
            # the single-worker path.
            parallel = frame is not None and len(text) >= _BACKGROUND_CHUNK_CHARACTERS
            with (ThreadPoolExecutor(max_workers=1) if parallel else nullcontext()) as pool:
                for start in range(0, len(text), _BACKGROUND_CHUNK_CHARACTERS):
                    chunk = text[start:start + _BACKGROUND_CHUNK_CHARACTERS].encode("utf-8")
                    pending = pool.submit(frame.update, chunk) if pool is not None else None
                    digest.update(chunk)
                    if pending is not None:
                        pending.result()
                    elif frame is not None:
                        frame.update(chunk)
            outcome["digest"] = digest.digest()
            if frame is not None:
                frame.update(framed[1])
                outcome["framed"] = frame.hexdigest()
        except BaseException as exc:  # re-raised in the caller's thread
            outcome["error"] = exc

    worker = threading.Thread(target=run, name="exact-text-sha256", daemon=True)
    worker.start()

    def result():
        worker.join()
        if "error" in outcome:
            raise outcome["error"]
        if framed is not None:
            return outcome["digest"], outcome["framed"]
        return outcome["digest"]

    return result


def remember_physical_text_sha256(cache, *, run_id, revision_id, column, text, digest):
    """Record ``digest``, which the caller computed as ``sha256`` of exactly ``text``.

    Only for a text of an ACTUAL row the physical read cache now retains, as
    ``physical_text_sha256`` would record it after hashing the same object.
    """
    if cache is not None and type(text) is str and type(digest) is bytes and len(digest) == 32:
        cache.setdefault(DIGESTS, {})[(run_id, revision_id, column)] = (text, digest)


def unloaded_column(row, column):
    """True when an ORM row has not loaded ``column`` (e.g. a deferred payload).

    Reading such an attribute would load it from SQLite; its value IS the
    actual stored value, not an in-memory copy that could differ from it.
    """
    from sqlalchemy import inspect

    state = inspect(row, raiseerr=False)
    return state is not None and column in state.unloaded


def row_text_sha256(row, column):
    """``sha256`` of one Saved Revision column of an ORM row, without rehashing.

    Looks up the current native read scope's physical row cache for the same
    session without touching the session (no autobegin, flush or query).
    A column the ORM row has not loaded is the actual stored text itself: its
    digest is taken from the physical reader of the current snapshot (which
    may authenticate a Saved v2 text by envelope and re-hashed nodes) instead
    of materializing the text into the row.
    """
    if unloaded_column(row, column):
        from beta_engine.infrastructure.db.native_fork_runtime_state import stored_column_sha256

        digest = stored_column_sha256(row, column)
        if digest is not None:
            return digest
    text = getattr(row, column)
    known = entry = None
    if type(text) is str:
        from sqlalchemy import inspect

        from beta_engine.infrastructure.db.native_fork_runtime_state import _proofs

        memo = _proofs.get()
        state = inspect(row, raiseerr=False) if memo is not None else None
        session = getattr(state, "session", None)
        entry = memo.get(("native_dependency_physical_rows", session)) if session is not None else None
        if entry is not None:
            known = entry[1].get(DIGESTS, {}).get(
                (getattr(row, "run_id", None), getattr(row, "revision_id", None), column))
    if known is not None and type(known[0]) is str and (known[0] is text or known[0] == text):
        return known[1]
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    if entry is not None and type(text) is str and entry[1].get("retained_models", {}).get(
            (getattr(row, "run_id", None), getattr(row, "revision_id", None))) is row:
        # A row this snapshot retains (native_fork_runtime_state.retain_saved_model)
        # already keeps its string alive; remember the digest of that exact object
        # so the physical reader does not hash the same characters again.
        entry[1].setdefault(DIGESTS, {})[(row.run_id, row.revision_id, column)] = (text, digest)
    return digest


# Framed digests ``sha256(prefix + text + suffix)`` computed in ONE cold lineage
# walk, by the digest of the exact text they framed. A Saved Revision content
# hash is such a framed digest of its stored canonical payload text: the walk's
# proof pass hashes each historical text anyway (for its release) and can feed
# the same encoded chunks to the content hash frame, while the validation pass
# re-reads the text and would hash it again. A hit requires
#
#     (sha256(text), len(text), prefix, suffix)
#
# where ``sha256(text)`` was computed from, or bound to, the ACTUAL characters by
# the caller (never a declared, stored or row hash) and the frame bytes are equal.
# Then the framed input is the same byte sequence (SHA-256 collision resistance,
# as every Saved digest binding already assumes). Digests and frames only, no
# text; bounded; it exists only inside ``framed_digest_scope`` and dies with it.
_framed_digests = ContextVar("exact_text_framed_digests", default=None)
MAX_FRAMED_DIGESTS = 4096
MAX_FRAMED_DIGEST_FRAME_BYTES = 16 * 1024 * 1024


@contextmanager
def framed_digest_scope():
    """Remember framed digests by exact text digest inside one walk (outermost scope)."""
    token = _framed_digests.set({"entries": {}, "frame_bytes": 0}) if _framed_digests.get() is None else None
    try:
        yield
    finally:
        if token is not None:
            _framed_digests.reset(token)


def _framed_key(text_sha256, length, prefix, suffix):
    if (type(text_sha256) is not bytes or len(text_sha256) != 32 or type(length) is not int
            or type(prefix) is not bytes or type(suffix) is not bytes):
        return None
    return text_sha256, length, prefix, suffix


def remember_framed_sha256(text_sha256, length, prefix, suffix, hexdigest):
    """Record ``sha256(prefix + text + suffix)`` computed with ``sha256(text)``.

    Both digests must come from the same pass over exactly the same characters
    (``sha256_in_background(text, framed=...)``). Nothing is recorded outside a
    scope or beyond its bounds.
    """
    memo = _framed_digests.get()
    key = _framed_key(text_sha256, length, prefix, suffix)
    if memo is None or key is None or type(hexdigest) is not str:
        return False
    entries = memo["entries"]
    frame_bytes = memo["frame_bytes"] + len(prefix) + len(suffix)
    if key in entries or len(entries) >= MAX_FRAMED_DIGESTS or frame_bytes > MAX_FRAMED_DIGEST_FRAME_BYTES:
        return False
    entries[key] = hexdigest
    memo["frame_bytes"] = frame_bytes
    return True


def known_framed_sha256(text_sha256, length, prefix, suffix):
    """A framed digest remembered in this walk for the same text digest and frame, or None."""
    memo = _framed_digests.get()
    key = _framed_key(text_sha256, length, prefix, suffix) if memo is not None else None
    return memo["entries"].get(key) if key is not None else None
