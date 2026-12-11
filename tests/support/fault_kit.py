"""Portable fault-injection kit (Resilience V3) for any engine generation.

One import surface for the bounded, host-safe faults that V1-V3 proved
useful. It is deliberately independent of Generation I internals, so a future
Generation II writer can adopt it as an acceptance gate unchanged (Gen II
itself is not touched here). Every fault is confined to a disposable copy,
a child process or a RAM-bounded volume; nothing fills the real disk or
exhausts host memory.

=====================  ===========================================  ==============
Fault                  How (real unless noted)                      Helper
=====================  ===========================================  ==============
SQLITE_FULL            ``PRAGMA max_page_count`` at current size     ``StorageFaultInjector``
SQLITE_BUSY            a real second writer holds BEGIN IMMEDIATE    ``StorageFaultInjector``
ENOSPC                 a small tmpfs (RAM-bounded) volume            ``small_volume``
EFBIG / refused write  ``RLIMIT_FSIZE`` in a child process           ``child_python(fsize=)``
Process kill           ``os._exit`` at a named phase in a child      ``child_python`` + ``kill_at``
Kill around COMMIT     separate server process (first write/        ``tests.support.crash_server``
                       before/after COMMIT)
Memory budget          soft ``RLIMIT_AS`` of a child server (prlimit) ``MemoryBudget``
Damaged file           byte flip / truncation / page overwrite       ``flip_byte``, ``truncate_half``
=====================  ===========================================  ==============

Checks that pair with them: ``logical_dump`` (every row, layout-free),
``integrity`` (``PRAGMA integrity_check``) and an uninterrupted control run.
"""

from __future__ import annotations

import contextlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

from tests.support.storage_faults import (  # noqa: F401 - re-exported kit surface
    StorageFaultInjector,
    compact_copy,
    engine_of,
    integrity,
    logical_dump,
)

ROOT = Path(__file__).resolve().parents[2]
KILLED = 86


def kill_at(phase: str) -> str:
    """Source of a ``hook(name)`` that ends the child process at ``phase`` (no cleanup)."""
    return f"(lambda name: os._exit({KILLED}) if name == {phase!r} else None)"


def child_python(code: str, *, fsize: int | None = None, timeout: int = 300) -> subprocess.CompletedProcess:
    """Run ``code`` in a fresh interpreter with the repository importable.

    ``fsize`` sets the child's ``RLIMIT_FSIZE`` (Linux/macOS): the kernel then
    refuses any write past that size with EFBIG instead of a signal. Only the
    child is limited.
    """
    prelude = "import json, os, sys\n"
    if fsize is not None:
        prelude += (
            "import resource, signal\n"
            "signal.signal(signal.SIGXFSZ, signal.SIG_IGN)\n"
            f"resource.setrlimit(resource.RLIMIT_FSIZE, ({fsize}, resource.RLIM_INFINITY))\n"
        )
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT / "src"), str(ROOT)])}
    return subprocess.run([sys.executable, "-c", prelude + code], cwd=ROOT, env=env,
                          capture_output=True, text=True, timeout=timeout)


@contextlib.contextmanager
def small_volume(path: Path, size_bytes: int):
    """A real, RAM-bounded volume of ``size_bytes`` at ``path`` that genuinely fills up.

    Needs permission to mount tmpfs (root on Linux). Elsewhere the test is
    skipped, and that skip is not a pass.
    """
    if not sys.platform.startswith("linux"):
        pytest.skip("tmpfs volumes are Linux-only")
    path.mkdir(parents=True, exist_ok=True)
    mounted = subprocess.run(
        ["mount", "-t", "tmpfs", "-o", f"size={size_bytes},mode=0700", "tmpfs", str(path)],
        capture_output=True, text=True,
    )
    if mounted.returncode != 0:
        pytest.skip("cannot mount a bounded tmpfs here (needs root): " + mounted.stderr.strip()[:200])
    try:
        yield path
    finally:
        subprocess.run(["umount", "-l", str(path)], capture_output=True)


def fill_leaving(volume: Path, free_bytes: int) -> Path:
    """Occupy a volume until only about ``free_bytes`` remain (inside the small volume only)."""
    import shutil

    filler = volume / "filler.bin"
    remaining = shutil.disk_usage(volume).free - free_bytes
    with open(filler, "wb") as handle:
        chunk = b"\0" * (1024 * 1024)
        while remaining > 0:
            handle.write(chunk[: min(len(chunk), remaining)])
            remaining -= len(chunk)
    return filler


def flip_byte(path: Path, offset: int) -> None:
    with open(path, "r+b") as handle:
        handle.seek(offset)
        value = handle.read(1)
        handle.seek(offset)
        handle.write(bytes([value[0] ^ 0xFF]))


def truncate_half(path: Path) -> None:
    with open(path, "r+b") as handle:
        handle.truncate(path.stat().st_size // 2)


class MemoryBudget:
    """Soft address-space limit on one child process (never this process or the host)."""

    def __init__(self, pid: int):
        import resource

        self._resource = resource
        self.pid = pid
        self.original = resource.prlimit(pid, resource.RLIMIT_AS)

    def tighten(self, below_current: int = 32 * 2**20) -> None:
        size = 0
        for line in Path(f"/proc/{self.pid}/status").read_text().splitlines():
            if line.startswith("VmSize:"):
                size = int(line.split()[1]) * 1024
        self._resource.prlimit(self.pid, self._resource.RLIMIT_AS, (size - below_current, self.original[1]))

    def lift(self) -> None:
        self._resource.prlimit(self.pid, self._resource.RLIMIT_AS, self.original)
