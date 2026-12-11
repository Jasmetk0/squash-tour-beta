"""Closed source contract for one saved, genuinely simulated manual match.

The version supports the complete initial-root -> authoritative Save history
on one ordinary Branch. It never trims a broader valid archive to this shape.
Metadata-only copies retain their independently versioned source validator.
"""

from __future__ import annotations

from beta_engine.domain.run_archive_copy_metadata_source import (
    AUDIT_FIELDS, SOURCE_FIELDS, _branch_source, _current_run, _initial_summary,
    _metadata_content, _payload_metadata, require,
)
from beta_engine.domain.run_archive_copy_references import validate_identity_text
from beta_engine.domain.run_archive_copy_standalone_content import (
    validate_standalone_copy_content,
)
from beta_engine.domain.run_branch_archive import (
    Archive, FULL_RUN_SCOPE, decode, pack,
)
from beta_engine.domain.run_revisions import (
    ARCHIVE_COPY_ORIGIN_REFERENCE,
    INITIAL_SAVED_REVISION_KIND,
    INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    SAVED_REVISION_AUDIT_EVENT_KIND,
)

STANDALONE_SAVED_KIND = "authoritative_simulation"
SOURCE_SCHEMAS = {
    INITIAL_SAVED_REVISION_KIND: INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    STANDALONE_SAVED_KIND: RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
}


def _require(condition, message):
    require(condition, message, code="unsupported_standalone_copy_source")


def _source_history(archive):
    _require(archive.envelope.scope == FULL_RUN_SCOPE,
             "Standalone copy requires a complete Saved Run archive")
    _require(not archive.checkpoints,
             "Standalone copy does not support restore checkpoints")
    _require(len(archive.branches) == 1 and len(archive.revisions) == 2,
             "Standalone copy supports one Branch with its initial and match Save")
    branch = archive.branches[0]
    _require(branch.forked_from_branch_id is None
             and branch.forked_from_saved_revision_id is None,
             "Standalone copy does not support forked source Branches")
    root, played = sorted(archive.revisions, key=lambda row: row.sequence)
    _require((root.kind, played.kind)
             == (INITIAL_SAVED_REVISION_KIND, STANDALONE_SAVED_KIND),
             "Standalone copy requires the original creation and simulation history")
    _require((root.sequence, played.sequence, played.parent_revision_id)
             == (1, 2, root.revision_id),
             "Standalone copy history is not the complete initial-to-match lineage")
    _require(root.parent_revision_id is None,
             "Standalone copy initial revision must have no parent")
    _require((branch.saved_head_revision_id, archive.run.activation_revision_id)
             == (played.revision_id, played.revision_id),
             "Standalone copy must activate its actual saved match")
    return branch, root, played


def _revision_source(revision, payload, branches, calendar):
    _require(SOURCE_SCHEMAS.get(revision.kind) == revision.payload_schema_version,
             "Standalone copy source schema is unsupported")
    _payload_metadata(revision, payload, branches, calendar)
    summary = decode(revision.change_summary_json)
    _require(isinstance(summary, dict) and summary.get("kind") == revision.kind,
             "Standalone copy summary kind differs from its Saved record")
    if revision.kind == INITIAL_SAVED_REVISION_KIND:
        _metadata_content(payload["content"])
        _initial_summary(revision, summary)
        return
    _require(set(summary) == {"kind", "summary", "simulation_fingerprint"}
             and isinstance(summary["summary"], str),
             "Standalone copy has no reference schema for this simulation summary")
    component = payload["content"].get("simulation_slot_match_state")
    _require(isinstance(component, dict),
             "Standalone copy match Save is missing its simulation component")
    _require(summary["simulation_fingerprint"] == component.get("fingerprint"),
             "Standalone copy summary does not identify its actual simulation")
    validate_standalone_copy_content(
        payload, run_id=revision.run_id, branch_id=revision.branch_id,
    )


def _saved_audit(archive, branch, root, played):
    _require(len(archive.audits) == 1,
             "Standalone copy requires its original single Save audit")
    audit = archive.audits[0]
    _require((audit.saved_revision_id, audit.event_kind)
             == (played.revision_id, SAVED_REVISION_AUDIT_EVENT_KIND),
             "Standalone copy audit does not belong to its actual match Save")
    data = decode(audit.payload_json)
    _require(isinstance(data, dict) and set(data) == AUDIT_FIELDS,
             "Standalone copy requires the original explicit Save audit fields")
    _require(data["base_saved_revision_id"] == root.revision_id,
             "Standalone copy audit differs from its Saved base")
    _require((data["previous_viewer_branch_id"], data["viewer_branch_id"])
             == (branch.branch_id, branch.branch_id),
             "Standalone copy audit has an unsupported Viewer transition")
    version = data["saved_draft_version"]
    _require(type(version) is int and 0 <= version <= 2**63 - 1,
             "Standalone copy audit has an invalid historical Draft version")
    validate_identity_text(data["draft_id"])


def validate_standalone_copy_source(archive):
    """Validate a whole supported source, including its historical metadata."""
    branch, root, played = _source_history(archive)
    branches = {branch.branch_id: branch}
    revisions = {row.revision_id: row for row in archive.revisions}
    payloads = {rid: decode(row.payload_json) for rid, row in revisions.items()}
    calendar = _current_run(archive, payloads)
    for revision in archive.revisions:
        _revision_source(revision, payloads[revision.revision_id], branches, calendar)
    _branch_source(
        branch, branches, revisions,
        {branch.branch_id: [played.revision_id, root.revision_id]},
    )
    _saved_audit(archive, branch, root, played)


def _source_snapshot_preflight(snapshot):
    require(isinstance(snapshot, dict) and set(snapshot) == SOURCE_FIELDS,
            "Standalone origin canonical source fields are unsupported",
            code="invalid_copy_origin")
    require(snapshot["full_run"] is True,
            "Standalone origin must retain a full source", code="invalid_copy_origin")
    rows = snapshot["revisions"]
    require(isinstance(rows, list) and len(rows) == 2,
            "Standalone origin requires the complete two-revision source",
            code="invalid_copy_origin")
    for row in rows:
        require(isinstance(row, dict),
                "Standalone origin source revision must be an object",
                code="invalid_copy_origin")
        kind = row.get("kind")
        require(isinstance(kind, str) and kind in SOURCE_SCHEMAS
                and row.get("payload_schema_version") == SOURCE_SCHEMAS[kind],
                "Nested or unsupported source copy is not allowed",
                code="invalid_copy_origin")
        encoded = row.get("change_summary_json")
        require(isinstance(encoded, str),
                "Standalone origin source summary must be encoded text",
                code="invalid_copy_origin")
        summary = decode(encoded)
        require(isinstance(summary, dict)
                and not {ARCHIVE_COPY_ORIGIN_REFERENCE, "origin_manifest"} & set(summary),
                "Nested copy origin is not allowed in a standalone source",
                code="invalid_copy_origin")


def reconstruct_standalone_source(snapshot):
    """Reject nested origins before constructing any Archive recursively."""
    _source_snapshot_preflight(snapshot)
    source = Archive(pack(**snapshot))
    validate_standalone_copy_source(source)
    return source
