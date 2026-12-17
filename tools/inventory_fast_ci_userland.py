"""Inventory file-backed executable mappings of a focused Linux Python process.

Diagnostic only. This is not a trusted attestation, a proof of host equivalence,
or a replacement for the Fast CI aggregate. It does not inspect subprocesses,
unexecuted import branches, data files, or anonymous/kernel mappings.
"""

from __future__ import annotations

# Preload the stdlib/wheel native entry points used by the bounded hypothesis.
import _sqlite3
import argparse
import bz2
from hashlib import file_digest
import json
import lzma
import os
from pathlib import Path
import platform
import sqlite3
import ssl
import stat
import sys
import sysconfig

import pydantic_core
import zlib

from tools.check_fast_ci_python_lock import main as check_lock


def executable_mappings(lines):
    """Collapse repeat segments, retaining the device/inode from procfs."""
    mapped = {}
    for line in lines:
        _, permissions, _, device, inode, *paths = line.rstrip("\n").split(maxsplit=5)
        if "x" not in permissions or inode == "0":
            continue
        if not paths or not paths[0].startswith("/") or paths[0].endswith(" (deleted)"):
            raise ValueError("File-backed executable mapping has no stable pathname")
        major, minor = (int(value, 16) for value in device.split(":"))
        identity = (major, minor, int(inode))
        path = Path(paths[0])
        if path in mapped and mapped[path] != identity:
            raise ValueError("Executable mapping identity changed")
        mapped[path] = identity
    return mapped


def elf_sha256(path, identity):
    # Procfs refers to the mapped inode, not necessarily today's directory
    # entry. Refuse deleted/replaced files rather than fingerprinting new bytes.
    descriptor = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_CLOEXEC)
    with os.fdopen(descriptor, "rb") as stream:
        before = os.fstat(stream.fileno())
        expected = os.major(before.st_dev), os.minor(before.st_dev), before.st_ino
        if expected != identity or not stat.S_ISREG(before.st_mode):
            raise ValueError("Mapped file identity changed")
        if stream.read(4) != b"\x7fELF":
            raise ValueError("Non-ELF executable mapping")
        stream.seek(0)
        digest = file_digest(stream, "sha256").hexdigest()
        after = os.fstat(stream.fileno())
        if (after.st_mtime_ns, after.st_ctime_ns, after.st_size) != (
            before.st_mtime_ns, before.st_ctime_ns, before.st_size
        ):
            raise ValueError("Mapped file changed during capture")
    return digest


def capture():
    if sys.platform != "linux" or platform.python_implementation() != "CPython":
        raise ValueError("The diagnostic requires Linux CPython")
    check_lock()
    # Touch a real SQLite connection and the configured SSL and compression
    # libraries before taking the snapshot; merely hashing _sqlite3 would miss
    # its dynamically linked libsqlite3.
    with sqlite3.connect(":memory:") as database:
        sqlite_build = [database.execute("SELECT sqlite_source_id()").fetchone()[0],
                        sorted(row[0] for row in database.execute("PRAGMA compile_options"))]
    imports = (pydantic_core._pydantic_core, _sqlite3)
    _ = ssl.OPENSSL_VERSION, zlib.compress(b""), bz2.compress(b""), lzma.compress(b"")
    with Path("/proc/self/maps").open(encoding="utf-8") as source:
        mapped = executable_mappings(source)
    required = {Path(module.__file__).resolve() for module in imports}
    required.add(Path(sys.executable).resolve())
    if not required <= {path.resolve() for path in mapped}:
        raise ValueError("Required native runtime mapping is missing")
    objects = sorted({(path.name, elf_sha256(path, identity)) for path, identity in mapped.items()})
    with Path(".github/requirements/fast-ci-linux.lock.txt").open("rb") as stream:
        lock = file_digest(stream, "sha256").hexdigest()
    return {
        "schema": "fast-ci-linux-python-mappings.v1",
        "diagnostic_only": True,
        "userland": {
            "arch": platform.machine(), "python": platform.python_version(),
            "abi": sysconfig.get_config_var("SOABI"), "ssl": ssl.OPENSSL_VERSION,
            "sqlite": sqlite3.sqlite_version, "sqlite_build": sqlite_build,
            "lock_sha256": lock, "objects": objects,
        },
        "host_observation": {"kernel_release": platform.release()},
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.parse_args()
    try:
        print(json.dumps(capture(), sort_keys=True))
    except (OSError, ValueError):
        print(json.dumps({"diagnostic_only": True, "not_comparable": True}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
