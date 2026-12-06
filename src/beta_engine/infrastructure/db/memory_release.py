"""Hand freed memory of a heavy native operation back before its next memory-heavy stage.

A long-Run Restore decodes the same multi-hundred-MB Saved state several times in
one transaction. Reference counting frees the acyclic objects immediately, but
(1) the ORM session and decoded evidence leave cyclic garbage that only the cyclic
collector reclaims, and (2) glibc keeps freed blocks of non-main arenas in its free
lists (measured 430 MiB of 1.5 GiB after one cold Inspect of a 60-revision Run).

``release_freed_memory`` runs one full collection and asks glibc to return free
pages. It never changes a value, a validation, an ordering or a result: only *when*
already-unreachable memory is reclaimed. Platforms without ``malloc_trim`` (Windows,
macOS, musl) only get the collection.
"""

from __future__ import annotations

import ctypes
import gc

_trim = None
_resolved = False


def _malloc_trim():
    global _trim, _resolved
    if not _resolved:
        _resolved = True
        try:
            _trim = ctypes.CDLL("libc.so.6").malloc_trim
            _trim.argtypes = [ctypes.c_size_t]
            _trim.restype = ctypes.c_int
        except (OSError, AttributeError):
            _trim = None
    return _trim


def release_freed_memory() -> None:
    gc.collect()
    trim = _malloc_trim()
    if trim is not None:
        trim(0)
