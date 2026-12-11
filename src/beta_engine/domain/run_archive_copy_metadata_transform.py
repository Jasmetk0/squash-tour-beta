"""Deterministic typed metadata transforms shared by construction and proof."""

from __future__ import annotations

from copy import deepcopy
from dataclasses import dataclass

from beta_engine.domain.run_archive_copy_identity import ArchiveCopyIdentityPlan
from beta_engine.domain.run_branch_archive import Archive, decode, encode
from beta_engine.domain.run_revisions import (
    ARCHIVE_COPY_AUDIT_EVENT_KIND,
    ARCHIVE_COPY_ORIGIN_REFERENCE,
    ARCHIVE_COPY_SAVED_REVISION_KIND,
    ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND,
    saved_revision_content_hash,
)

REVISION_FIELDS = (
    "revision_id", "run_id", "branch_id", "sequence", "parent_revision_id",
    "kind", "payload_schema_version",
)
REVISION_RECORD_FIELDS = (
    *REVISION_FIELDS, "content_hash_algorithm", "content_hash", "created_at",
)
AUDIT_RECORD_FIELDS = (
    "audit_event_id", "run_id", "branch_id", "saved_revision_id", "event_kind", "created_at",
)
BRANCH_PAYLOAD_FIELDS = (
    "branch_id", "display_name", "status",
    "forked_from_branch_id", "forked_from_saved_revision_id",
)
AUDIT_REFERENCES = (
    ("base_saved_revision_id", "revision"),
    ("draft_id", "draft"),
    ("previous_viewer_branch_id", "branch"),
    ("viewer_branch_id", "branch"),
)


def field_value(row, key):
    value = row[key] if isinstance(row, dict) else getattr(row, key)
    if key == "created_at" and hasattr(value, "isoformat"):
        return value.isoformat()
    return value


def json_value(row, encoded_key, decoded_key):
    if isinstance(row, dict):
        return decode(row[encoded_key]) if encoded_key in row else row[decoded_key]
    if hasattr(row, encoded_key):
        return decode(getattr(row, encoded_key))
    return getattr(row, decoded_key)


def revision_record(row):
    return {
        **{key: field_value(row, key) for key in REVISION_RECORD_FIELDS},
        "payload": json_value(row, "payload_json", "payload"),
        "change_summary": json_value(row, "change_summary_json", "change_summary"),
    }


def audit_record(row):
    return {
        **{key: field_value(row, key) for key in AUDIT_RECORD_FIELDS},
        "payload": json_value(row, "payload_json", "payload"),
    }


def saved_row(values, payload, summary, created_at):
    return {
        **values,
        "content_hash_algorithm": "sha256",
        "content_hash": saved_revision_content_hash(
            **values, payload=payload, change_summary=summary,
        ),
        "payload_json": encode(payload).decode(),
        "change_summary_json": encode(summary).decode(),
        "created_at": created_at,
    }


def _mapped(plan, kind, value):
    return None if value is None else plan.target_id(kind, value)


def _mapped_branch(data, plan):
    result = dict(data)
    for field, kind in (
        ("branch_id", "branch"), ("forked_from_branch_id", "branch"),
        ("forked_from_saved_revision_id", "revision"), ("saved_head_revision_id", "revision"),
    ):
        if field in result:
            result[field] = _mapped(plan, kind, result[field])
    return result


def _mapped_payload(payload, plan):
    result = deepcopy(payload)
    result["run"]["run_id"] = plan.target_run_id
    result["run"]["viewer_branch_id"] = plan.target_id("branch", result["run"]["viewer_branch_id"])
    result["branch"] = _mapped_branch(result["branch"], plan)
    return result


def _mapped_summary(revision, plan, origin_id):
    summary = decode(revision.change_summary_json)
    if revision.kind == VIEWER_BRANCH_SELECTION_SAVED_REVISION_KIND:
        change = summary["changes"][0]
        for field in ("previous_viewer_branch_id", "viewer_branch_id"):
            change[field] = plan.target_id("branch", change[field])
    # Original human-readable prose stays historical; only typed refs are mapped.
    summary[ARCHIVE_COPY_ORIGIN_REFERENCE] = origin_id
    return summary


def mapped_revision(revision, plan, origin_id):
    values = {key: getattr(revision, key) for key in REVISION_FIELDS}
    for field, kind in (
        ("revision_id", "revision"), ("run_id", "run"), ("branch_id", "branch"),
        ("parent_revision_id", "revision"),
    ):
        values[field] = _mapped(plan, kind, values[field])
    values["payload_schema_version"] = ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION
    return saved_row(
        values,
        _mapped_payload(decode(revision.payload_json), plan),
        _mapped_summary(revision, plan, origin_id),
        revision.created_at,
    )


def mapped_audit(audit, plan):
    result = audit.model_dump()
    for field, kind in (
        ("audit_event_id", "audit"), ("run_id", "run"),
        ("branch_id", "branch"), ("saved_revision_id", "revision"),
    ):
        result[field] = plan.target_id(kind, result[field])
    payload = decode(audit.payload_json)
    for field, kind in AUDIT_REFERENCES:
        payload[field] = plan.target_id(kind, payload[field])
    result["payload_json"] = encode(payload).decode()
    return result


def copy_boundary(source, plan, manifest):
    revisions = {row.revision_id: row for row in source.revisions}
    branch = next(row for row in source.branches if row.branch_id == source.run.viewer_branch_id)
    parent = revisions[branch.saved_head_revision_id]
    activation = revisions[source.run.activation_revision_id]
    payload = {
        "run": deepcopy(decode(activation.payload_json)["run"]),
        "branch": {key: getattr(branch, key) for key in BRANCH_PAYLOAD_FIELDS},
        "content": deepcopy(decode(parent.payload_json)["content"]),
    }
    payload = _mapped_payload(payload, plan)
    payload["run"]["display_name"] = plan.target_display_name
    summary = {
        "kind": ARCHIVE_COPY_SAVED_REVISION_KIND,
        "summary": "Created independent archive copy",
        ARCHIVE_COPY_ORIGIN_REFERENCE: manifest["copy_revision_id"],
        "origin_manifest": manifest,
    }
    return saved_row(
        {
            "revision_id": manifest["copy_revision_id"],
            "run_id": plan.target_run_id,
            "branch_id": plan.target_id("branch", branch.branch_id),
            "sequence": parent.sequence + 1,
            "parent_revision_id": plan.target_id("revision", parent.revision_id),
            "kind": ARCHIVE_COPY_SAVED_REVISION_KIND,
            "payload_schema_version": ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
        },
        payload, summary, manifest["copy_created_at"],
    )


def copy_boundary_audit(manifest, boundary, manifest_digest):
    payload = {
        "origin_manifest_digest": manifest_digest,
        "source_canonical_digest": manifest["source_canonical_digest"],
        "source_run_id": manifest["source"]["run"]["run_id"],
        "copy_revision_id": boundary["revision_id"],
        "copy_parent_revision_id": boundary["parent_revision_id"],
        "plan_fingerprint": manifest["input_claim"]["plan_fingerprint"],
    }
    return {
        "audit_event_id": manifest["copy_audit_id"],
        "run_id": boundary["run_id"],
        "branch_id": boundary["branch_id"],
        "saved_revision_id": boundary["revision_id"],
        "event_kind": ARCHIVE_COPY_AUDIT_EVENT_KIND,
        "payload_json": encode(payload).decode(),
        "created_at": manifest["copy_created_at"],
    }


@dataclass(frozen=True)
class CopySnapshotBasis:
    """The authenticated source, identity plan and sealed origin used together."""

    source: Archive
    plan: ArchiveCopyIdentityPlan
    manifest: dict
    manifest_digest: str


def copied_snapshot(source, plan, manifest, manifest_digest):
    """Preserve the metadata v1 entry point and its original derivation."""
    basis = CopySnapshotBasis(source, plan, manifest, manifest_digest)
    return copy_snapshot_with_history(basis)


def copy_snapshot_with_history(
    basis, *, revision_mapper=mapped_revision, boundary_factory=copy_boundary,
):
    source, plan = basis.source, basis.plan
    manifest, manifest_digest = basis.manifest, basis.manifest_digest
    boundary = boundary_factory(source, plan, manifest)
    branches = [_mapped_branch(row.model_dump(), plan) for row in source.branches]
    viewer = next(row for row in branches if row["branch_id"] == boundary["branch_id"])
    viewer["saved_head_revision_id"] = boundary["revision_id"]
    selected_id = plan.target_id("branch", source.envelope.selected_branch_id)
    selected = next(row for row in branches if row["branch_id"] == selected_id)
    run = source.run.model_dump()
    run.update(
        run_id=plan.target_run_id, display_name=plan.target_display_name,
        viewer_branch_id=boundary["branch_id"], activation_revision_id=boundary["revision_id"],
    )
    revisions = [revision_mapper(row, plan, boundary["revision_id"]) for row in source.revisions]
    audits = [mapped_audit(row, plan) for row in source.audits]
    revisions.append(boundary)
    audits.append(copy_boundary_audit(manifest, boundary, manifest_digest))
    return {
        "run": run,
        "branches": sorted(branches, key=lambda row: row["branch_id"]),
        "revisions": sorted(revisions, key=lambda row: (row["sequence"], row["revision_id"])),
        "audits": sorted(audits, key=lambda row: row["audit_event_id"]),
        "checkpoints": [],
        "allocator": source.allocator,
        "selected_branch_id": selected_id,
        "selected_head_revision_id": selected["saved_head_revision_id"],
        "omitted_branch_ids": [],
        "full_run": True,
    }
