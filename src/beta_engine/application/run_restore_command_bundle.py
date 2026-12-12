"""Load an externally pinned preparation into a disposable verified database.

Only the disposable image may be changed by review dry-runs. The source bundle
and live target are never opened for writing by this loader.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path

from beta_engine.application.run_restore_preparation_service import (
    _budget, _phase_control, load_run_restore_preparation,
)
from beta_engine.domain.run_branch_archive import Archive, MAX_ARCHIVE_BYTES, digest, fail
from beta_engine.infrastructure.db.run_restore_preparation_manifest import (
    RunRestorePreparation, open_bundle, read_bytes, remember_snapshot, reserve_verification,
)
from beta_engine.infrastructure.db.sqlite_safety_backup import (
    BackupControl, restore_sqlite_safety_backup,
)
from beta_engine.infrastructure.db.sqlite_safety_backup_io import digest_file, require_identity
from beta_engine.infrastructure.db.sqlite_safety_backup_records import BackupBudget


@dataclass(frozen=True)
class VerifiedRunRestoreBundle:
    preparation: RunRestorePreparation
    archive: Archive
    database: Path
    budget: BackupBudget

    @property
    def manifest(self):
        return self.preparation.to_dict()


@contextmanager
def verified_run_restore_bundle(
    operation_directory: Path, *, preparation_fingerprint: str,
    control: BackupControl | None = None,
):
    budget = _budget(control)
    preparation = load_run_restore_preparation(
        operation_directory, expected_fingerprint=preparation_fingerprint,
        control=_phase_control(budget),
    )
    manifest = preparation.to_dict()
    if manifest["preparation_status"] != "prepared":
        fail("restore_coverage_incomplete", "The captured target ownership is incomplete.")
    files = open_bundle(operation_directory)
    raw = read_bytes(
        files.source, budget, maximum_bytes=MAX_ARCHIVE_BYTES,
        expected_size=manifest["source"]["archive_size_bytes"],
    )
    if digest(raw) != manifest["source"]["archive_digest"]:
        fail("source_archive_mismatch", "The source differs from the externally pinned preparation.")
    # Exact bytes were already validated by the production isolated installer
    # inside load_run_restore_preparation. Do not substitute any later file.
    archive = Archive(raw)
    owner = reserve_verification()
    try:
        destination = owner.path / "restored"
        descriptor = preparation.snapshot_descriptor
        restored = restore_sqlite_safety_backup(
            files.snapshot.path, destination, expected_descriptor=descriptor,
            control=_phase_control(budget),
        )
        snapshot = remember_snapshot(owner, destination)
        require_identity(snapshot)
        if (
            not descriptor.content_matches(restored)
            or digest_file(snapshot, budget) != (descriptor.size_bytes, descriptor.sha256)
        ):
            fail("snapshot_mismatch", "The independent recovery image differs from the backup.")
        budget.check()
        yield VerifiedRunRestoreBundle(preparation, archive, snapshot.path, budget)
    finally:
        owner.cleanup()
