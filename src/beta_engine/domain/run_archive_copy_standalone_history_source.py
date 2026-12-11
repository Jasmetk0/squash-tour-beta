"""Closed complete histories around one saved manual standalone match.

The v2 outer adapter keeps every ordinary Branch and every reachable Saved row.
Only the original empty creation root may be shared across owners. Viewer Saves
retain their own parent's content; exact empty Entry projections are the sole
presence-only variation allowed before any sporting content exists.
"""

from __future__ import annotations

from dataclasses import dataclass

from beta_engine.domain.run_archive_copy_metadata_source import (
    AUDIT_FIELDS, SOURCE_FIELDS, _audit_source as _viewer_audit_source,
    _branch_source, _current_run, _lineage_ids, _metadata_content,
    _payload_metadata, _viewer_summary, require,
)
from beta_engine.domain.run_archive_copy_references import validate_identity_text
from beta_engine.domain.run_archive_copy_standalone_records import SPORTING_KEYS
from beta_engine.domain.run_archive_copy_standalone_source import (
    STANDALONE_SAVED_KIND, _revision_source as _standalone_revision_source,
)
from beta_engine.domain.run_branch_archive import (
    Archive, FULL_RUN_SCOPE, decode, encode, pack,
)
from beta_engine.domain.run_revisions import (
    ARCHIVE_COPY_ORIGIN_REFERENCE,
    INITIAL_SAVED_REVISION_KIND,
    INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    SAVED_REVISION_AUDIT_EVENT_KIND,
    VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND,
)

SOURCE_SCHEMAS = {
    INITIAL_SAVED_REVISION_KIND: INITIAL_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    STANDALONE_SAVED_KIND: RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND: RUN_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
}


@dataclass(frozen=True)
class _History:
    branches: dict
    revisions: dict
    payloads: dict
    calendar: object


def _require(condition, message):
    require(condition, message, code="unsupported_standalone_copy_source")


def _only_revision(archive, kind):
    rows = [row for row in archive.revisions if row.kind == kind]
    _require(len(rows) == 1, f"Standalone history requires exactly one {kind} revision")
    return rows[0]


def _complete_source(archive):
    _require(archive.envelope.scope == FULL_RUN_SCOPE,
             "Standalone history copy requires the complete Saved Run")
    _require(not archive.checkpoints,
             "Standalone history copy does not support restore checkpoints")
    root = _only_revision(archive, INITIAL_SAVED_REVISION_KIND)
    _only_revision(archive, STANDALONE_SAVED_KIND)
    payload = decode(root.payload_json)
    _require(encode(payload["content"]) == encode({}),
             "Standalone history must begin with the original empty creation root")
    _require(payload["run"]["viewer_branch_id"] == root.branch_id,
             "The original empty Run must select its own creation Branch")
    return root


def _history(archive):
    branches = {row.branch_id: row for row in archive.branches}
    revisions = {row.revision_id: row for row in archive.revisions}
    payloads = {rid: decode(row.payload_json) for rid, row in revisions.items()}
    return _History(branches, revisions, payloads, _current_run(archive, payloads))


def _viewer_content(revision, history):
    content = history.payloads[revision.revision_id]["content"]
    parent = history.payloads[revision.parent_revision_id]["content"]
    if set(parent) & SPORTING_KEYS:
        _require(encode(content) == encode(parent),
                 "A Viewer Save must retain its complete sporting parent unchanged")
        return
    # A real Viewer Save captures the five authenticated empty Entry envelopes
    # even when its original empty parent omitted them. No sporting value or
    # unknown component may enter through this metadata-only exception.
    _metadata_content(parent)
    _metadata_content(content)


def _viewer_source(revision, history):
    payload = history.payloads[revision.revision_id]
    _payload_metadata(revision, payload, history.branches, history.calendar)
    summary = decode(revision.change_summary_json)
    _require(summary.get("kind") == revision.kind,
             "Viewer summary kind differs from its Saved record")
    _viewer_summary(revision, summary, history.payloads)
    change = summary["changes"][0]
    _require(change["previous_viewer_branch_id"] != change["viewer_branch_id"],
             "A real Viewer Save must change its own Saved Viewer selection")
    _viewer_content(revision, history)


def _match_parent(revision, history):
    parent = history.payloads.get(revision.parent_revision_id)
    _require(parent is not None, "A standalone match Save must have its Saved parent")
    _metadata_content(parent["content"])


def _revision_source(revision, history):
    _require(SOURCE_SCHEMAS.get(revision.kind) == revision.payload_schema_version,
             "Standalone history source revision schema or kind is unsupported")
    if revision.kind == VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND:
        _viewer_source(revision, history)
        return
    _standalone_revision_source(
        revision, history.payloads[revision.revision_id],
        history.branches, history.calendar,
    )
    if revision.kind == STANDALONE_SAVED_KIND:
        _match_parent(revision, history)


def _branch_history(branch, history, lineages, root_id):
    lineage = lineages[branch.branch_id]
    _require(lineage[-1] == root_id,
             "Every standalone history Branch must reach the same creation root")
    _require(all(history.revisions[rid].branch_id == branch.branch_id or rid == root_id
                 for rid in lineage),
             "Ordinary standalone Branches may share only the empty creation root")
    _branch_source(branch, history.branches, history.revisions, lineages)


def _branches_source(archive, history, root_id):
    lineages = {
        bid: _lineage_ids(branch, history.revisions)
        for bid, branch in history.branches.items()
    }
    for branch in archive.branches:
        _branch_history(branch, history, lineages, root_id)


def _audit_draft(data):
    version = data["saved_draft_version"]
    _require(type(version) is int and 0 <= version <= 2**63 - 1,
             "Standalone history audit has an invalid historical Draft version")
    validate_identity_text(data["draft_id"])


def _match_audit(audit, history):
    revision = history.revisions[audit.saved_revision_id]
    _require(audit.event_kind == SAVED_REVISION_AUDIT_EVENT_KIND,
             "Standalone match history requires its original Save audit")
    data = decode(audit.payload_json)
    _require(set(data) == AUDIT_FIELDS,
             "Standalone match audit has unsupported fields")
    _require(data["base_saved_revision_id"] == revision.parent_revision_id,
             "Standalone match audit differs from its actual Saved parent")
    viewer = history.payloads[revision.revision_id]["run"]["viewer_branch_id"]
    _require(data["viewer_branch_id"] == viewer,
             "Standalone match audit result differs from its Saved Viewer")
    # Component-only Save preserves the global current Viewer. That choice may
    # differ from both this Branch owner and its own parent's historical Viewer.
    _require(data["previous_viewer_branch_id"] == viewer,
             "Standalone component Save must preserve the current Viewer")


def _audits_source(archive, history, root_id):
    audited = {row.saved_revision_id for row in archive.audits}
    _require(audited == set(history.revisions) - {root_id},
             "Standalone history requires one audit for every noninitial Saved row")
    for audit in archive.audits:
        revision = history.revisions[audit.saved_revision_id]
        if revision.kind == STANDALONE_SAVED_KIND:
            _match_audit(audit, history)
        else:
            _viewer_audit_source(audit, history.revisions, history.payloads, history.branches)
        _audit_draft(decode(audit.payload_json))


def validate_standalone_history_copy_source(archive):
    """Validate all declared Branches, Saved history, audits and current activation."""
    root = _complete_source(archive)
    history = _history(archive)
    for revision in archive.revisions:
        _revision_source(revision, history)
    _branches_source(archive, history, root.revision_id)
    _audits_source(archive, history, root.revision_id)


def _revision_preflight(row):
    require(isinstance(row, dict),
            "Standalone history source revision must be an object",
            code="invalid_copy_origin")
    kind = row.get("kind")
    require(isinstance(kind, str) and kind in SOURCE_SCHEMAS,
            "Nested or unsupported source copy is not allowed",
            code="invalid_copy_origin")
    require(row.get("payload_schema_version") == SOURCE_SCHEMAS[kind],
            "Nested or unsupported source schema is not allowed",
            code="invalid_copy_origin")
    encoded = row.get("change_summary_json")
    require(isinstance(encoded, str),
            "Standalone history source summary must be encoded text",
            code="invalid_copy_origin")
    summary = decode(encoded)
    require(isinstance(summary, dict)
            and not {ARCHIVE_COPY_ORIGIN_REFERENCE, "origin_manifest"} & set(summary),
            "Nested copy origin is not allowed in a standalone history source",
            code="invalid_copy_origin")


def _source_snapshot_preflight(snapshot):
    require(isinstance(snapshot, dict) and set(snapshot) == SOURCE_FIELDS,
            "Standalone history origin canonical source fields are unsupported",
            code="invalid_copy_origin")
    require(snapshot["full_run"] is True,
            "Standalone history origin must retain a full source", code="invalid_copy_origin")
    rows = snapshot["revisions"]
    require(isinstance(rows, list),
            "Standalone history origin revisions must be a complete list",
            code="invalid_copy_origin")
    for row in rows:
        _revision_preflight(row)


def reconstruct_standalone_history_source(snapshot):
    """Reject nested origins before constructing and validating the full source."""
    _source_snapshot_preflight(snapshot)
    source = Archive(pack(**snapshot))
    validate_standalone_history_copy_source(source)
    return source
