"""Measure Linux page-cache residency for one newly made, private benchmark copy."""

import ctypes
import mmap
import os
import sys


def _resident(stream, size):
    """Count resident pages without reading or faulting in their contents."""
    pages = (size + mmap.PAGESIZE - 1) // mmap.PAGESIZE
    values = (ctypes.c_ubyte * pages)()
    mincore = ctypes.CDLL(None, use_errno=True).mincore
    mincore.argtypes = ctypes.c_void_p, ctypes.c_size_t, ctypes.POINTER(ctypes.c_ubyte)
    mincore.restype = ctypes.c_int
    with mmap.mmap(stream.fileno(), size, access=mmap.ACCESS_COPY) as mapping:
        address = ctypes.addressof(ctypes.c_char.from_buffer(mapping))
        if mincore(address, size, values):
            code = ctypes.get_errno()
            raise OSError(code, os.strerror(code))
    return sum(value & 1 for value in values)


def cold_copy(path):
    """Request eviction of only this file, then require zero resident pages.

    This cannot evict device or host caches below the guest kernel. Never call
    on a source database. The benchmark owns and has closed its private copy.
    """
    if not sys.platform.startswith("linux") or not hasattr(os, "posix_fadvise"):
        raise RuntimeError("The page-cache probe requires Linux with posix_fadvise")
    if path.is_symlink() or not path.is_file():
        raise ValueError("Expected a private regular file")
    with path.open("rb") as stream:
        fd = stream.fileno()
        info = os.fstat(fd)
        if info.st_nlink != 1 or info.st_uid != os.geteuid() or not info.st_size:
            raise ValueError("Expected a non-empty, private file owned by the worker")
        os.fsync(fd)
        initial = _resident(stream, info.st_size)
        os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
        remaining = _resident(stream, info.st_size)
        if remaining:
            raise RuntimeError(f"Private copy still has {remaining} resident pages")
    return {
        "mode": "linux-mincore",
        "page_bytes": mmap.PAGESIZE,
        "pages": (info.st_size + mmap.PAGESIZE - 1) // mmap.PAGESIZE,
        "resident_before": initial,
        "resident_after": remaining,
    }
