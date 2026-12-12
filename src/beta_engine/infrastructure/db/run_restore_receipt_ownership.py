"""Typed ownership of the global archive command namespace.

Shape/header validation identifies the result's Run owner. It does not prove a
Saved history, recreate a request fingerprint, or authorise receipt replay.
Source Run IDs of copy receipts are immutable provenance, never live ownership.
"""

from __future__ import annotations

from dataclasses import dataclass
import json
import re

from beta_engine.domain.run_branch_archive import ArchiveError
from beta_engine.domain.run_restore_command_receipt import (
    RECEIPT_SCHEMA as OPERATION_SCHEMA, validate_operation_result,
)

COLD_SCHEMA = "run_branch_archive_restore_receipt.v1"
COPY_SCHEMA = "run_archive_metadata_copy_receipt.v1"
_COMMON_FIELDS = frozenset({
    "schema_version", "command_id", "archive_digest", "preview_fingerprint",
    "run_id", "display_name", "selected_branch_id", "saved_head_revision_id",
    "viewer_branch_id",
})
_COLD_FIELDS = _COMMON_FIELDS | {"restored_branch_ids", "restored_revision_ids"}
_COPY_FIELDS = _COMMON_FIELDS | {
    "created_at", "source_archive_digest", "source_run_id", "plan_fingerprint",
    "source_canonical_digest", "origin_manifest_digest", "boundary_revision_id",
    "boundary_audit_id", "copied_branch_ids", "copied_revision_ids",
}
_HASH = re.compile(r"[0-9a-f]{64}\Z")


class ArchiveReceiptOwnershipError(ValueError):
    pass


def _require(condition: bool, message: str) -> None:
    if not condition:
        raise ArchiveReceiptOwnershipError(message)


def _unique_pairs(pairs: list) -> dict:
    result = {}
    for key, value in pairs:
        _require(key not in result, "Duplicate receipt JSON field")
        result[key] = value
    return result


def _invalid_constant(_value):
    raise ArchiveReceiptOwnershipError("Non-finite receipt JSON value")


def _payload(raw: str) -> dict:
    _require(type(raw) is str, "Archive receipt result must be JSON text")
    try:
        value = json.loads(raw, object_pairs_hook=_unique_pairs, parse_constant=_invalid_constant)
    except (ValueError, TypeError, RecursionError) as exc:
        raise ArchiveReceiptOwnershipError("Invalid archive receipt JSON") from exc
    _require(type(value) is dict, "Archive receipt result must be an object")
    return value


def _nonempty_text(value, label: str) -> str:
    _require(type(value) is str, f"{label} must be text")
    _require(len(value) > 0, f"{label} cannot be empty")
    return value


def _text(value, label: str, limit: int = 128) -> str:
    _nonempty_text(value, label)
    _require(len(value) <= limit, f"{label} has an invalid length")
    return value


def _hash(value, label: str) -> None:
    _require(type(value) is str, f"{label} must be a SHA-256 string")
    _require(_HASH.fullmatch(value) is not None, f"{label} is not SHA-256")


def _ids(value, label: str) -> tuple[str, ...]:
    _require(type(value) is list, f"{label} must be an identity list")
    result = tuple(_text(item, label) for item in value)
    _require(len(set(result)) == len(result), f"{label} repeats an identity")
    return result


def _header(row: dict, payload: dict) -> None:
    for name in ("command_id", "archive_digest", "preview_fingerprint"):
        _require(payload[name] == row[name], f"Archive receipt {name} differs from its header")
    for name in ("request_fingerprint", "archive_digest", "preview_fingerprint"):
        _hash(row[name], name)
    _text(row["operator_label"], "operator_label", 160)
    _nonempty_text(row["audit_reason"], "audit_reason")
    _text(row["created_at"], "created_at", 32)


def _common(payload: dict) -> None:
    for name in ("command_id", "run_id", "selected_branch_id", "saved_head_revision_id", "viewer_branch_id"):
        _text(payload[name], name)
    _text(payload["display_name"], "display_name", 256)


def _members(payload: dict, prefix: str) -> None:
    branches = _ids(payload[f"{prefix}_branch_ids"], "Branch IDs")
    revisions = _ids(payload[f"{prefix}_revision_ids"], "Saved Revision IDs")
    _require(payload["selected_branch_id"] in branches, "Selected Branch is absent")
    _require(payload["viewer_branch_id"] in branches, "Viewer Branch is absent")
    _require(payload["saved_head_revision_id"] in revisions, "Selected Saved HEAD is absent")


def _copy(payload: dict) -> None:
    _members(payload, "copied")
    for name in ("source_archive_digest", "plan_fingerprint", "source_canonical_digest", "origin_manifest_digest"):
        _hash(payload[name], name)
    for name in ("source_run_id", "boundary_revision_id", "boundary_audit_id"):
        _text(payload[name], name)
    _nonempty_text(payload["created_at"], "reviewed created_at")
    _require(payload["source_run_id"] != payload["run_id"], "A copy must have a new Run ID")
    _require(payload["boundary_revision_id"] in payload["copied_revision_ids"], "Copy boundary is absent")


@dataclass(frozen=True)
class ArchiveReceiptOwnership:
    run_id: str
    schema_version: str
    command_id: str
    references: tuple[tuple[str, tuple[str, ...]], ...]


def _reference_ids(payload: dict) -> tuple:
    prefix = "copied" if payload["schema_version"] == COPY_SCHEMA else "restored"
    references = [
        ("run", (payload["run_id"],)),
        ("branch", tuple(payload[f"{prefix}_branch_ids"])),
        ("revision", tuple(payload[f"{prefix}_revision_ids"])),
    ]
    if prefix == "copied":
        references.append(("audit", (payload["boundary_audit_id"],)))
    return tuple(references)


def validate_archive_receipt_references(ownership: ArchiveReceiptOwnership, indexes: dict) -> None:
    for kind, identities in ownership.references:
        owners = indexes.get(kind, {})
        for identity in identities:
            _require(
                owners.get(identity) == ownership.run_id,
                f"Archive receipt {kind} {identity!r} is missing or belongs to another Run",
            )


def archive_receipt_ownership(row: dict) -> ArchiveReceiptOwnership:
    payload = _payload(row["result_json"])
    schema = payload.get("schema_version")
    _require(type(schema) is str, "Archive receipt schema must be text")
    if schema == OPERATION_SCHEMA:
        try:
            validate_operation_result(payload)
            _header(row, payload)
        except (ArchiveError, TypeError, KeyError) as exc:
            raise ArchiveReceiptOwnershipError("Invalid historical recovery receipt") from exc
        return ArchiveReceiptOwnership(
            payload["run_id"], schema, payload["command_id"],
            (("run", (payload["run_id"],)),),
        )
    fields = {COLD_SCHEMA: _COLD_FIELDS, COPY_SCHEMA: _COPY_FIELDS}.get(schema)
    _require(fields is not None, "Unknown archive receipt schema")
    _require(set(payload) == fields, "Unknown or missing archive receipt fields")
    _header(row, payload)
    _common(payload)
    if schema == COPY_SCHEMA:
        _copy(payload)
    else:
        _members(payload, "restored")
    return ArchiveReceiptOwnership(
        payload["run_id"], schema, payload["command_id"], _reference_ids(payload),
    )
