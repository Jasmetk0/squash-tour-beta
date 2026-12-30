"""Linux-only experiment for #2483. No product hooks or persistence.

Trust boundary: private process and private temporary directories, as for
standalone import. A same-UID attacker inside those directories or process is
out of scope. An operator can replace or modify the *archive*. The decision
point is the last identity check, before publication of an already sealed
copy. Never return the staging path to a caller.
"""
import errno
import fcntl
import json
import os
import shutil
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import Barrier, RLock

from beta_engine.experiment_gen2.portable import PortableArchiveError
from beta_engine.experiment_gen2.portable.archive_input import (
    digest_archive_stream,
    open_archive_input,
)
from beta_engine.experiment_gen2.portable.models import check_cancelled, fail
from beta_engine.experiment_gen2.portable.staging import verify_and_stage_l5
from beta_engine.experiment_gen2.portable.standalone import (
    _publish_fresh_file,
    _require_unused_import_target,
)

# Linux x86_64 UAPI linux/fcntl.h. Some CPython builds omit the names.
ADD = getattr(fcntl, "F_ADD_SEALS", 1033)
GET = getattr(fcntl, "F_GET_SEALS", 1034)
SEALS = 0x0001 | 0x0002 | 0x0004 | 0x0008  # seal, shrink, grow, write
BLOCK = 65536


def stamp(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, info.st_ctime_ns


def unchanged(source, path, expected):
    if stamp(os.fstat(source.fileno())) != expected or stamp(path.lstat()) != expected:
        fail("stale_import_preview", "File changed after preview")


def copy(source, dest, cancel):
    while chunk := source.read(BLOCK):
        check_cancelled(cancel)
        if dest.write(chunk) != len(chunk):
            raise OSError("Short write")
    dest.flush()


def copy_exact(sealed, dest, length, cancel):
    # Sealing protects content but does not freeze a shared file offset.
    offset = 0
    while offset < length:
        check_cancelled(cancel)
        chunk = os.pread(sealed.fileno(), min(BLOCK, length - offset), offset)
        if not chunk or dest.write(chunk) != len(chunk):
            raise OSError("Incomplete staged copy")
        offset += len(chunk)
    dest.flush()
    if os.fstat(dest.fileno()).st_size != length:
        raise OSError("Staged copy size mismatch")


@contextmanager
def preview(path):
    with open_archive_input(path) as source, TemporaryDirectory() as work:
        initial = stamp(os.fstat(source.fileno()))
        stage = Path(work) / "staged.sqlite"
        manifest, digest, size = verify_and_stage_l5(source, stage)
        unchanged(source, path, initial)
        with os.fdopen(os.memfd_create("portable", os.MFD_ALLOW_SEALING | os.MFD_CLOEXEC), "w+b") as sealed:
            with stage.open("rb") as verified:
                state = stamp(os.fstat(verified.fileno()))
                copy(verified, sealed, None)
                unchanged(verified, stage, state)
            fcntl.fcntl(sealed, ADD, SEALS)
            if fcntl.fcntl(sealed, GET) != SEALS or sealed.tell() != state[2]:
                raise RuntimeError("Incomplete seal")
            stage.unlink()
            lock = RLock()
            spent = busy = False

            def confirm(target, expected, cancel=None):
                nonlocal busy
                with lock:
                    if busy:
                        fail("stale_import_preview", "Confirmation already in progress")
                    busy = True
                    try:
                        install(target, expected, cancel)
                    finally:
                        busy = False

            def install(target, expected, cancel):
                nonlocal spent
                if spent or sealed.closed or expected != digest:
                    fail("stale_import_preview", "Unavailable or mismatched preview")
                _require_unused_import_target(target)
                check_cancelled(cancel)
                unchanged(source, path, initial)
                source.seek(0)
                if digest_archive_stream(source, size, cancel) != expected:
                    fail("stale_import_preview", "Changed archive contents")
                with TemporaryDirectory(dir=target.parent) as temp:
                    staged = Path(temp) / "install.sqlite"
                    with staged.open("xb") as dest:
                        copy_exact(sealed, dest, state[2], cancel)
                    check_cancelled(cancel)
                    unchanged(source, path, initial)
                    # No callback after this point. Never retry an uncertain publication.
                    spent = True
                    _require_unused_import_target(target)
                    _publish_fresh_file(staged, target)

            yield confirm, sealed, digest, manifest


def rejected(function, code):
    try:
        function()
    except PortableArchiveError as error:
        assert error.code == code, error
    else:
        raise AssertionError("Unexpected acceptance")


def trial(archive):
    from tools.gen2_portable_cold_probe import _probe

    with TemporaryDirectory() as temp:
        root = Path(temp)
        selected, target = root / "selected.zip", root / "target.sqlite"
        shutil.copyfile(archive, selected)
        start = time.perf_counter()
        with preview(selected) as (confirm, sealed, digest, manifest):
            elapsed = time.perf_counter() - start
            retained = sealed.tell()
            try:
                os.pwrite(sealed.fileno(), b"X", 0)
            except OSError as exc:
                assert exc.errno == errno.EPERM
            else:
                raise AssertionError("Mutable preview")
            rejected(lambda: confirm(target, "0" * 64), "stale_import_preview")
            calls = 0

            def cancel():
                nonlocal calls
                calls += 1
                return calls == 2 + (selected.stat().st_size + BLOCK - 1) // BLOCK

            rejected(lambda: confirm(target, digest, cancel), "operation_cancelled")
            assert list(root.iterdir()) == [selected]
            barrier = Barrier(2)

            def shift_offset():
                sealed.seek(0, os.SEEK_END)
                return False

            def race():
                barrier.wait()
                try:
                    confirm(target, digest, shift_offset)
                except PortableArchiveError as exc:
                    return exc.code
                return "installed"

            start = time.perf_counter()
            with ThreadPoolExecutor(max_workers=2) as pool:
                results = [pool.submit(race) for _ in range(2)]
            install = time.perf_counter() - start
            assert sorted(f.result() for f in results) == ["installed", "stale_import_preview"]
        assert sealed.closed and target.stat().st_size == retained
        cold = _probe(target, manifest.effective_sporting_run_id, manifest.primary_branch_id)
        primary = next(b for b in manifest.branches if b.branch_id == manifest.primary_branch_id)
        assert (cold["head"], cold["head_root"]) == (primary.head_revision_id, primary.head_root)
        for attack in ("replace", "edit", "during_copy"):
            with preview(selected) as (confirm, _, digest, _):
                new = root / "unpublished.sqlite"

                def replace():
                    other = root / "other.zip"
                    shutil.copyfile(archive, other)
                    other.replace(selected)

                if attack == "replace":
                    replace()
                elif attack == "edit":
                    with selected.open("r+b") as mutable:
                        mutable.write(b"x")
                ticks = 0

                def during(attack=attack):
                    nonlocal ticks
                    ticks += 1
                    if attack == "during_copy" and ticks == 2 + (selected.stat().st_size + BLOCK - 1) // BLOCK:
                        replace()
                    return False

                rejected(lambda new=new: confirm(new, digest, during), "stale_import_preview")
                assert not new.exists()
            shutil.copyfile(archive, selected)
        assert set(root.iterdir()) == {selected, target}
        print(json.dumps({"sha": digest, "sealed_bytes": retained, "verify_seal_s": elapsed,
                          "confirm_race_s": install, "cold_open_ms": cold["cold_open_ms"]}))


if __name__ == "__main__":
    trial(Path(sys.argv[1]).resolve())
