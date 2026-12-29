"""Read-only scope checks for ATP reference Setup confirmation and Save recovery."""

import json

from sqlalchemy import select

from beta_engine.application.run_package_service import (
    RunPackageConflictError,
    _document_receipt_evidence,
    _load_receipt_result,
)
from beta_engine.domain.run_revisions import CLEAN_WORKING_DRAFT_STATUS, DIRTY_WORKING_DRAFT_STATUS
from beta_engine.domain.saved_run_package_component import RUN_PACKAGE_COMPONENT_KEY
from beta_engine.infrastructure.db.models import RunPackageApplicationReceiptModel


def _scope(draft, fingerprint):
    if draft.change_count != len(draft.changes):
        raise RunPackageConflictError("Working Draft change count is inconsistent")
    if draft.status == CLEAN_WORKING_DRAFT_STATUS and not draft.changes:
        return "clean"
    if draft.status != DIRTY_WORKING_DRAFT_STATUS or not draft.changes:
        raise RunPackageConflictError("Working Draft status is inconsistent")
    if any(not isinstance(c, dict) or c.get("kind") != RUN_PACKAGE_COMPONENT_KEY for c in draft.changes):
        return "other_component"
    if not fingerprint or draft.changes[-1].get("fingerprint") != fingerprint:
        raise RunPackageConflictError("Working Draft package state changed, refresh the review")
    return "package_changes"


def _draft(service, run_id, branch_id):
    draft = service.repository.get_branch_working_draft(branch_id=branch_id)
    if draft is None or (draft.run_id, draft.branch_id) != (run_id, branch_id):
        raise RunPackageConflictError("ATP Working Draft is missing or belongs to another Branch")
    return draft


def require_package_draft(service, run_id, branch_id, *, head, version, fingerprint):
    draft = _draft(service, run_id, branch_id)
    if draft.draft_version > version:
        # A retry after a lost response must still reach the service's immutable
        # command receipt. Its existing CAS rejects any new stale command.
        return
    if (draft.base_revision_id, draft.draft_version) != (head, version):
        raise RunPackageConflictError("Package preview is stale")
    if _scope(draft, fingerprint) == "other_component":
        raise RunPackageConflictError("Resolve the non-package Working Draft before confirming ATP references")


def atp_draft_status(service, preview):
    """Only recover a full, state-changing Setup from this exact Draft and Saved head."""
    run_id, branch_id = preview.run_id, preview.branch_id
    draft = _draft(service, run_id, branch_id)
    if (draft.base_revision_id, draft.draft_version) != (preview.saved_head_revision_id, preview.draft_version):
        raise RunPackageConflictError("ATP Working Draft changed, refresh the review")
    fingerprint = preview.current_state_fingerprint
    scope = _scope(draft, fingerprint)
    if scope != "package_changes":
        return scope

    # A previous Save can contain the very same ATP versions. The current
    # package list alone cannot identify the operator's pending change.
    model = RunPackageApplicationReceiptModel
    query = select(model).where(
        model.run_id == run_id, model.branch_id == branch_id, model.result_fingerprint == fingerprint,
    ).execution_options(yield_per=1)
    document = _document_receipt_evidence(preview.document)
    labels = sorted(f"{child.package_id}/{item.source_entity_id}"
                    for child in preview.document.leaf_documents() for item in child.entities)
    with service.repository._session_factory() as session:
        for receipt in session.scalars(query):
            body = json.loads(receipt.payload_json)
            if not isinstance(body, dict) or body.get("already_applied") is not False:
                continue
            previous = body.get("preview")
            if (not isinstance(previous, dict) or body.get("draft_version") != draft.draft_version
                    or previous.get("draft_version") != draft.draft_version - 1
                    or previous.get("saved_head_revision_id") != draft.base_revision_id
                    or (previous.get("run_id"), previous.get("branch_id")) != (run_id, branch_id)
                    or previous.get("current_state_fingerprint") == fingerprint
                    or body.get("state_fingerprint") != fingerprint
                    or body.get("document") != document or body.get("selected_entities") != labels):
                continue
            _load_receipt_result(receipt, run_id=run_id, branch_id=branch_id)
            return "setup_pending"
    return scope
