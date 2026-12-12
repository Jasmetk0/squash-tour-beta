"""Durable reviewed backup preparation; this module never replaces a Run.

Source validation uses the production archive parser and isolated installer.
The target inventory comes only from an independently restored physical image.
The stable external fingerprint, not a self-asserted manifest hash, binds reopen.
"""

from __future__ import annotations

import re
import sqlite3
from contextlib import closing
from dataclasses import dataclass
from pathlib import Path

from beta_engine.domain.run_branch_archive import (
    Archive,
    ArchiveError,
    FULL_RUN_FORMAT,
    FULL_RUN_SCOPE,
    MAX_ARCHIVE_BYTES,
    decode,
    digest,
    encode,
)
from beta_engine.infrastructure.db.run_branch_archive import validate_in_isolated_database
from beta_engine.infrastructure.db.run_restore_inventory import read_run_restore_inventory
from beta_engine.infrastructure.db.run_restore_native_prospects import (
    OWNERSHIP as NATIVE_PROSPECT_OWNERSHIP, require_retained_native_prospects,
)
from beta_engine.infrastructure.db.run_restore_preparation_manifest import (
    BACKUP_DIRECTORY,
    MAX_MANIFEST_BYTES,
    SOURCE_FILENAME,
    BundleFiles,
    RunRestorePreparation,
    RunRestorePreparationError,
    open_bundle,
    preparation_failure,
    publish_manifest,
    read_bytes,
    remember_snapshot,
    reserve_operation,
    reserve_verification,
    verify_bundle_bytes,
    write_new,
)
from beta_engine.infrastructure.db.sqlite_safety_backup import (
    DATABASE_FILENAME,
    BackupControl,
    SqliteSnapshotDescriptor,
    create_sqlite_safety_backup,
    restore_sqlite_safety_backup,
)
from beta_engine.infrastructure.db.sqlite_safety_backup_io import (
    digest_file,
    require_identity,
    require_source,
)
from beta_engine.infrastructure.db.sqlite_safety_backup_records import BackupBudget

SCHEMA_VERSION = "run_restore_preparation.v1"
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


@dataclass(frozen=True)
class PrepareRunRestoreRequest:
    source_archive: bytes
    target_run_id: str

    def __post_init__(self):
        if type(self.source_archive) is not bytes:
            raise RunRestorePreparationError("invalid_request", "Source archive must be immutable bytes.")
        if type(self.target_run_id) is not str:
            raise RunRestorePreparationError("invalid_request", "Target Run identity must be a string.")
        if not self.target_run_id.strip():
            raise RunRestorePreparationError("invalid_request", "Target Run identity is required.")


@dataclass(frozen=True)
class _ValidatedArchive:
    raw: bytes
    archive: Archive


def _budget(control: BackupControl | None) -> BackupBudget:
    if control is None:
        control = BackupControl()
    if type(control) is not BackupControl:
        raise RunRestorePreparationError("invalid_control", "Use the supported BackupControl.")
    return BackupBudget(control)


def _phase_control(budget: BackupBudget) -> BackupControl:
    def check_global_budget():
        budget.check()
        return False

    return BackupControl(
        timeout_seconds=budget.control.timeout_seconds, cancelled=check_global_budget,
    )


def _validated_source(request: PrepareRunRestoreRequest, budget: BackupBudget) -> _ValidatedArchive:
    if type(request) is not PrepareRunRestoreRequest:
        raise RunRestorePreparationError("invalid_request", "Use PrepareRunRestoreRequest.")
    budget.check()
    archive = Archive(request.source_archive)
    if (archive.envelope.format, archive.envelope.scope) != (FULL_RUN_FORMAT, FULL_RUN_SCOPE):
        raise RunRestorePreparationError(
            "source_scope_unsupported", "Existing-Run preparation requires a complete Saved Run archive.",
        )
    if archive.run.run_id != request.target_run_id:
        raise RunRestorePreparationError(
            "source_run_mismatch", "The source Run identity must equal the requested target Run.",
        )
    budget.check()
    # Existing isolated validation is synchronous. Cooperative checks surround
    # it; this API does not claim to interrupt parser work or kernel I/O.
    validate_in_isolated_database(archive)
    budget.check()
    return _ValidatedArchive(request.source_archive, archive)


def _read_inventory(path: Path, archive: Archive, budget: BackupBudget):
    run_id = archive.run.run_id
    identity = require_source(path, sealed=True)
    with closing(sqlite3.connect(
        path.resolve().as_uri() + "?mode=ro&immutable=1",
        uri=True, timeout=0.0, isolation_level=None,
    )) as connection:
        connection.set_progress_handler(budget.sqlite_progress, 1000)
        try:
            connection.execute("PRAGMA query_only=ON")
            connection.execute("BEGIN")
            connection.execute("SELECT rootpage FROM sqlite_master LIMIT 1").fetchone()
            require_identity(identity)
            inventory = read_run_restore_inventory(connection, run_id, check=budget.check)
            if inventory.coverage_complete and any(
                row["ownership"] == NATIVE_PROSPECT_OWNERSHIP
                for row in inventory.to_dict()["tables"]
            ):
                require_retained_native_prospects(connection, archive, check=budget.check)
        except sqlite3.Error:
            budget.check()
            raise
    budget.check()
    require_identity(identity)
    if inventory.to_dict()["target_exists"] is not True:
        raise RunRestorePreparationError("target_missing", "The captured database has no requested target Run.")
    return inventory


def _verified_inventory(snapshot, descriptor, archive, budget):
    scratch = reserve_verification()
    try:
        destination = scratch.path / "restored"
        restored = restore_sqlite_safety_backup(
            snapshot.path, destination, expected_descriptor=descriptor,
            control=_phase_control(budget),
        )
        verified_file = remember_snapshot(scratch, destination)
        if not descriptor.content_matches(restored):
            raise RunRestorePreparationError("snapshot_mismatch", "Independent restore content differs.")
        inventory = _read_inventory(verified_file.path, archive, budget)
        if digest_file(verified_file, budget) != (descriptor.size_bytes, descriptor.sha256):
            raise RunRestorePreparationError("snapshot_mismatch", "The inventory's verified image changed.")
        return inventory
    finally:
        scratch.cleanup()


def _manifest_body(archive, inventory, descriptor):
    return {
        "schema_version": SCHEMA_VERSION,
        "preparation_status": "prepared" if inventory.coverage_complete else "blocked",
        "source": {
            "file": SOURCE_FILENAME,
            "archive_digest": archive.raw_digest,
            "archive_size_bytes": archive.size,
            "run_id": archive.run.run_id,
            "format": archive.envelope.format,
            "scope": archive.envelope.scope,
        },
        "target_run_id": archive.run.run_id,
        "target_inventory": inventory.to_dict(),
        "target_inventory_fingerprint": inventory.fingerprint,
        "backup": {
            "file": BACKUP_DIRECTORY + "/" + DATABASE_FILENAME,
            "descriptor": descriptor.to_dict(),
        },
        "verification": {
            "independent_restore_verified": True,
            "inventory_from_verified_restore": True,
            "snapshot_sha256": descriptor.sha256,
        },
        "can_replace": False,
        "selective_run_rollback": False,
    }


def _capture_bundle(owner, raw, database, budget):
    source = write_new(owner, SOURCE_FILENAME, raw, budget)
    backup_directory = owner.path / BACKUP_DIRECTORY
    descriptor = create_sqlite_safety_backup(
        database, backup_directory, control=_phase_control(budget),
    )
    snapshot = remember_snapshot(owner, backup_directory)
    return BundleFiles(
        owner.identity, source, owner.directories[backup_directory], snapshot,
    ), descriptor


def _prepare_owned(owner, source, database, budget):
    archive = source.archive
    bundle, descriptor = _capture_bundle(owner, source.raw, database, budget)
    inventory = _verified_inventory(bundle.snapshot, descriptor, archive, budget)
    budget.check()
    raw = encode(_manifest_body(archive, inventory, descriptor))
    budget.check()

    def verify_files():
        verify_bundle_bytes(bundle, (archive.size, archive.raw_digest), descriptor, budget)

    synced = publish_manifest(owner, raw, budget, verify_files)
    return RunRestorePreparation(raw, publication_directory_fsynced=synced)


def prepare_run_restore(
    request: PrepareRunRestoreRequest, target_database: Path, new_operation_directory: Path,
    *, control: BackupControl | None = None,
) -> RunRestorePreparation:
    """Prepare a new immutable bundle; this never writes to the target database."""
    budget = _budget(control)
    archive = _validated_source(request, budget)
    owner = None
    try:
        owner = reserve_operation(new_operation_directory)
        return _prepare_owned(owner, archive, target_database, budget)
    except BaseException as exc:
        failure = preparation_failure(exc, owner)
        if failure is exc:
            raise
        raise failure from exc
    finally:
        if owner is not None:
            owner.cleanup()


def _pinned_manifest(bundle: BundleFiles, expected_fingerprint: str, budget):
    if type(expected_fingerprint) is not str:
        raise RunRestorePreparationError("preparation_mismatch", "A reviewed external fingerprint is required.")
    if _SHA256.fullmatch(expected_fingerprint) is None:
        raise RunRestorePreparationError("preparation_mismatch", "The external fingerprint is not SHA-256.")
    raw = read_bytes(bundle.manifest, budget, maximum_bytes=MAX_MANIFEST_BYTES)
    if digest(raw) != expected_fingerprint:
        raise RunRestorePreparationError("preparation_mismatch", "Manifest bytes differ from the reviewed preparation.")
    try:
        data = decode(raw)
    except ArchiveError as exc:
        raise RunRestorePreparationError("manifest_invalid", str(exc)) from exc
    if type(data) is not dict:
        raise RunRestorePreparationError("manifest_invalid", "The manifest must be a JSON object.")
    _verify_manifest_files(bundle, raw, budget)
    return raw, data


def _verify_manifest_files(bundle, raw, budget) -> None:
    binding = (len(raw), digest(raw))
    if digest_file(bundle.manifest, budget) != binding:
        raise RunRestorePreparationError("preparation_mismatch", "Manifest bytes changed during verification.")
    if bundle.stage is not None:
        residue = read_bytes(bundle.stage, budget, maximum_bytes=MAX_MANIFEST_BYTES)
        if residue != raw:
            raise RunRestorePreparationError("manifest_invalid", "The residual stage differs from the pinned manifest.")


def _manifest_inputs(data):
    try:
        source_binding = (data["source"]["archive_size_bytes"], data["source"]["archive_digest"])
        descriptor = SqliteSnapshotDescriptor.from_dict(data["backup"]["descriptor"])
        return data["target_run_id"], source_binding, descriptor
    except (KeyError, TypeError) as exc:
        raise RunRestorePreparationError("manifest_invalid", "Required manifest fields are missing or invalid.") from exc


def _rebuild_manifest(bundle, data, budget):
    run_id, source_binding, descriptor = _manifest_inputs(data)
    source_raw = read_bytes(
        bundle.source, budget, maximum_bytes=MAX_ARCHIVE_BYTES, expected_size=source_binding[0],
    )
    if (len(source_raw), digest(source_raw)) != source_binding:
        raise RunRestorePreparationError("source_archive_mismatch", "Source bytes differ from the bound archive.")
    source = _validated_source(PrepareRunRestoreRequest(source_raw, run_id), budget)
    archive = source.archive
    inventory = _verified_inventory(bundle.snapshot, descriptor, archive, budget)
    if encode(inventory.to_dict()) != encode(data.get("target_inventory")):
        raise RunRestorePreparationError("inventory_mismatch", "The derived target inventory differs from the manifest.")
    budget.check()
    rebuilt = encode(_manifest_body(archive, inventory, descriptor))
    verify_bundle_bytes(bundle, source_binding, descriptor, budget)
    return rebuilt


def load_run_restore_preparation(
    operation_directory: Path, *, expected_fingerprint: str,
    control: BackupControl | None = None,
) -> RunRestorePreparation:
    """Read-only reopen with the caller's original pin and independent verification."""
    budget = _budget(control)
    try:
        bundle = open_bundle(operation_directory)
        raw, data = _pinned_manifest(bundle, expected_fingerprint, budget)
        if _rebuild_manifest(bundle, data, budget) != raw:
            raise RunRestorePreparationError("manifest_invalid", "The manifest differs from independently derived facts.")
        budget.check()
        _verify_manifest_files(bundle, raw, budget)
        return RunRestorePreparation(raw)
    except BaseException as exc:
        failure = preparation_failure(exc, None)
        if failure is exc:
            raise
        raise failure from exc
