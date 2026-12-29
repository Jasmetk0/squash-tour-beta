"""Read-only scope checks for ATP reference Setup confirmation and Save recovery."""

from collections import defaultdict
import json

from sqlalchemy import select

from beta_engine.application.run_package_service import (
    RunPackageConflictError,
    _document_receipt_evidence,
    _load_receipt_result,
)
from beta_engine.domain.run_revisions import (
    CLEAN_WORKING_DRAFT_STATUS, DIRTY_WORKING_DRAFT_STATUS, RUN_WORKING_DRAFT_SCHEMA_VERSION,
)
from beta_engine.domain.saved_run_package_component import RUN_PACKAGE_COMPONENT_KEY, load_saved_run_package_state
from beta_engine.infrastructure.db.models import RunPackageApplicationReceiptModel


def _scope(draft, fingerprint):
    if draft.change_count != len(draft.changes):
        raise RunPackageConflictError("Working Draft change count is inconsistent")
    if draft.status == CLEAN_WORKING_DRAFT_STATUS and not draft.changes:
        return "clean"
    if draft.status != DIRTY_WORKING_DRAFT_STATUS or not draft.changes:
        raise RunPackageConflictError("Working Draft status is inconsistent")
    if draft.draft_schema_version != RUN_WORKING_DRAFT_SCHEMA_VERSION or any(
        not isinstance(c, dict) or c.get("kind") != RUN_PACKAGE_COMPONENT_KEY for c in draft.changes
    ):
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


def _package_diff(saved, current):
    """A compact comparison to the immutable parent, including earlier changes to other packages."""
    def entities(state):
        return {(e.source_package_id, e.source_entity_id): e for e in state.entities} if state else {}

    def versions(state):
        return {(v.package_id, v.source_version): v for v in state.package_versions} if state else {}

    changed = defaultdict(lambda: {"added": 0, "updated": 0, "removed": 0, "versions": []})
    before, after = entities(saved), entities(current)
    for key in before.keys() | after.keys():
        if before.get(key) != after.get(key):
            kind = "added" if key not in before else "removed" if key not in after else "updated"
            changed[key[0]][kind] += 1
    before, after = versions(saved), versions(current)
    for key in sorted(before.keys() | after.keys()):
        if before.get(key) != after.get(key):
            changed[key[0]]["versions"].append(key[1])
    return [{"package_id": key, **changed[key]} for key in sorted(changed)]


def _matches(receipt, draft, fingerprint, document, labels):
    body = json.loads(receipt.payload_json)
    if not isinstance(body, dict) or body.get("already_applied") is not False:
        return False
    previous = body.get("preview")
    return (
        isinstance(previous, dict) and body.get("draft_version") == draft.draft_version
        and previous.get("draft_version") == draft.draft_version - 1
        and previous.get("saved_head_revision_id") == draft.base_revision_id
        and (previous.get("run_id"), previous.get("branch_id")) == (draft.run_id, draft.branch_id)
        and previous.get("current_state_fingerprint") != fingerprint
        and body.get("state_fingerprint") == fingerprint
        and body.get("document") == document and body.get("selected_entities") == labels
    )


def atp_draft_review(service, preview):
    """Only recover a full, state-changing Setup from this exact Draft and Saved head."""
    run_id, branch_id = preview.run_id, preview.branch_id
    draft = _draft(service, run_id, branch_id)
    if (draft.base_revision_id, draft.draft_version) != (preview.saved_head_revision_id, preview.draft_version):
        raise RunPackageConflictError("ATP Working Draft changed, refresh the review")
    fingerprint = preview.current_state_fingerprint
    scope = _scope(draft, fingerprint)
    if scope != "package_changes":
        return {"atp_draft_status": scope}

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
            if _matches(receipt, draft, fingerprint, document, labels):
                current, _ = _load_receipt_result(receipt, run_id=run_id, branch_id=branch_id)
                break
        else:
            return {"atp_draft_status": scope}
    parent = service.repository.get_branch_saved_revision(revision_id=draft.base_revision_id)
    if parent is None or parent.run_id != run_id or current is None:
        raise RunPackageConflictError("Missing ATP package state or Saved parent")
    # A fork can share a parent owned by the original Branch.
    saved = load_saved_run_package_state(parent.payload, run_id=run_id, branch_id=parent.branch_id)
    diff = _package_diff(saved, current)
    return {"atp_draft_status": "setup_pending" if diff else "no_net_change", "atp_package_diff": diff}
