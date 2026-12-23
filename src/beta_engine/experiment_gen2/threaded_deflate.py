"""Opt-in: compress one large stored text on several cores.

zlib compresses a text as one serial stream. The body is only an envelope: a
blob is named by the SHA-256 of its uncompressed text, and every read inflates
the complete body and proves that digest. So the text may be deflated in parts,
each with the 32 KiB before it as its dictionary, and joined to one ordinary
zlib stream (RFC 1950 and 1951, the method of pigz). Any zlib reader accepts
it, also a version of the engine without this module. The size stays the same
within a fraction of a percent, the compressed bytes differ.

``SQUASH_GEN2_THREADED_DEFLATE=1`` enables it for texts from 1 MiB.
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


def compress(raw, level):
    """A complete zlib stream of ``raw``."""
    if os.environ.get(FLAG) != "1" or len(raw) < MIN_BYTES or _cpu_budget() < 2:
        return zlib.compress(raw, level)
    view = memoryview(raw)
    parts = _pool().map(lambda start: _part(view, start, level), range(0, len(raw), PART_BYTES))
    checksum = zlib.adler32(raw)
    header = zlib.compress(b"", level)[:2]
    return b"".join((header, *parts, checksum.to_bytes(4, "big")))
