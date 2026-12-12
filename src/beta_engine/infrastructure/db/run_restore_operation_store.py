"""Server-owned durable preparation handles for existing-Run recovery.

request.json reserves a nonce and its exact source/target binding before work.
operation.json is the last publication, after the application has prepared and
reviewed the immutable preparation/ bundle. Neither record permits a DB write.
Reads never create directories, repair incomplete work, or collect old backups.
"""

from __future__ import annotations

from dataclasses import dataclass, field
import os
from pathlib import Path

from beta_engine.domain.run_branch_archive import decode, digest
from beta_engine.infrastructure.db.run_restore_operation_io import (
    checked_directory, create_operation, create_root, operation_failure,
    publish_record, read_record, require_operation_entries,
)
from beta_engine.infrastructure.db.run_restore_operation_records import (
    OPERATION_FILENAME, PREPARATION_DIRECTORY, REQUEST_FILENAME,
    OperationBinding, OperationHandle, OperationReview, OperationStoreError,
    ReadyOperation, encode_record, operation_id_for, validate_operation_id,
)
from beta_engine.infrastructure.db.run_restore_preparation_manifest import (
    MAX_MANIFEST_BYTES, OwnedDirectory, open_bundle, read_bytes,
)
from beta_engine.infrastructure.db.sqlite_safety_backup_io import require_identity
from beta_engine.infrastructure.db.sqlite_safety_backup_records import BackupBudget, BackupControl

__all__ = [
    "RunRestoreOperationStore", "OperationHandle", "OperationReview",
    "ReadyOperation", "OperationStoreError", "operation_id_for",
]


def _incomplete(operation_id: str, *, published: bool) -> None:
    raise OperationStoreError(
        "operation_incomplete",
        "This nonce is already reserved but its final review is incomplete; the existing backup is retained",
        operation_id=operation_id, published=published,
    )


def _binding_matches(actual: OperationBinding, expected: OperationBinding) -> None:
    if actual != expected:
        raise OperationStoreError(
            "prepare_request_id_reused", "This preparation nonce has another source archive or target Run",
            operation_id=expected.operation_id, published=True,
        )


def _ready_matches(ready: ReadyOperation, binding: OperationBinding, review=None) -> None:
    _binding_matches(ready.binding, binding)
    if review is not None and ready.review != review:
        raise OperationStoreError(
            "operation_record_conflict", "A ready operation already retains another original review",
            operation_id=ready.operation_id, published=True,
        )


def _bundle_binding(path: Path, binding: OperationBinding, review: OperationReview, budget) -> None:
    bundle = open_bundle(path)
    raw = read_bytes(bundle.manifest, budget, maximum_bytes=MAX_MANIFEST_BYTES)
    if digest(raw) != review.preparation_fingerprint:
        raise OperationStoreError("operation_record_invalid", "The operation's preparation fingerprint differs from its manifest")
    data = decode(raw)
    if type(data) is not dict:
        raise OperationStoreError("operation_record_invalid", "Preparation manifest must be an object")
    source = data.get("source")
    if type(source) is not dict:
        raise OperationStoreError("operation_record_invalid", "Preparation manifest source is missing")
    if (source.get("archive_digest"), data.get("target_run_id")) != (
        binding.source_archive_digest, binding.target_run_id,
    ):
        raise OperationStoreError("operation_record_invalid", "Preparation manifest differs from the reserved source/target")
    _bundle_residue(bundle, raw, budget)
    require_identity(bundle.directory)


def _bundle_residue(bundle, raw: bytes, budget) -> None:
    if bundle.stage is None:
        return
    if read_bytes(bundle.stage, budget, maximum_bytes=MAX_MANIFEST_BYTES) != raw:
        raise OperationStoreError("operation_record_invalid", "Preparation publication residue differs from its manifest")


@dataclass(frozen=True)
class RunRestoreOperationStore:
    root: Path
    control: BackupControl | None = field(default=None, kw_only=True)

    def __post_init__(self):
        object.__setattr__(self, "root", Path(os.path.abspath(os.fspath(self.root))))
        if self.control is not None and type(self.control) is not BackupControl:
            raise OperationStoreError("invalid_control", "Use the supported BackupControl")

    def _budget(self):
        return BackupBudget(self.control if self.control is not None else BackupControl())

    def bundle_path(self, operation_id: str) -> Path:
        """Pure path derivation for receipt-first retry; never touches storage."""
        return self.root / validate_operation_id(operation_id) / PREPARATION_DIRECTORY

    def reserve(self, prepare_request_id: str, source_archive_digest: str, target_run_id: str):
        operation_id = operation_id_for(prepare_request_id)
        owner = None
        try:
            binding = OperationBinding(prepare_request_id, source_archive_digest, target_run_id)
            budget = self._budget()
            root = create_root(self.root)
            try:
                owner = create_operation(root, operation_id)
            except FileExistsError:
                return self._existing(binding)
            request, synced = publish_record(owner, REQUEST_FILENAME, encode_record(binding.to_dict()), budget)
            require_identity(root)
            return OperationHandle(binding, self.bundle_path(operation_id), root,
                                   owner.identity, request, synced)
        except BaseException as exc:
            self._raise_failure(exc, operation_id, owner)

    def _existing(self, binding: OperationBinding) -> ReadyOperation:
        directory = checked_directory(self.root / binding.operation_id)
        names = require_operation_entries(directory)
        if REQUEST_FILENAME not in names:
            _incomplete(binding.operation_id, published=False)
        data, _identity = read_record(directory, REQUEST_FILENAME, self._budget())
        _binding_matches(OperationBinding.from_dict(data), binding)
        return self.read(binding.operation_id)

    def read(self, operation_id: str) -> ReadyOperation:
        operation_id = validate_operation_id(operation_id)
        try:
            budget = self._budget()
            root, directory = self._open_existing(operation_id)
            names = require_operation_entries(directory)
            if REQUEST_FILENAME not in names:
                _incomplete(operation_id, published=False)
            request, _identity = read_record(directory, REQUEST_FILENAME, budget)
            binding = OperationBinding.from_dict(request)
            if binding.operation_id != operation_id:
                raise OperationStoreError("operation_record_invalid", "Request record belongs to another operation")
            ready = self._read_ready(directory, binding, budget)
            require_identity(root)
            return ready
        except BaseException as exc:
            self._raise_failure(exc, operation_id, None)

    def _open_existing(self, operation_id: str):
        try:
            return checked_directory(self.root), checked_directory(self.root / operation_id)
        except FileNotFoundError as exc:
            raise OperationStoreError(
                "operation_not_found", "The requested operation does not exist",
                operation_id=operation_id,
            ) from exc

    def _read_ready(self, directory, binding, budget) -> ReadyOperation:
        names = require_operation_entries(directory)
        if OPERATION_FILENAME not in names or PREPARATION_DIRECTORY not in names:
            _incomplete(binding.operation_id, published=True)
        data, _identity = read_record(directory, OPERATION_FILENAME, budget)
        ready = ReadyOperation.from_dict(data, self.bundle_path(binding.operation_id))
        _ready_matches(ready, binding)
        _bundle_binding(ready.bundle_path, binding, ready.review, budget)
        require_identity(directory)
        return ready

    def complete(self, handle: OperationHandle, review: OperationReview) -> ReadyOperation:
        operation_id = handle.operation_id if type(handle) is OperationHandle else None
        owner = None
        try:
            self._require_handle(handle)
            if type(review) is not OperationReview:
                raise OperationStoreError("operation_record_invalid", "Use OperationReview")
            budget = self._budget()
            names = require_operation_entries(handle.directory_identity)
            if OPERATION_FILENAME in names:
                ready = self.read(operation_id)
                _ready_matches(ready, handle.binding, review)
                return ready
            if PREPARATION_DIRECTORY not in names:
                _incomplete(operation_id, published=True)
            _bundle_binding(handle.bundle_path, handle.binding, review, budget)
            ready = ReadyOperation(handle.binding, review, handle.bundle_path)
            owner = OwnedDirectory(handle.directory_identity)
            _identity, synced = publish_record(owner, OPERATION_FILENAME, encode_record(ready.to_dict()), budget)
            require_identity(handle.root_identity)
            return ReadyOperation(handle.binding, review, handle.bundle_path, synced)
        except BaseException as exc:
            self._raise_failure(exc, operation_id, owner)

    def _require_handle(self, handle: OperationHandle) -> None:
        if type(handle) is not OperationHandle:
            raise OperationStoreError("operation_record_invalid", "Use the newly reserved operation handle")
        if handle.root_identity.path != self.root or handle.bundle_path != self.bundle_path(handle.operation_id):
            raise OperationStoreError("unsafe_operation_path", "The operation handle belongs to another store")
        if handle.directory_identity.path != self.root / handle.operation_id:
            raise OperationStoreError("unsafe_operation_path", "The operation handle has a foreign directory")
        require_identity(handle.root_identity)
        require_identity(handle.directory_identity)
        require_identity(handle.request_identity)
        data, identity = read_record(handle.directory_identity, REQUEST_FILENAME, self._budget())
        if identity != handle.request_identity:
            raise OperationStoreError("operation_store_changed", "The reserved request file was replaced")
        _binding_matches(OperationBinding.from_dict(data), handle.binding)

    @staticmethod
    def _raise_failure(exc: BaseException, operation_id, owner) -> None:
        if owner is not None and owner.publication_attempted:
            raise OperationStoreError(
                "operation_publication_uncertain",
                "The operation publication may exist; retain it and verify before retrying",
                operation_id=operation_id, published=True,
            ) from exc
        failure = operation_failure(exc, operation_id)
        if failure is exc:
            raise exc
        raise failure from exc
