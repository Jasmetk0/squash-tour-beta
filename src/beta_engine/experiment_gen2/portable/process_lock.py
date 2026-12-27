"""Cross-process advisory file locking for portable storage recovery and import commits."""

from __future__ import annotations

import os
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from beta_engine.experiment_gen2.portable.models import PortableArchiveError

_LOCK_FILENAME = ".portable-storage.lock"


def _try_lock_fd(fd: int) -> bool:
    if os.name == "nt":
        import msvcrt

        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            return True
        except OSError:
            return False
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        return True
    except BlockingIOError:
        return False


def _unlock_fd(fd: int) -> None:
    if os.name == "nt":
        import msvcrt

        try:
            os.lseek(fd, 0, os.SEEK_SET)
            msvcrt.locking(fd, msvcrt.LK_UNLCK, 1)
        except OSError:
            pass
        return
    import fcntl

    try:
        fcntl.flock(fd, fcntl.LOCK_UN)
    except OSError:
        pass


@contextmanager
def portable_storage_lock(root: Path, *, timeout: float = 5.0) -> Iterator[None]:
    """Serialize cross-process startup recovery and import commits on one managed root.

    Operating model: Gen II Managed Admin is single-operator, single-server per storage root.
    This OS advisory lock guards accidental concurrent CLI/server launches from interleaving
    crash recovery, file swaps, and catalogue updates.
    """
    lock_dir = Path(root).absolute()
    lock_dir.mkdir(mode=0o700, exist_ok=True)
    lock_path = lock_dir / _LOCK_FILENAME
    flags = os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0)
    fd = os.open(lock_path, flags, 0o600)
    acquired = False
    try:
        # Ensure at least 1 byte exists for Windows msvcrt byte-range locking.
        if os.fstat(fd).st_size == 0:
            os.write(fd, b"\0")
        deadline = time.monotonic() + max(0.0, timeout)
        while True:
            if _try_lock_fd(fd):
                acquired = True
                break
            if time.monotonic() >= deadline:
                raise PortableArchiveError(
                    "storage_locked",
                    "Another process is currently performing a portable storage operation on this installation",
                )
            time.sleep(0.02)
        yield
    finally:
        if acquired:
            _unlock_fd(fd)
        os.close(fd)
