"""EXPERIMENTAL verified backup of one engine SQLite database (Resilience V3).

Not wired into the engine, the API, the desktop launcher or any schedule:
nothing here runs unless an operator or a test calls it. It is a proposal
whose behaviour is pinned by tests, so that the owner can decide whether
(and where) a product backup should adopt it.

What it adds over copying files or the desktop offline ZIP:

* **One consistent commit boundary.** SQLite's online-backup API copies the
  whole database in a single step from one read snapshot, including
  committed WAL frames, while a writer may keep committing. Every Saved
  Revision present at that boundary is in the copy; nothing after it is.
* **Verified before it is published.** The copy passes a full
  ``integrity_check`` and ``foreign_key_check``. Then the engine's own Saved
  validation (``get_branch_saved_revision_history``: content hashes, lineage,
  Saved v2 node authentication) must succeed for *every* Branch, read-only.
  The manifest records what was verified: each Branch's Saved head, the
  revision count, the head content hash and the advisory operational
  preflight (for example an interrupted Full Simulation task).
* **Crash-safe publication.** The backup is built in a hidden ``*.vb-part``
  directory and fsynced. The manifest is written last, and the directory is
  renamed into place only after all of that. A kill or a full disk at any
  point leaves no directory under the final name. The source is opened
  read-only and is never changed.
* **Verified, non-destructive restore** into a clean location. The backup is
  re-verified first, including the Saved validation on a scratch copy. The
  restored file is written as a ``.part`` file and checked against the
  manifest hash. It is then published without ever replacing an existing
  database.
"""

from __future__ import annotations

import contextlib
import errno
import hashlib
import json
import os
import shutil
import sqlite3
import tempfile
import time
import uuid
from pathlib import Path

FORMAT = "squash_engine_verified_backup.v1"
DATABASE = "engine.db"
MANIFEST = "manifest.json"
PART_SUFFIX = ".vb-part"
_MANIFEST_LIMIT = 8 * 1024 * 1024
_CHUNK = 1024 * 1024
_SPACE_ERRNOS = {errno.ENOSPC, errno.EFBIG, getattr(errno, "EDQUOT", errno.ENOSPC)}


class BackupError(RuntimeError):
    """A backup/verify/restore refusal with a stable ``code``; the source is unchanged."""

    def __init__(self, code: str, message: str):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message


def _phase(hook, name):
    if hook is not None:
        hook(name)


def _space_error(exc: BaseException) -> bool:
    if isinstance(exc, OSError) and exc.errno in _SPACE_ERRNOS:
        return True
    return isinstance(exc, sqlite3.Error) and getattr(exc, "sqlite_errorname", "") == "SQLITE_FULL"


def _classified(exc: BaseException, action: str) -> BackupError:
    if isinstance(exc, BackupError):
        return exc
    if _space_error(exc):
        return BackupError("insufficient_space", f"Not enough space to {action}; the source is unchanged.")
    if isinstance(exc, OSError) or getattr(exc, "sqlite_errorname", "").startswith("SQLITE_IOERR"):
        # SQLite reports a write the kernel refused for a reason other than
        # ENOSPC (EFBIG, EIO, quota on some systems) as SQLITE_IOERR_WRITE.
        return BackupError("write_failed", f"The {action} could not be written ({exc}); the source is unchanged.")
    return BackupError(f"{action}_failed", f"{type(exc).__name__}: {exc}")


_MARGIN = 4 * 1024 * 1024


def _require_space(directory: Path, needed: int, action: str) -> None:
    """Refuse before writing anything when the volume obviously cannot hold the result."""
    free = shutil.disk_usage(directory).free
    if free < needed + _MARGIN:
        raise BackupError(
            "insufficient_space",
            f"{action} needs about {needed + _MARGIN} bytes on {directory}, {free} are free; nothing was written.",
        )


def _source_bytes(source: Path) -> int:
    wal = Path(str(source) + "-wal")
    return source.stat().st_size + (wal.stat().st_size if wal.exists() else 0)


def _fsync_file(path: Path) -> None:
    with open(path, "rb+") as handle:
        os.fsync(handle.fileno())


def _fsync_dir(path: Path) -> None:
    if os.name == "nt":
        return  # Windows has no directory handle; NTFS journals the rename.
    descriptor = os.open(path, os.O_RDONLY)
    try:
        os.fsync(descriptor)
    finally:
        os.close(descriptor)


def _digest(path: Path) -> tuple[int, str]:
    digest, size = hashlib.sha256(), 0
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(_CHUNK), b""):
            digest.update(chunk)
            size += len(chunk)
    return size, digest.hexdigest()


def _snapshot(source: Path, target: Path) -> None:
    """Copy one consistent commit boundary (committed WAL included), source read-only."""
    if not source.is_file() or source.is_symlink():
        raise BackupError("source_missing", "The source database is missing or linked.")
    uri = source.resolve().as_uri() + "?mode=ro"
    with contextlib.closing(sqlite3.connect(uri, uri=True, timeout=30)) as origin:
        with contextlib.closing(sqlite3.connect(target)) as copy:
            origin.backup(copy)  # pages=-1: one step, one read snapshot


def _sqlite_facts(database: Path) -> dict:
    with contextlib.closing(sqlite3.connect(database)) as connection:
        integrity = [row[0] for row in connection.execute("PRAGMA integrity_check")]
        if integrity != ["ok"]:
            raise BackupError("integrity_failed", "SQLite integrity_check: " + "; ".join(integrity[:5]))
        if connection.execute("PRAGMA foreign_key_check").fetchall():
            raise BackupError("integrity_failed", "SQLite foreign_key_check reported violations.")
        schema = "\n".join(
            row[0] for row in connection.execute(
                "SELECT sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type, name")
        )
        tables = [row[0] for row in connection.execute(
            "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name")]
        rows = {name: connection.execute(f'SELECT count(*) FROM "{name}"').fetchone()[0] for name in tables}
        return {
            "sqlite_version": sqlite3.sqlite_version,
            "page_size": connection.execute("PRAGMA page_size").fetchone()[0],
            "page_count": connection.execute("PRAGMA page_count").fetchone()[0],
            "user_version": connection.execute("PRAGMA user_version").fetchone()[0],
            "schema_sha256": hashlib.sha256(schema.encode()).hexdigest(),
            "row_counts": rows,
        }


def _saved_boundary(database: Path) -> dict:
    """Validate every Branch's complete Saved lineage with the engine's own reader."""
    from beta_engine.application.operational_preflight import operational_preflight
    from beta_engine.infrastructure.db import (
        DatabaseSettings,
        SimulationPersistenceRepository,
        create_session_factory,
        create_sqlite_engine,
    )

    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{database}"))
    try:
        factory = create_session_factory(engine)
        repository = SimulationPersistenceRepository(engine=engine, session_factory=factory)
        branches = []
        for branch in sorted(repository.list_run_branches(), key=lambda b: (b.run_id, b.branch_id)):
            try:
                history = repository.get_branch_saved_revision_history(
                    run_id=branch.run_id, branch_id=branch.branch_id)
            except Exception as exc:  # noqa: BLE001 - any refusal means the Saved data is not trustworthy
                raise BackupError("saved_verification_failed",
                                  f"Branch {branch.branch_id}: {type(exc).__name__}: {exc}") from exc
            head = history.saved_revisions[-1]
            branches.append({
                "run_id": branch.run_id, "branch_id": branch.branch_id,
                "saved_head_revision_id": history.saved_head_revision_id,
                "saved_revision_count": len(history.saved_revisions),
                "saved_head_content_hash": head.content_hash,
            })
        preflight = operational_preflight(factory, None)
        findings = sorted((item["code"], json.dumps(item["details"], sort_keys=True))
                          for item in preflight["findings"])
        return {"branches": branches, "preflight_findings": [list(item) for item in findings]}
    finally:
        engine.dispose()
        _settle_single_file(database)


def _settle_single_file(database: Path) -> None:
    """Fold any WAL the engine created back in, so the backup is exactly one file."""
    with contextlib.closing(sqlite3.connect(database)) as connection:
        connection.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        connection.execute("PRAGMA journal_mode=DELETE")
    for suffix in ("-wal", "-shm"):
        sidecar = database.with_name(database.name + suffix)
        if sidecar.exists():
            sidecar.unlink()


def _describe(database: Path) -> dict:
    facts = _sqlite_facts(database)
    boundary = _saved_boundary(database)
    size, sha = _digest(database)
    return {"database": {"file": DATABASE, "size": size, "sha256": sha, **facts}, "saved_boundary": boundary}


def _write_manifest(directory: Path, manifest: dict) -> None:
    temporary = directory / (MANIFEST + ".tmp")
    temporary.write_text(json.dumps(manifest, sort_keys=True, indent=1), encoding="utf-8")
    _fsync_file(temporary)
    os.replace(temporary, directory / MANIFEST)


def create_backup(source: Path, destination: Path, *, label: str = "", hook=None) -> dict:
    """Create a verified backup directory at ``destination`` (which must not exist)."""
    source, destination = Path(source), Path(destination)
    if destination.exists() or destination.is_symlink():
        raise BackupError("destination_exists", "Choose a new backup location; nothing is overwritten.")
    destination.parent.mkdir(parents=True, exist_ok=True)
    if not source.is_file() or source.is_symlink():
        raise BackupError("source_missing", "The source database is missing or linked.")
    _require_space(destination.parent, _source_bytes(source), "The backup")
    part = destination.parent / f".{destination.name}.{uuid.uuid4().hex}{PART_SUFFIX}"
    part.mkdir()
    try:
        _phase(hook, "after_preflight")
        _snapshot(source, part / DATABASE)
        _phase(hook, "after_snapshot")
        described = _describe(part / DATABASE)
        _fsync_file(part / DATABASE)
        _phase(hook, "before_manifest")
        manifest = {"format": FORMAT, "label": label, "created_unix": int(time.time()), **described}
        _write_manifest(part, manifest)
        _fsync_dir(part)
        _phase(hook, "before_publish")
        if destination.exists():
            raise BackupError("destination_exists", "The destination appeared during the backup.")
        os.rename(part, destination)
        _fsync_dir(destination.parent)
        return manifest
    except BaseException as exc:
        shutil.rmtree(part, ignore_errors=True)
        if isinstance(exc, Exception):
            raise _classified(exc, "backup") from exc
        raise


def _read_manifest(backup: Path) -> dict:
    if not backup.is_dir() or backup.is_symlink():
        raise BackupError("not_a_backup", "Backup must be a real directory.")
    if backup.name.endswith(PART_SUFFIX):
        # Publication (the rename) is the commit point; an unpublished part
        # may be complete or not, so it is never treated as a backup.
        raise BackupError("unpublished_part", "This is an interrupted, unpublished backup part.")
    entries = {path.name: path for path in backup.iterdir()}
    if set(entries) != {DATABASE, MANIFEST}:
        raise BackupError("incomplete_or_extra_files",
                          f"Backup must contain exactly {DATABASE} and {MANIFEST}; found {sorted(entries)}.")
    if any(path.is_symlink() or not path.is_file() for path in entries.values()):
        raise BackupError("not_a_backup", "Backup entries must be regular files.")
    if entries[MANIFEST].stat().st_size > _MANIFEST_LIMIT:
        raise BackupError("manifest_invalid", "Manifest exceeds its size limit.")
    try:
        manifest = json.loads(entries[MANIFEST].read_text(encoding="utf-8"))
    except ValueError as exc:
        raise BackupError("manifest_invalid", "Manifest is not valid JSON.") from exc
    if not isinstance(manifest, dict) or manifest.get("format") != FORMAT:
        raise BackupError("manifest_invalid", "Unknown backup format.")
    database = manifest.get("database")
    if not isinstance(database, dict) or database.get("file") != DATABASE:
        raise BackupError("manifest_invalid", "Manifest does not describe the database.")
    return manifest


def _check_size(size: int, expected: dict) -> None:
    if size != expected.get("size"):
        raise BackupError("database_incomplete", f"Database is {size} bytes, manifest says {expected.get('size')}.")


def _check_bytes(path: Path, expected: dict) -> None:
    size, sha = _digest(path)
    _check_size(size, expected)
    if sha != expected.get("sha256"):
        raise BackupError("checksum_mismatch", "Database bytes differ from the manifest.")


def verify_backup(backup: Path, *, scratch: Path | None = None) -> dict:
    """Re-verify bytes, SQLite integrity and every Saved lineage against the manifest.

    The backup itself is never opened for writing: the deep checks run on a
    scratch copy, because the engine's reader switches a file to WAL.
    """
    report, _ = _verify(Path(backup), scratch)
    return report


def _verify(backup: Path, scratch: Path | None) -> tuple[dict, dict]:
    try:
        manifest = _read_manifest(backup)
        report = _verify_snapshot(backup / DATABASE, manifest, scratch)
    except Exception as exc:
        raise _classified(exc, "verify") from exc
    return report, manifest


def _verify_snapshot(database: Path, manifest: dict, scratch: Path | None) -> dict:
    expected_database = manifest["database"]
    _check_size(database.stat().st_size, expected_database)
    with tempfile.TemporaryDirectory(prefix="vb-verify-", dir=scratch) as directory:
        _require_space(Path(directory), expected_database["size"], "Verification")
        copy = Path(directory) / DATABASE
        shutil.copyfile(database, copy)
        _check_bytes(copy, expected_database)
        observed = _describe(copy)
    expected = {key: manifest[key] for key in ("saved_boundary",)}
    expected_db = {k: v for k, v in manifest["database"].items() if k not in ("size", "sha256")}
    observed_db = {k: v for k, v in observed["database"].items() if k not in ("size", "sha256")}
    if observed_db != expected_db or {"saved_boundary": observed["saved_boundary"]} != expected:
        raise BackupError("manifest_mismatch", "Verified content does not match the manifest.")
    return {"verified": True, "format": FORMAT, "branches": len(manifest["saved_boundary"]["branches"]),
            "saved_revisions": sum(b["saved_revision_count"] for b in manifest["saved_boundary"]["branches"])}


def _publish_file(part: Path, target: Path) -> None:
    """Never replace an existing database: link (POSIX, O_EXCL semantics) or rename (Windows refuses)."""
    try:
        if os.name == "nt":
            os.rename(part, target)
        else:
            os.link(part, target)
            part.unlink()
    except FileExistsError as exc:
        raise BackupError("target_exists", "A database appeared at the restore target.") from exc


def restore_backup(backup: Path, target: Path, *, scratch: Path | None = None, hook=None) -> dict:
    """Verify, then restore into a location that holds no database yet."""
    backup, target = Path(backup), Path(target)
    occupied = [p for p in (target, Path(str(target) + "-wal"), Path(str(target) + "-shm")) if p.exists()]
    if occupied:
        raise BackupError("target_exists", "Restore never overwrites a database; choose a clean location.")
    # The exact manifest used to verify the scratch snapshot also binds the
    # physical bytes staged for publication.
    report, manifest = _verify(backup, scratch)
    target.parent.mkdir(parents=True, exist_ok=True)
    _require_space(target.parent, manifest["database"]["size"], "The restore")
    part = target.parent / f".{target.name}.{uuid.uuid4().hex}{PART_SUFFIX}"
    try:
        _phase(hook, "after_preflight")
        shutil.copyfile(backup / DATABASE, part)
        _fsync_file(part)
        _phase(hook, "before_publish")
        _check_bytes(part, manifest["database"])
        _publish_file(part, target)
        _fsync_dir(target.parent)
    except BaseException as exc:
        with contextlib.suppress(OSError):
            part.unlink()
        if isinstance(exc, Exception):
            raise _classified(exc, "restore") from exc
        raise
    return {**report, "restored": str(target)}


def incomplete_parts(parent: Path) -> list[Path]:
    """Hidden ``*.vb-part`` leftovers of a killed backup or restore (never a published backup)."""
    parent = Path(parent)
    if not parent.is_dir():
        return []
    return sorted(p for p in parent.iterdir() if p.name.startswith(".") and p.name.endswith(PART_SUFFIX))


def discard_incomplete(parent: Path) -> list[str]:
    removed = []
    for part in incomplete_parts(parent):
        if part.is_symlink():
            continue  # never follow a link out of the backup folder
        if part.is_dir():
            shutil.rmtree(part)
        else:
            part.unlink()
        removed.append(part.name)
    return removed
