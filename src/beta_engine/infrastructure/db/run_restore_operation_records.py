"""Closed immutable records for server-owned Run restore preparations.

These records locate a reviewed bundle. They grant no Run mutation authority.
The application must verify the bundle and its external review pins again.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
import hashlib
import json
from pathlib import Path
import re

from beta_engine.infrastructure.db.sqlite_safety_backup_io import PathIdentity

REQUEST_SCHEMA = "run_restore_operation_request.v1"
RECORD_SCHEMA = "run_restore_operation_record.v1"
PREPARATION_DIRECTORY = "preparation"
REQUEST_FILENAME = "request.json"
OPERATION_FILENAME = "operation.json"
MAX_RECORD_BYTES = 16 * 1024
_NONCE = re.compile(r"[A-Za-z0-9][A-Za-z0-9._:-]{0,127}\Z")
_SHA256 = re.compile(r"[0-9a-f]{64}\Z")


class OperationStoreError(RuntimeError):
    def __init__(self, code: str, message: str, *, operation_id=None, published=False):
        super().__init__(f"{code}: {message}")
        self.code = code
        self.message = message
        self.operation_id = operation_id
        self.published = published


def encode_record(value) -> bytes:
    return json.dumps(value, ensure_ascii=True, sort_keys=True,
                      separators=(",", ":"), allow_nan=False).encode("ascii")


def _require(condition, code: str, message: str) -> None:
    if not condition:
        raise OperationStoreError(code, message)


def _mapping(value, fields: set[str]) -> dict:
    _require(type(value) is dict, "operation_record_invalid", "Record must be a JSON object")
    _require(set(value) == fields, "operation_record_invalid", "Unknown or missing record fields")
    return value


def validate_operation_id(value: str) -> str:
    _require(type(value) is str, "invalid_operation_id", "Operation ID must be text")
    _require(_SHA256.fullmatch(value) is not None, "invalid_operation_id", "Operation ID must be lowercase SHA-256")
    return value


def _digest(value, label: str) -> None:
    _require(type(value) is str, "operation_record_invalid", f"{label} must be text")
    _require(_SHA256.fullmatch(value) is not None, "operation_record_invalid", f"{label} must be lowercase SHA-256")


def operation_id_for(prepare_request_id: str) -> str:
    _require(type(prepare_request_id) is str, "invalid_prepare_request_id", "Preparation nonce must be text")
    _require(_NONCE.fullmatch(prepare_request_id) is not None,
             "invalid_prepare_request_id", "Preparation nonce must be 1–128 ASCII identity characters")
    raw = encode_record({"schema_version": REQUEST_SCHEMA, "prepare_request_id": prepare_request_id})
    return hashlib.sha256(raw).hexdigest()


@dataclass(frozen=True)
class OperationBinding:
    prepare_request_id: str
    source_archive_digest: str
    target_run_id: str

    def __post_init__(self):
        operation_id_for(self.prepare_request_id)
        _digest(self.source_archive_digest, "Source archive digest")
        _require(type(self.target_run_id) is str, "invalid_operation_target", "Target Run ID must be text")
        _require(0 < len(self.target_run_id) <= 128, "invalid_operation_target", "Target Run ID has an invalid length")
        _require(self.target_run_id.strip() == self.target_run_id,
                 "invalid_operation_target", "Target Run ID must retain its exact normalized form")

    @property
    def operation_id(self) -> str:
        return operation_id_for(self.prepare_request_id)

    def to_dict(self) -> dict:
        return {
            "schema_version": REQUEST_SCHEMA, "operation_id": self.operation_id,
            "prepare_request_id": self.prepare_request_id,
            "source_archive_digest": self.source_archive_digest, "target_run_id": self.target_run_id,
        }

    @classmethod
    def from_dict(cls, value):
        data = _mapping(value, {
            "schema_version", "operation_id", "prepare_request_id",
            "source_archive_digest", "target_run_id",
        })
        _require(data["schema_version"] == REQUEST_SCHEMA, "operation_record_invalid", "Unknown request schema")
        result = cls(data["prepare_request_id"], data["source_archive_digest"], data["target_run_id"])
        _require(data["operation_id"] == result.operation_id, "operation_record_invalid", "Operation ID differs from its nonce")
        return result


@dataclass(frozen=True)
class OperationReview:
    preparation_fingerprint: str
    reviewed_at: str
    preview_fingerprint: str

    def __post_init__(self):
        _digest(self.preparation_fingerprint, "Preparation fingerprint")
        _digest(self.preview_fingerprint, "Preview fingerprint")
        _require(type(self.reviewed_at) is str, "operation_record_invalid", "Reviewed time must be text")
        try:
            value = datetime.strptime(self.reviewed_at, "%Y-%m-%d %H:%M:%S")
            valid = value.strftime("%Y-%m-%d %H:%M:%S") == self.reviewed_at
        except ValueError:
            valid = False
        _require(valid, "operation_record_invalid", "Reviewed time must be an exact UTC timestamp")

    def to_dict(self) -> dict:
        return {
            "preparation_fingerprint": self.preparation_fingerprint,
            "reviewed_at": self.reviewed_at, "preview_fingerprint": self.preview_fingerprint,
        }

    @classmethod
    def from_dict(cls, value):
        return cls(**_mapping(value, {"preparation_fingerprint", "reviewed_at", "preview_fingerprint"}))


class _BoundOperation:
    @property
    def operation_id(self) -> str:
        return self.binding.operation_id

    @property
    def prepare_request_id(self) -> str:
        return self.binding.prepare_request_id

    @property
    def source_archive_digest(self) -> str:
        return self.binding.source_archive_digest

    @property
    def target_run_id(self) -> str:
        return self.binding.target_run_id


@dataclass(frozen=True)
class OperationHandle(_BoundOperation):
    binding: OperationBinding
    bundle_path: Path
    root_identity: PathIdentity
    directory_identity: PathIdentity
    request_identity: PathIdentity
    publication_directory_fsynced: bool


@dataclass(frozen=True)
class ReadyOperation(_BoundOperation):
    binding: OperationBinding
    review: OperationReview
    bundle_path: Path
    publication_directory_fsynced: bool | None = None

    @property
    def preparation_fingerprint(self) -> str:
        return self.review.preparation_fingerprint

    @property
    def reviewed_at(self) -> str:
        return self.review.reviewed_at

    @property
    def preview_fingerprint(self) -> str:
        return self.review.preview_fingerprint

    def to_dict(self) -> dict:
        return {
            "schema_version": RECORD_SCHEMA, "state": "ready",
            "request": self.binding.to_dict(), "review": self.review.to_dict(),
        }

    @classmethod
    def from_dict(cls, value, bundle_path: Path):
        data = _mapping(value, {"schema_version", "state", "request", "review"})
        _require(data["schema_version"] == RECORD_SCHEMA, "operation_record_invalid", "Unknown operation schema")
        _require(data["state"] == "ready", "operation_record_invalid", "Operation record is not ready")
        return cls(OperationBinding.from_dict(data["request"]),
                   OperationReview.from_dict(data["review"]), bundle_path)
