"""Closed reviewed Run replacement commands and historical receipts.

A receipt is an operation journal, not a claim that its old roster is current.
The externally reviewed fingerprint binds both replacement and return state.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from datetime import datetime
import re

from beta_engine.domain.run_branch_archive import decode, digest, encode, fail

REVIEW_SCHEMA = "run_existing_restore_review.v1"
RECEIPT_SCHEMA = "run_existing_restore_operation_receipt.v1"
REQUEST_SCHEMA = "run_existing_restore_request.v1"
PROFILE = "metadata_existing_run_restore.v1"
STANDALONE_SAME_MATCH_PROFILE = "standalone_same_match_existing_run_restore.v1"
NATIVE_VIEWER_PROFILE = "native_same_sporting_viewer_restore.v1"
_SUPPORTED_PROFILES = frozenset({PROFILE, STANDALONE_SAME_MATCH_PROFILE, NATIVE_VIEWER_PROFILE})
REPLACE_MODE = "replace_existing_run"
RETURN_MODE = "return_run_backup"

_REVIEW_FIELDS = frozenset({
    "schema_version", "profile", "run_id", "preparation_fingerprint",
    "archive_digest", "backup_sha256", "target_fingerprint",
    "candidate_fingerprint", "return_fingerprint", "reviewed_at",
})
_RESULT_FIELDS = frozenset({
    "schema_version", "mode", "status", "command_id", "run_id",
    "archive_digest", "preparation_fingerprint", "preview_fingerprint",
    "before_fingerprint", "after_fingerprint", "replacement_command_id", "review",
})
_HASH = re.compile(r"[0-9a-f]{64}\Z")
_TIME_FORMAT = "%Y-%m-%d %H:%M:%S"


def require_hash(value, *, code="invalid_restore_review"):
    if type(value) is not str or _HASH.fullmatch(value) is None:
        fail(code, "An exact SHA-256 review fingerprint is required.")
    return value


def require_reviewed_at(value, *, code="invalid_restore_review"):
    if type(value) is not str:
        fail(code, "The reviewed UTC operation time is required.")
    try:
        valid = datetime.strptime(value, _TIME_FORMAT).strftime(_TIME_FORMAT) == value
    except ValueError:
        valid = False
    if not valid:
        fail(code, "The reviewed operation time must be YYYY-MM-DD HH:MM:SS in UTC.")
    return value


def _text(value, label, maximum, code):
    if type(value) is not str or not value.strip() or len(value) > maximum:
        fail(code, f"{label} must be nonblank text up to {maximum} characters.")
    return value


@dataclass(frozen=True)
class _CommandFields:
    mode: str
    command_id: str
    preparation_fingerprint: str
    explicit_confirmation: bool
    operator_label: str
    audit_reason: str
    expected_preview_fingerprint: str | None = None
    reviewed_at: str | None = None
    replacement_command_id: str | None = None
    expected_current_fingerprint: str | None = None


def _validate_replacement_request(request):
    require_hash(request.expected_preview_fingerprint)
    require_reviewed_at(request.reviewed_at)
    if request.replacement_command_id is not None or request.expected_current_fingerprint is not None:
        fail("invalid_restore_request", "A replacement does not accept return bindings.")


def _validate_return_request(request):
    _text(request.replacement_command_id, "Replacement command ID", 128, "invalid_command_id")
    require_hash(request.expected_current_fingerprint)
    require_hash(request.expected_preview_fingerprint)
    if request.reviewed_at is not None:
        fail("invalid_restore_request", "Return uses its original replacement's reviewed time.")


def command_request(**fields):
    """Accept only the closed consent fields; return their canonical request data."""
    request = _CommandFields(**fields)
    if request.explicit_confirmation is not True:
        fail("confirmation_required", "Confirm the exact reviewed recovery operation.")
    _text(request.command_id, "Recovery command ID", 128, "invalid_command_id")
    _text(request.operator_label, "Operator label", 160, "invalid_restore_audit")
    _text(request.audit_reason, "Audit reason", 1000, "invalid_restore_audit")
    require_hash(request.preparation_fingerprint, code="preparation_mismatch")
    if request.mode == REPLACE_MODE:
        _validate_replacement_request(request)
    elif request.mode == RETURN_MODE:
        _validate_return_request(request)
    else:
        fail("invalid_restore_request", "Unknown recovery operation.")
    return {"schema_version": REQUEST_SCHEMA, **asdict(request)}


def review_fingerprint(review):
    return digest(encode(review))


def validate_review(review):
    code = "invalid_restore_receipt"
    if type(review) is not dict or set(review) != _REVIEW_FIELDS:
        fail(code, "Unknown or missing recovery review fields.")
    if review["schema_version"] != REVIEW_SCHEMA:
        fail(code, "Unsupported recovery review profile.")
    if type(review["profile"]) is not str:
        fail(code, "Unsupported recovery review profile.")
    if review["profile"] not in _SUPPORTED_PROFILES:
        fail(code, "Unsupported recovery review profile.")
    _text(review["run_id"], "Run ID", 128, code)
    require_reviewed_at(review["reviewed_at"], code=code)
    for name in (
        "preparation_fingerprint", "archive_digest", "backup_sha256",
        "target_fingerprint", "candidate_fingerprint", "return_fingerprint",
    ):
        require_hash(review[name], code=code)
    return review


def operation_result(review, request):
    validate_review(review)
    replacing = request["mode"] == REPLACE_MODE
    return {
        "schema_version": RECEIPT_SCHEMA,
        "mode": request["mode"],
        "status": "restored" if replacing else "returned",
        "command_id": request["command_id"],
        "run_id": review["run_id"],
        "archive_digest": review["archive_digest"],
        "preparation_fingerprint": review["preparation_fingerprint"],
        "preview_fingerprint": review_fingerprint(review),
        "before_fingerprint": review["target_fingerprint" if replacing else "candidate_fingerprint"],
        "after_fingerprint": review["candidate_fingerprint" if replacing else "return_fingerprint"],
        "replacement_command_id": request["command_id"] if replacing else request["replacement_command_id"],
        "review": review,
    }


def validate_operation_result(value):
    """Shape and internal review binding, not permission to replay or replace."""
    code = "invalid_restore_receipt"
    if type(value) is not dict or set(value) != _RESULT_FIELDS:
        fail(code, "Unknown or missing recovery receipt fields.")
    if value["schema_version"] != RECEIPT_SCHEMA:
        fail(code, "Unsupported recovery receipt schema.")
    review = validate_review(value["review"])
    mode = value["mode"]
    if type(mode) is not str or mode not in {REPLACE_MODE, RETURN_MODE}:
        fail(code, "Unknown historical recovery mode.")
    _text(value["command_id"], "Recovery command ID", 128, code)
    _text(value["replacement_command_id"], "Replacement command ID", 128, code)
    request = {
        "mode": mode, "command_id": value["command_id"],
        "replacement_command_id": value["replacement_command_id"],
    }
    if value != operation_result(review, request):
        fail(code, "Recovery receipt differs from its closed reviewed operation.")
    return value


def checked_operation_receipt(row, request):
    """Replay only the exact consent/audit request, without inspecting live state."""
    expected = digest(encode(request))
    if row.request_fingerprint != expected:
        fail("command_id_reused", "Command ID already belongs to a different reviewed operation.")
    try:
        result = validate_operation_result(decode(row.result_json))
    except (TypeError, KeyError) as exc:
        fail("invalid_restore_receipt", f"Malformed recovery receipt: {exc}")
    review = result["review"]
    if result != operation_result(review, request):
        fail("invalid_restore_receipt", "Stored operation result does not match this command.")
    if (
        row.command_id != request["command_id"]
        or row.archive_digest != review["archive_digest"]
        or row.preview_fingerprint != review_fingerprint(review)
        or row.operator_label != request["operator_label"]
        or row.audit_reason != request["audit_reason"]
        or review["preparation_fingerprint"] != request["preparation_fingerprint"]
    ):
        fail("invalid_restore_receipt", "Recovery receipt headers differ from the request.")
    if row.preview_fingerprint != request["expected_preview_fingerprint"]:
        fail("invalid_restore_receipt", "Historical review differs from the original consent.")
    if request["mode"] == REPLACE_MODE:
        if review["reviewed_at"] != request["reviewed_at"]:
            fail("invalid_restore_receipt", "Replacement review differs from the original consent.")
    elif review["candidate_fingerprint"] != request["expected_current_fingerprint"]:
        fail("invalid_restore_receipt", "Return target differs from the original consent.")
    return result
