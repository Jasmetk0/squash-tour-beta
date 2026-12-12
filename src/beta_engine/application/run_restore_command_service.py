"""Explicit, archive-bound metadata Run replacement and selective return.

Production writes use one BEGIN IMMEDIATE transaction. A successful historical
receipt answers exact retry before live-state, lease or source-file checks.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
import time

from sqlalchemy import select, text
from sqlalchemy.exc import IntegrityError, OperationalError

from beta_engine.application.run_restore_command_bundle import verified_run_restore_bundle
from beta_engine.application.run_restore_command_review import (
    compile_run_restore_review, current_inventory,
)
from beta_engine.domain.run_branch_archive import decode, digest, encode, fail
from beta_engine.domain.run_restore_command_receipt import (
    REPLACE_MODE, RETURN_MODE, checked_operation_receipt, command_request,
    operation_result, require_hash, require_reviewed_at, review_fingerprint,
    validate_operation_result,
)
from beta_engine.infrastructure.db.models import FullSimulationExecutionLeaseModel
from beta_engine.infrastructure.db.run_branch_archive import RunBranchArchiveReceiptModel
from beta_engine.infrastructure.db.run_restore_replacement import (
    MetadataRestoreError, apply_metadata_replacement, return_metadata_projection,
    review_metadata_replacement, review_metadata_return,
)

_PRESERVED_AREAS = (
    "local_follow_and_notification_preferences", "append_only_saved_storage",
    "consumed_commands_and_identity_reservations", "other_runs",
)


def _request(mode, consent):
    try:
        return command_request(mode=mode, **consent)
    except TypeError as exc:
        fail("invalid_restore_request", f"Unknown or missing recovery request fields: {exc}")


def _prior(session, request):
    prior = session.get(RunBranchArchiveReceiptModel, request["command_id"])
    return None if prior is None else checked_operation_receipt(prior, request)


def _lease_blockers(session):
    blockers = []
    for lease in session.scalars(select(FullSimulationExecutionLeaseModel)):
        if type(lease.expires_at_unix) is not int or lease.expires_at_unix > int(time.time()):
            blockers.append({
                "code": "target_busy", "table": "full_simulation_execution_leases",
                "detail": "A Full Simulation invocation still holds the global writer lease.",
            })
    return blockers


def _raise_blocker(blockers):
    if blockers:
        item = blockers[0]
        fail(item["code"], item["detail"])


def _live_review(repository, session, compiled, check):
    scope = review_metadata_replacement(
        repository, session, compiled.replacement, check=check,
    )
    blockers = list(scope["blockers"])
    if (
        scope["target_fingerprint"] is not None
        and scope["target_fingerprint"] != compiled.review["target_fingerprint"]
    ):
        blockers.insert(0, {
            "code": "stale_restore_preview", "table": "runs",
            "detail": "The target changed after its verified backup; prepare and review it again.",
        })
    blockers.extend(_lease_blockers(session))
    return blockers


def _require_return_target(session, compiled, check):
    current = current_inventory(session, compiled.run_id, check=check)
    if not current.coverage_complete or current.fingerprint != compiled.review["candidate_fingerprint"]:
        fail("stale_restore_target", "The restored Run changed; a new preparation is required before return.")
    _raise_blocker(_lease_blockers(session))


def _replacement_receipt(session, request):
    row = session.get(RunBranchArchiveReceiptModel, request["replacement_command_id"])
    if row is None:
        fail("replacement_receipt_missing", "A committed replacement receipt is required.")
    result = validate_operation_result(decode(row.result_json))
    if result["mode"] != REPLACE_MODE:
        fail("invalid_restore_receipt", "Return must refer to a replacement command.")
    original = command_request(
        mode=REPLACE_MODE, command_id=row.command_id,
        preparation_fingerprint=request["preparation_fingerprint"],
        expected_preview_fingerprint=request["expected_preview_fingerprint"],
        reviewed_at=result["review"]["reviewed_at"], explicit_confirmation=True,
        operator_label=row.operator_label, audit_reason=row.audit_reason,
    )
    checked = checked_operation_receipt(row, original)
    if checked["after_fingerprint"] != request["expected_current_fingerprint"]:
        fail("stale_restore_target", "Return must confirm the recorded post-replacement state.")
    return checked


def _has_committed_return(session, replacement_command_id):
    # This is a global consumed-command journal. A new command cannot undo the
    # same replacement again, even if an unchanged archive has equal states.
    for row in session.scalars(select(RunBranchArchiveReceiptModel)):
        value = decode(row.result_json)
        if (
            type(value) is dict
            and value.get("mode") == RETURN_MODE
            and value.get("replacement_command_id") == replacement_command_id
        ):
            validate_operation_result(value)
            return True
    return False


def _require_not_returned(session, replacement_command_id):
    if _has_committed_return(session, replacement_command_id):
        fail("restore_already_returned", "This replacement already has a committed return command.")


def _write_receipt(session, compiled, request):
    result = operation_result(compiled.review, request)
    session.add(RunBranchArchiveReceiptModel(
        command_id=request["command_id"],
        request_fingerprint=digest(encode(request)),
        archive_digest=compiled.review["archive_digest"],
        preview_fingerprint=review_fingerprint(compiled.review),
        operator_label=request["operator_label"],
        audit_reason=request["audit_reason"],
        result_json=encode(result).decode("utf-8"),
    ))
    session.flush()  # Deliberately last: a receipt fault rolls back the full operation.
    return result


def _require_result(actual, expected):
    if not actual.coverage_complete or actual.fingerprint != expected:
        fail("restore_candidate_mismatch", "The live result differs from the independently reviewed state.")


def _storage_error(exc):
    if isinstance(exc, IntegrityError):
        fail("restore_identity_conflict", "A recovery identity is reserved or a database invariant rejected the operation.")
    message = str(exc.orig).lower()
    if "locked" in message or "busy" in message:
        fail("target_busy", "The target writer is busy; retry this exact recovery command.")
    if "full" in message:
        fail("insufficient_target_space", "SQLite could not finish recovery; retry the exact command to resolve its outcome.")
    raise exc


def _preview_result(compiled, blockers):
    return {
        **compiled.review,
        "preview_fingerprint": review_fingerprint(compiled.review),
        "can_replace": not blockers,
        "blockers": blockers,
        "preserved_areas": list(_PRESERVED_AREAS),
        "working_draft": "reset_to_clean_archive_heads",
        "same_run_comparison": compiled.same_run_comparison,
    }


def _return_review_request(preparation_fingerprint, expected_preview_fingerprint,
                           replacement_command_id, expected_current_fingerprint):
    require_hash(preparation_fingerprint, code="preparation_mismatch")
    require_hash(expected_preview_fingerprint)
    require_hash(expected_current_fingerprint)
    if (
        type(replacement_command_id) is not str
        or not replacement_command_id.strip() or len(replacement_command_id) > 128
    ):
        fail("invalid_command_id", "The committed replacement command ID is required.")
    return {
        "preparation_fingerprint": preparation_fingerprint,
        "expected_preview_fingerprint": expected_preview_fingerprint,
        "replacement_command_id": replacement_command_id,
        "expected_current_fingerprint": expected_current_fingerprint,
    }


def _return_preview(session, compiled, request, check):
    parent = _replacement_receipt(session, request)
    if parent["review"] != compiled.review:
        fail("invalid_restore_receipt", "The replacement differs from independently recovered evidence.")
    current = current_inventory(session, compiled.run_id, check=check)
    scope = review_metadata_return(session, compiled.projection, check=check)
    blockers = list(scope["blockers"])
    if (
        not current.coverage_complete
        or current.fingerprint != compiled.review["candidate_fingerprint"]
    ):
        blockers.insert(0, {
            "code": "stale_restore_target", "table": "runs",
            "detail": "The restored Run changed; a new preparation is required before return.",
        })
    if _has_committed_return(session, request["replacement_command_id"]):
        blockers.insert(0, {
            "code": "restore_already_returned", "table": "run_branch_archive_receipts",
            "detail": "This replacement already has a committed return command.",
        })
    blockers.extend(_lease_blockers(session))
    return {
        "schema_version": "run_existing_restore_return_preview.v1",
        "run_id": compiled.run_id,
        **request,
        "preview_fingerprint": review_fingerprint(compiled.review),
        "current_target_fingerprint": current.fingerprint,
        "can_return": not blockers,
        "blockers": blockers,
        "preserved_areas": list(_PRESERVED_AREAS),
        "working_draft": "restore_original_working_draft",
    }


@dataclass
class RunRestoreCommandService:
    repository: object

    def _prior_only(self, request):
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            return _prior(session, request)

    def find_result(self, *, mode, **consent):
        """Read an exact committed command before resolving any operation files."""
        return self._prior_only(_request(mode, consent))

    def preview_return(self, operation_directory: Path, *, preparation_fingerprint,
                       expected_preview_fingerprint, replacement_command_id,
                       expected_current_fingerprint, control=None):
        """Read original consent evidence and current return gates; never write."""
        request = _return_review_request(
            preparation_fingerprint, expected_preview_fingerprint,
            replacement_command_id, expected_current_fingerprint,
        )
        with self.repository._session_factory() as session:
            session.execute(text("BEGIN"))
            parent = _replacement_receipt(session, request)
        with verified_run_restore_bundle(
            operation_directory, preparation_fingerprint=preparation_fingerprint,
            control=control,
        ) as bundle:
            compiled = compile_run_restore_review(
                bundle, reviewed_at=parent["review"]["reviewed_at"],
            )
            if compiled.review != parent["review"]:
                fail("invalid_restore_receipt", "The parent review cannot be reproduced from its pinned backup.")
            with self.repository._session_factory() as session:
                session.execute(text("BEGIN"))
                return _return_preview(session, compiled, request, bundle.budget.check)

    def preview(self, operation_directory: Path, *, preparation_fingerprint,
                reviewed_at=None, control=None):
        require_hash(preparation_fingerprint, code="preparation_mismatch")
        stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S") if reviewed_at is None else reviewed_at
        require_reviewed_at(stamp)
        with verified_run_restore_bundle(
            operation_directory, preparation_fingerprint=preparation_fingerprint, control=control,
        ) as bundle:
            compiled = compile_run_restore_review(bundle, reviewed_at=stamp)
            with self.repository._session_factory() as session:
                session.execute(text("BEGIN"))
                blockers = _live_review(
                    self.repository, session, compiled, bundle.budget.check,
                )
            return _preview_result(compiled, blockers)

    def _confirmed_write(self, compiled, request, budget):
        with self.repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            prior = _prior(session, request)
            if prior is not None:
                return prior
            _raise_blocker(_live_review(self.repository, session, compiled, budget.check))
            actual = apply_metadata_replacement(
                self.repository, session, compiled.replacement, check=budget.check,
            )
            _require_result(actual, compiled.review["candidate_fingerprint"])
            result = _write_receipt(session, compiled, request)
            budget.check()
            return result

    def confirm(self, operation_directory: Path, *, control=None, **consent):
        """Consent includes preparation/preview pins, reviewed_at and audit fields."""
        request = _request(REPLACE_MODE, consent)
        try:
            prior = self._prior_only(request)
            if prior is not None:
                return prior
            with verified_run_restore_bundle(
                operation_directory, preparation_fingerprint=request["preparation_fingerprint"],
                control=control,
            ) as bundle:
                compiled = compile_run_restore_review(
                    bundle, reviewed_at=request["reviewed_at"],
                )
                if review_fingerprint(compiled.review) != request["expected_preview_fingerprint"]:
                    fail("stale_restore_preview", "The source or reviewed recovery plan differs from consent.")
                return self._confirmed_write(compiled, request, bundle.budget)
        except MetadataRestoreError as exc:
            fail(exc.code, str(exc))
        except (IntegrityError, OperationalError) as exc:
            _storage_error(exc)

    def _returned_write(self, compiled, request, budget):
        with self.repository._session_factory.begin() as session:
            session.execute(text("BEGIN IMMEDIATE"))
            prior = _prior(session, request)
            if prior is not None:
                return prior
            parent = _replacement_receipt(session, request)
            if parent["review"] != compiled.review:
                fail("invalid_restore_receipt", "The replacement differs from independently recovered evidence.")
            _require_not_returned(session, request["replacement_command_id"])
            _require_return_target(session, compiled, budget.check)
            actual = return_metadata_projection(
                self.repository, session, compiled.projection, check=budget.check,
            )
            _require_result(actual, compiled.review["return_fingerprint"])
            result = _write_receipt(session, compiled, request)
            budget.check()
            return result

    def return_to_backup(self, operation_directory: Path, *, control=None, **consent):
        """Return requires original preparation/preview pins and the reviewed current state."""
        request = _request(RETURN_MODE, consent)
        try:
            prior = self._prior_only(request)
            if prior is not None:
                return prior
            with self.repository._session_factory() as session:
                session.execute(text("BEGIN"))
                parent = _replacement_receipt(session, request)
            with verified_run_restore_bundle(
                operation_directory, preparation_fingerprint=request["preparation_fingerprint"],
                control=control,
            ) as bundle:
                compiled = compile_run_restore_review(
                    bundle, reviewed_at=parent["review"]["reviewed_at"],
                )
                if compiled.review != parent["review"]:
                    fail("invalid_restore_receipt", "The parent review cannot be reproduced from its pinned backup.")
                return self._returned_write(compiled, request, bundle.budget)
        except MetadataRestoreError as exc:
            fail(exc.code, str(exc))
        except (IntegrityError, OperationalError) as exc:
            _storage_error(exc)
