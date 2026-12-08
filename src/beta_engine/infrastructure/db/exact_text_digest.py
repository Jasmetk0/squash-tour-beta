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

DIGESTS = "exact_text_sha256"

# Characters per update. hashlib releases the GIL while it hashes one update of
# more than 2 KiB, so a helper thread hashes while the caller keeps working; it
# needs the GIL only to copy and encode each chunk.
_BACKGROUND_CHUNK_CHARACTERS = 8 * 1024 * 1024


def physical_text_sha256(cache, *, run_id, revision_id, column, text):
    """Digest one text of an ACTUAL row the physical read cache now retains."""
    known = cache.get(DIGESTS, {}).get((run_id, revision_id, column)) if cache is not None else None
    if known is not None and known[0] is text:
        return known[1]  # this exact string object was hashed in this snapshot
    digest = hashlib.sha256(text.encode("utf-8")).digest()
    if cache is not None and type(text) is str:
        cache.setdefault(DIGESTS, {})[(run_id, revision_id, column)] = (text, digest)
    return digest


class BackgroundTextDigests:
    """SHA-256 of one exact ``str`` and of framed byte ranges of it, off-thread.

    ``hashlib`` releases the GIL while it hashes an update of more than 2 KiB,
    so helper threads hash while the caller keeps working (e.g. proving the
    same text canonical). Every result is computed here from the UTF-8 encoding
    of exactly this string object, which the helper holds; nothing is declared,
    stored or taken from elsewhere. The text is encoded once, in chunks;
    encoding code-point chunks separately yields exactly the bytes of encoding
    the whole text (UTF-8 encodes each code point independently).

    ``digest()`` waits for ``sha256(text.encode('utf-8')).digest()`` or raises
    what that computation raises. ``start_ranges(jobs)`` then hashes, in a
    second helper, ``prefix + encoded[start:end] + suffix`` for each
    ``(key, prefix, start, end, suffix)``; ``ranges()`` waits for the
    ``{key: hexdigest}`` and drops the encoded bytes. Offsets are byte offsets:
    a range that is not the whole text is accepted only for an ASCII text,
    whose character offsets are its byte offsets.
    """

    def __init__(self, text):
        if type(text) is not str:
            raise TypeError("BackgroundTextDigests requires a str")
        self._text = text
        self._chunks = None
        self._digest = None
        self._error = None
        self._ranges = None
        self._range_worker = None
        self._worker = threading.Thread(target=self._encode_and_hash, name="exact-text-sha256", daemon=True)
        self._worker.start()

    def _encode_and_hash(self):
        try:
            text, chunks, digest = self._text, [], hashlib.sha256()
            for start in range(0, len(text), _BACKGROUND_CHUNK_CHARACTERS):
                chunk = text[start:start + _BACKGROUND_CHUNK_CHARACTERS].encode("utf-8")
                digest.update(chunk)
                chunks.append(chunk)
            self._chunks = chunks
            self._digest = digest.digest()
        except BaseException as exc:  # re-raised in the caller's thread
            self._error = exc

    def digest(self):
        self._worker.join()
        if self._error is not None:
            raise self._error
        return self._digest

    @property
    def is_ascii(self):
        """True when the encoded length equals the character count (ASCII only)."""
        self.digest()
        return sum(len(chunk) for chunk in self._chunks) == len(self._text)

    def start_ranges(self, jobs, escape_checked=()):
        """Hash ``prefix + encoded[start:end] + suffix`` per job in a helper thread.

        A job whose key is in ``escape_checked`` yields ``None`` instead when its
        range contains the two bytes ``\\u`` (as ``canonical_text._span_digest``).
        """
        self.digest()
        if self._range_worker is not None:
            raise RuntimeError("ranges were already started")
        total = len(self._text)
        checked = []
        whole_only = not self.is_ascii
        for key, prefix, start, end, suffix in jobs:
            if (type(prefix) is not bytes or type(suffix) is not bytes or type(start) is not int
                    or type(end) is not int or not 0 <= start <= end <= total):
                raise ValueError("invalid range job")
            if whole_only and (start, end) != (0, total):
                continue  # character offsets are not byte offsets here
            if whole_only:
                end = sum(len(chunk) for chunk in self._chunks)
            checked.append((key, prefix, start, end, suffix))
        chunks, outcome, escape_checked = self._chunks, {}, frozenset(escape_checked)

        def run():
            try:
                any_escape = bool(escape_checked) and _contains_escape(chunks, 0, None)
                for key, prefix, start, end, suffix in checked:
                    if key in escape_checked and any_escape and _contains_escape(chunks, start, end):
                        outcome[key] = None
                        continue
                    digest = hashlib.sha256(prefix)
                    offset = 0
                    for chunk in chunks:
                        low, high = max(start - offset, 0), min(end - offset, len(chunk))
                        if low < high:
                            digest.update(memoryview(chunk)[low:high])
                        offset += len(chunk)
                        if offset >= end:
                            break
                    digest.update(suffix)
                    outcome[key] = digest.hexdigest()
            except BaseException as exc:
                outcome.clear()
                outcome[_RANGE_ERROR] = exc

        self._ranges = outcome
        self._range_worker = threading.Thread(target=run, name="exact-text-ranges", daemon=True)
        self._range_worker.start()

    def ranges(self):
        """``{key: hexdigest}`` of the started jobs (empty if none were started)."""
        if self._range_worker is None:
            self._chunks = None
            return {}
        self._range_worker.join()
        self._chunks = None
        outcome = self._ranges
        if _RANGE_ERROR in outcome:
            raise outcome[_RANGE_ERROR]
        return dict(outcome)


_RANGE_ERROR = object()
_ESCAPE = b"\\u"
_ESCAPE_SCAN_BYTES = 1024 * 1024  # holds the GIL per scan step: keep it short


def _contains_escape(chunks, start, end):
    """True when ``b''.join(chunks)[start:end]`` contains ``b'\\u'``."""
    offset, previous_backslash = 0, False
    for chunk in chunks:
        size = len(chunk)
        low = max(start - offset, 0)
        high = size if end is None else min(end - offset, size)
        if low < high:
            if previous_backslash and chunk[low:low + 1] == b"u":
                return True
            for step in range(low, high, _ESCAPE_SCAN_BYTES):
                # Overlap one byte so an escape across steps is found.
                if chunk.find(_ESCAPE, step, min(step + _ESCAPE_SCAN_BYTES + 1, high)) != -1:
                    return True
            previous_backslash = chunk[high - 1:high] == b"\\"
        else:
            previous_backslash = False
        offset += size
        if end is not None and offset >= end:
            break
    return False


def sha256_in_background(text):
    """Start ``sha256(text.encode('utf-8')).digest()`` of this exact ``str``.

    Returns a callable that waits for and returns that digest, or raises what
    the same computation raises (e.g. ``UnicodeEncodeError``).
    """
    hasher = BackgroundTextDigests(text)

    def result():
        try:
            return hasher.digest()
        finally:
            hasher.ranges()  # drop the encoded chunks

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
