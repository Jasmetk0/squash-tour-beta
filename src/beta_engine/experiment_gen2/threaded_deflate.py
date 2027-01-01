"""Opt-in: compress one large stored text on several cores.

zlib compresses a text as one serial stream. The body is only an envelope: a
blob is named by the SHA-256 of its uncompressed text, and every read inflates
the complete body and proves that digest. So the text may be deflated in parts,
each with the 32 KiB before it as its dictionary, and joined to one ordinary
zlib stream (RFC 1950 and 1951, the method of pigz). Any zlib reader accepts
it, also a version of the engine without this module. The size stays the same
within a fraction of a percent, the compressed bytes differ.

``SQUASH_GEN2_THREADED_DEFLATE=1`` enables it for texts from 1 MiB.

A Save spends most of its time here, on the one text of the round that was just
played. ``Ahead`` starts these texts when the step is in the Working Draft and
hands the same bytes to the Save, which waits only for what is not ready yet.
"""

import os
import threading
import zlib
from concurrent.futures import ThreadPoolExecutor

from beta_engine.experiment_gen2.inspection_budget import _cpu_budget

FLAG = "SQUASH_GEN2_THREADED_DEFLATE"
MIN_BYTES = 1 << 20
PART_BYTES = 1 << 19
WINDOW = 1 << 15
_LOCK = threading.Lock()
_POOL = None


def _pool():
    global _POOL
    with _LOCK:
        if _POOL is None:
            _POOL = ThreadPoolExecutor(min(4, _cpu_budget()), thread_name_prefix="g2-deflate")
        return _POOL


def _part(raw, start, level):
    dictionary = (raw[start - WINDOW:start],) if start else ()
    stream = zlib.compressobj(level, zlib.DEFLATED, -zlib.MAX_WBITS, zlib.DEF_MEM_LEVEL,
                              zlib.Z_DEFAULT_STRATEGY, *dictionary)
    end = start + PART_BYTES
    body = stream.compress(raw[start:end])
    # A sync flush ends on a byte boundary without ending the stream.
    return body + stream.flush(zlib.Z_FINISH if end >= len(raw) else zlib.Z_SYNC_FLUSH)


def _enabled(size):
    return os.environ.get(FLAG) == "1" and size >= MIN_BYTES and _cpu_budget() >= 2


def _started(raw, level):
    """The running parts of the stream of ``raw`` and its checksum."""
    view = memoryview(raw)
    return ([_pool().submit(_part, view, start, level) for start in range(0, len(raw), PART_BYTES)],
            _pool().submit(zlib.adler32, view))


def _joined(started, level):
    parts, checksum = started
    return b"".join((zlib.compress(b"", level)[:2], *(part.result() for part in parts),
                     checksum.result().to_bytes(4, "big")))


def compress(raw, level):
    """A complete zlib stream of ``raw``."""
    if not _enabled(len(raw)):
        return zlib.compress(raw, level)
    return _joined(_started(raw, level), level)


class Ahead:
    """Bodies of staged texts that a later Save will store, each bound to the very text it was made from."""

    def __init__(self):
        self._bodies = {}  # digest -> (text, level, running parts)

    def start(self, texts, level):
        """Begin with ``texts`` and forget all others. Never fails: what cannot start is compressed by the Save."""
        self._drop([digest for digest in self._bodies if digest not in texts])
        try:
            for digest, text in texts.items():
                if digest not in self._bodies and _enabled(len(text)):
                    raw = text if type(text) is bytes else text.encode()
                    self._bodies[digest] = text, level, _started(raw, level)
        except Exception:  # no memory or no thread, for example while the process ends
            self.clear()

    def take(self, digest, text, level):
        """The body of exactly this text, or None."""
        known = self._bodies.pop(digest, None)
        if known is None or known[0] is not text or known[1] != level:
            return None
        try:
            return _joined(known[2], level)
        except Exception:
            return None

    def clear(self):
        self._drop(list(self._bodies))

    def _drop(self, digests):
        for digest in digests:
            parts, checksum = self._bodies.pop(digest)[2]
            for part in (*parts, checksum):
                part.cancel()
