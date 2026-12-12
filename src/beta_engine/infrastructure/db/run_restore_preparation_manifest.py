"""Exclusive preparation bundles; a final manifest is the publication boundary."""

from __future__ import annotations

import os
import stat
import tempfile
from dataclasses import dataclass, field
from pathlib import Path

from beta_engine.domain.run_branch_archive import decode, digest
from beta_engine.infrastructure.db.sqlite_safety_backup import (
    DATABASE_FILENAME,
    _fsync_directory,
    _publish_file,
)
from beta_engine.infrastructure.db.sqlite_safety_backup_io import (
    PathIdentity,
    digest_file,
    path_identity,
    require_identity,
    require_no_sidecars,
    require_source,
    safe_path,
)
from beta_engine.infrastructure.db.sqlite_safety_backup_records import (
    BackupBudget,
    SqliteSafetyBackupError,
    SqliteSnapshotDescriptor,
)

SOURCE_FILENAME = "source.sqbranch"
BACKUP_DIRECTORY = "backup"
MANIFEST_FILENAME = "manifest.json"
MAX_MANIFEST_BYTES = 16 * 1024 * 1024
_STAGE_FILENAME = ".manifest.json.part"
_CHUNK_BYTES = 1024 * 1024


class RunRestorePreparationError(RuntimeError):
    """Refused preparation, or uncertainty about final manifest publication."""

    def __init__(self, code: str, message: str, *, published: bool = False):
        super().__init__(f"{code}: {message}")
        self.code, self.message, self.published = code, message, published


@dataclass(frozen=True)
class RunRestorePreparation:
    """Immutable verified manifest bytes; never permission to replace a Run."""

    manifest_bytes: bytes
    publication_directory_fsynced: bool | None = None

    def __post_init__(self):
        if type(self.manifest_bytes) is not bytes:
            raise TypeError("Preparation manifest bytes must be immutable bytes.")

    @property
    def fingerprint(self) -> str:
        return digest(self.manifest_bytes)

    @property
    def snapshot_descriptor(self) -> SqliteSnapshotDescriptor:
        return SqliteSnapshotDescriptor.from_dict(self.to_dict()["backup"]["descriptor"])

    def to_dict(self) -> dict:
        return decode(self.manifest_bytes)


@dataclass
class OwnedDirectory:
    identity: PathIdentity
    entries: list[PathIdentity] = field(default_factory=list)
    directories: dict[Path, PathIdentity] = field(default_factory=dict)
    publication_attempted: bool = False

    def __post_init__(self):
        self.directories[self.identity.path] = self.identity

    @property
    def path(self) -> Path:
        return self.identity.path

    def remember(self, identity: PathIdentity) -> PathIdentity:
        self.entries.append(identity)
        if identity.kind == stat.S_IFDIR:
            self.directories[identity.path] = identity
        return identity

    def cleanup(self) -> None:
        if self.publication_attempted:
            return
        for identity in reversed(self.entries):
            _remove_owned_entry(self, identity)
        _remove_directory(self.identity)


@dataclass(frozen=True)
class BundleFiles:
    directory: PathIdentity
    source: PathIdentity
    backup_directory: PathIdentity
    snapshot: PathIdentity
    manifest: PathIdentity | None = None
    stage: PathIdentity | None = None


def _remove_directory(identity: PathIdentity) -> None:
    try:
        if identity.unchanged():
            identity.path.rmdir()
    except OSError:
        pass  # Preserve foreign entries and incomplete directories; never recurse.


def _remove_owned_entry(owner: OwnedDirectory, identity: PathIdentity) -> None:
    parent = owner.directories.get(identity.path.parent)
    if parent is None:
        return
    try:
        if not parent.unchanged():
            return
        if not identity.unchanged():
            return
        if identity.kind == stat.S_IFDIR:
            identity.path.rmdir()
        else:
            identity.path.unlink()
    except OSError:
        pass


def reserve_operation(value: Path) -> OwnedDirectory:
    path = safe_path(value)
    try:
        path.mkdir(mode=0o700, exist_ok=False)
    except FileExistsError as exc:
        raise RunRestorePreparationError(
            "destination_exists", "Preparation requires a new private operation directory.",
        ) from exc
    return OwnedDirectory(path_identity(path))


def reserve_verification() -> OwnedDirectory:
    return OwnedDirectory(path_identity(Path(tempfile.mkdtemp(prefix="run-restore-verify-"))))


def require_entries(identity: PathIdentity, expected: set[str], *, optional=frozenset()) -> None:
    require_identity(identity)
    names = {entry.name for entry in identity.path.iterdir()}
    if not expected <= names:
        raise RunRestorePreparationError("manifest_invalid", "Required preparation entries are missing.")
    if names - expected - optional:
        raise RunRestorePreparationError(
            "manifest_invalid", "The preparation directory contains missing or unexpected entries.",
        )


def _opened_identity(path: Path, descriptor: int) -> PathIdentity:
    observed = os.fstat(descriptor)
    return PathIdentity(path, observed.st_dev, observed.st_ino, stat.S_IFMT(observed.st_mode))


def write_new(owner: OwnedDirectory, name: str, raw: bytes, budget: BackupBudget) -> PathIdentity:
    require_identity(owner.identity)
    path = owner.path / name
    flags = os.O_WRONLY | os.O_CREAT | os.O_EXCL | getattr(os, "O_NOFOLLOW", 0)
    descriptor = os.open(path, flags, 0o600)
    try:
        identity = owner.remember(_opened_identity(path, descriptor))
        with os.fdopen(descriptor, "wb", closefd=False) as handle:
            for offset in range(0, len(raw), _CHUNK_BYTES):
                budget.check()
                handle.write(raw[offset:offset + _CHUNK_BYTES])
            handle.flush()
            os.fsync(descriptor)
        budget.check()
        require_identity(owner.identity)
        require_identity(identity)
        return identity
    finally:
        os.close(descriptor)


def remember_snapshot(owner: OwnedDirectory, directory: Path) -> PathIdentity:
    identity = path_identity(safe_path(directory))
    if identity.kind != stat.S_IFDIR:
        raise RunRestorePreparationError("manifest_invalid", "The snapshot directory is not a directory.")
    owner.remember(identity)
    require_entries(identity, {DATABASE_FILENAME})
    return owner.remember(require_source(directory / DATABASE_FILENAME, sealed=True))


def _open_checked(identity: PathIdentity):
    descriptor = os.open(identity.path, os.O_RDONLY | getattr(os, "O_NOFOLLOW", 0))
    try:
        if _opened_identity(identity.path, descriptor) != identity:
            raise RunRestorePreparationError("preparation_mismatch", "The opened file identity changed.")
        return os.fdopen(descriptor, "rb")
    except BaseException:
        os.close(descriptor)
        raise


def _check_file_size(size: int, maximum: int, expected: int | None) -> None:
    if size > maximum:
        raise RunRestorePreparationError("preparation_size_invalid", "The preparation file exceeds its read limit.")
    if expected is None:
        return
    if type(expected) is not int:
        raise RunRestorePreparationError("manifest_invalid", "A bound file size must be an integer.")
    if size != expected:
        raise RunRestorePreparationError("source_archive_mismatch", "The file size differs from the bound source.")


def _read_chunks(handle, budget: BackupBudget, maximum: int) -> bytes:
    chunks, total = [], 0
    while True:
        budget.check()
        chunk = handle.read(_CHUNK_BYTES)
        if not chunk:
            break
        total += len(chunk)
        _check_file_size(total, maximum, None)
        chunks.append(chunk)
    return b"".join(chunks)


def read_bytes(identity, budget, *, maximum_bytes, expected_size=None) -> bytes:
    with _open_checked(identity) as handle:
        before = os.fstat(handle.fileno())
        _check_file_size(before.st_size, maximum_bytes, expected_size)
        raw = _read_chunks(handle, budget, maximum_bytes)
        after = os.fstat(handle.fileno())
    require_identity(identity)
    if (before.st_size, before.st_mtime_ns) != (after.st_size, after.st_mtime_ns):
        raise RunRestorePreparationError("preparation_mismatch", "The preparation file changed while reading.")
    _check_file_size(len(raw), maximum_bytes, expected_size)
    return raw


def open_bundle(value: Path) -> BundleFiles:
    directory = path_identity(safe_path(value))
    if directory.kind != stat.S_IFDIR:
        raise RunRestorePreparationError("manifest_invalid", "The preparation is not a directory.")
    require_entries(directory, {SOURCE_FILENAME, BACKUP_DIRECTORY, MANIFEST_FILENAME}, optional={_STAGE_FILENAME})
    stage_path = directory.path / _STAGE_FILENAME
    stage = require_source(stage_path, sealed=False) if os.path.lexists(stage_path) else None
    backup = path_identity(safe_path(directory.path / BACKUP_DIRECTORY))
    require_entries(backup, {DATABASE_FILENAME})
    return BundleFiles(
        directory,
        require_source(directory.path / SOURCE_FILENAME, sealed=False),
        backup,
        require_source(backup.path / DATABASE_FILENAME, sealed=True),
        require_source(directory.path / MANIFEST_FILENAME, sealed=False),
        stage,
    )


def verify_bundle_bytes(bundle: BundleFiles, source_binding: tuple, descriptor, budget) -> None:
    expected = {SOURCE_FILENAME, BACKUP_DIRECTORY, MANIFEST_FILENAME if bundle.manifest else _STAGE_FILENAME}
    if bundle.stage is not None:
        expected.add(_STAGE_FILENAME)
    require_entries(bundle.directory, expected)
    require_entries(bundle.backup_directory, {DATABASE_FILENAME})
    require_no_sidecars(bundle.snapshot.path)
    if digest_file(bundle.source, budget) != source_binding:
        raise RunRestorePreparationError("source_archive_mismatch", "Stored source archive bytes changed.")
    if digest_file(bundle.snapshot, budget) != (descriptor.size_bytes, descriptor.sha256):
        raise RunRestorePreparationError("snapshot_mismatch", "Stored backup bytes changed.")


def _published_identity_matches(owner: OwnedDirectory, stage: PathIdentity) -> bool:
    try:
        final = path_identity(owner.path / MANIFEST_FILENAME)
    except FileNotFoundError:
        return False
    return (final.device, final.inode, final.kind) == (stage.device, stage.inode, stage.kind)


def _publish_manifest(owner: OwnedDirectory, stage: PathIdentity) -> None:
    owner.publication_attempted = True
    try:
        _publish_file(stage.path, owner.path / MANIFEST_FILENAME)
    except SqliteSafetyBackupError as exc:
        if exc.code == "destination_exists":
            owner.publication_attempted = _published_identity_matches(owner, stage)
        raise


def _remove_manifest_stage(stage: PathIdentity) -> None:
    try:
        current = path_identity(stage.path)
    except FileNotFoundError:
        return  # Windows publication renamed this inode to the final name.
    if current != stage:
        raise RunRestorePreparationError(
            "publication_uncertain", "The remaining manifest stage was replaced.", published=True,
        )
    stage.path.unlink()


def publish_manifest(owner: OwnedDirectory, raw: bytes, budget: BackupBudget, verify_files) -> bool:
    _check_file_size(len(raw), MAX_MANIFEST_BYTES, None)
    require_entries(owner.identity, {SOURCE_FILENAME, BACKUP_DIRECTORY})
    stage = write_new(owner, _STAGE_FILENAME, raw, budget)
    _fsync_directory(owner.path)
    budget.check()
    require_entries(owner.identity, {SOURCE_FILENAME, BACKUP_DIRECTORY, _STAGE_FILENAME})
    if digest_file(stage, budget) != (len(raw), digest(raw)):
        raise RunRestorePreparationError("preparation_mismatch", "The manifest changed before publication.")
    verify_files()
    budget.check()
    require_entries(owner.identity, {SOURCE_FILENAME, BACKUP_DIRECTORY, _STAGE_FILENAME})
    _publish_manifest(owner, stage)
    if not _published_identity_matches(owner, stage):
        raise RunRestorePreparationError("publication_uncertain", "The published manifest identity changed.", published=True)
    require_identity(owner.identity)
    _remove_manifest_stage(stage)
    require_entries(owner.identity, {SOURCE_FILENAME, BACKUP_DIRECTORY, MANIFEST_FILENAME})
    synced = _fsync_directory(owner.path)
    parent_synced = _fsync_directory(owner.path.parent)
    return synced and parent_synced


def preparation_failure(exc: BaseException, owner: OwnedDirectory | None) -> BaseException:
    if owner is not None and owner.publication_attempted:
        return RunRestorePreparationError(
            "publication_uncertain",
            "The final manifest may exist; retain and verify the bundle before retrying.",
            published=True,
        )
    if isinstance(exc, RunRestorePreparationError):
        return exc
    if isinstance(exc, SqliteSafetyBackupError):
        code = "snapshot_publication_uncertain" if exc.published else exc.code
        return RunRestorePreparationError(code, exc.message)
    if isinstance(exc, OSError):
        return RunRestorePreparationError("write_failed", str(exc))
    return exc
