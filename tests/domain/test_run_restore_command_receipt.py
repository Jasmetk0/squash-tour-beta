"""External review pins remain authoritative for historical recovery retries.

These are pure receipt contract tests, not SQLite or application integration.
In particular, recomputing a receipt's internal hashes cannot replace the
original external consent pin.
"""

from __future__ import annotations

from copy import deepcopy
from types import SimpleNamespace

import pytest

from beta_engine.domain.run_branch_archive import ArchiveError, digest, encode
from beta_engine.domain.run_restore_command_receipt import (
    PROFILE,
    STANDALONE_SAME_MATCH_PROFILE,
    NATIVE_VIEWER_PROFILE,
    REPLACE_MODE,
    RETURN_MODE,
    REVIEW_SCHEMA,
    checked_operation_receipt,
    command_request,
    operation_result,
    review_fingerprint,
    validate_operation_result,
    validate_review,
)

pytestmark = pytest.mark.pr_critical


def _review(profile=PROFILE):
    return {
        "schema_version": REVIEW_SCHEMA,
        "profile": profile,
        "run_id": "metadata-run",
        "preparation_fingerprint": "a" * 64,
        "archive_digest": "b" * 64,
        "backup_sha256": "c" * 64,
        "target_fingerprint": "d" * 64,
        "candidate_fingerprint": "e" * 64,
        "return_fingerprint": "f" * 64,
        "reviewed_at": "2026-12-12 10:00:00",
    }


def _request(review, mode):
    bindings = {"expected_preview_fingerprint": review_fingerprint(review)}
    command_id = "replace-1"
    if mode == REPLACE_MODE:
        bindings["reviewed_at"] = review["reviewed_at"]
    else:
        command_id = "return-1"
        bindings.update(
            replacement_command_id="replace-1",
            expected_current_fingerprint=review["candidate_fingerprint"],
        )
    return command_request(
        mode=mode,
        command_id=command_id,
        preparation_fingerprint=review["preparation_fingerprint"],
        explicit_confirmation=True,
        operator_label="receipt test",
        audit_reason="Return only the independently reviewed backup.",
        **bindings,
    )


def _receipt(review, request):
    result = operation_result(review, request)
    return SimpleNamespace(
        command_id=request["command_id"],
        request_fingerprint=digest(encode(request)),
        archive_digest=review["archive_digest"],
        preview_fingerprint=review_fingerprint(review),
        operator_label=request["operator_label"],
        audit_reason=request["audit_reason"],
        result_json=encode(result).decode("utf-8"),
    )


@pytest.mark.parametrize("profile", [PROFILE, STANDALONE_SAME_MATCH_PROFILE, NATIVE_VIEWER_PROFILE])
@pytest.mark.parametrize("mode", [REPLACE_MODE, RETURN_MODE])
def test_exact_historical_receipt_uses_its_original_review_and_audit(mode, profile):
    review = _review(profile)
    request = _request(review, mode)
    receipt = _receipt(review, request)
    before = vars(receipt).copy()

    assert checked_operation_receipt(receipt, request) == operation_result(review, request)
    assert vars(receipt) == before


def test_rehashed_return_destination_cannot_replace_the_external_consent_pin():
    review = _review()
    request = _request(review, RETURN_MODE)
    receipt = _receipt(review, request)
    original_request_fingerprint = receipt.request_fingerprint

    altered_review = deepcopy(review)
    altered_review["return_fingerprint"] = "1" * 64
    altered_result = operation_result(altered_review, request)
    # This is deliberately coherent internal evidence: status, before/after,
    # embedded review and its preview hash all agree with each other.
    assert validate_operation_result(altered_result) == altered_result
    receipt.result_json = encode(altered_result).decode("utf-8")
    receipt.preview_fingerprint = review_fingerprint(altered_review)
    assert receipt.request_fingerprint == original_request_fingerprint
    assert receipt.request_fingerprint == digest(encode(request))
    assert receipt.preview_fingerprint != request["expected_preview_fingerprint"]

    with pytest.raises(ArchiveError) as error:
        checked_operation_receipt(receipt, request)

    assert error.value.code == "invalid_restore_receipt"


def test_original_metadata_review_remains_byte_compatible():
    assert PROFILE == "metadata_existing_run_restore.v1"
    assert review_fingerprint(_review()) == "6228c84077a0903788a9c4fce5bef9f2ce3087f2a579ec005503c5a38a9aedf2"


@pytest.mark.parametrize("profile", [
    "standalone_same_match_existing_run_restore.v2",
    "full_run_restore.v1",
    None,
    [STANDALONE_SAME_MATCH_PROFILE],
])
def test_unknown_or_coerced_recovery_profiles_are_not_receipt_authority(profile):
    with pytest.raises(ArchiveError) as error:
        validate_review(_review(profile))

    assert error.value.code == "invalid_restore_receipt"


@pytest.mark.parametrize("mode", [REPLACE_MODE, RETURN_MODE])
def test_another_supported_profile_cannot_replace_the_original_consent(mode):
    review = _review()
    request = _request(review, mode)
    receipt = _receipt(review, request)
    other_review = _review(STANDALONE_SAME_MATCH_PROFILE)
    other_result = operation_result(other_review, request)
    assert validate_operation_result(other_result) == other_result
    receipt.result_json = encode(other_result).decode("utf-8")
    receipt.preview_fingerprint = review_fingerprint(other_review)
    assert receipt.preview_fingerprint != request["expected_preview_fingerprint"]

    with pytest.raises(ArchiveError) as error:
        checked_operation_receipt(receipt, request)

    assert error.value.code == "invalid_restore_receipt"
