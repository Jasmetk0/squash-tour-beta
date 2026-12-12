"""Declared archive identities, without guessing references inside opaque payloads.

Only the listed audit schemas provide historical Draft references. Unknown
schemas fail closed. This inventory is not a native/component payload remapper.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

from beta_engine.domain.run_branch_archive import decode, fail

IDENTITY_KINDS = ("run", "branch", "revision", "audit", "checkpoint", "draft")


@dataclass(frozen=True)
class _AuditReferences:
    fields: frozenset[str]
    references: tuple[tuple[str, str], ...]
    nullable: frozenset[str] = frozenset()


_AUDIT_REFERENCES = {
    "saved_revision_created": _AuditReferences(
        frozenset({
            "base_saved_revision_id", "draft_id", "saved_draft_version",
            "previous_viewer_branch_id", "viewer_branch_id",
        }),
        (
            ("base_saved_revision_id", "revision"),
            ("draft_id", "draft"),
            ("previous_viewer_branch_id", "branch"),
            ("viewer_branch_id", "branch"),
        ),
    ),
    "branch_restored": _AuditReferences(
        frozenset({
            "checkpoint_id", "previous_saved_head_revision_id",
            "target_saved_revision_id", "previous_viewer_branch_id",
            "viewer_branch_id", "draft_id", "previous_draft_version",
            "draft_version", "explicit_confirmation",
        }),
        (
            ("checkpoint_id", "checkpoint"),
            ("previous_saved_head_revision_id", "revision"),
            ("target_saved_revision_id", "revision"),
            ("previous_viewer_branch_id", "branch"),
            ("viewer_branch_id", "branch"),
            ("draft_id", "draft"),
        ),
    ),
    "branch_fork_materialized_created": _AuditReferences(
        frozenset({
            "source_branch_id", "source_saved_revision_id",
            "saved_revision_content_hash", "working_draft_id",
            "viewer_branch_id", "command_id",
        }),
        (
            ("source_branch_id", "branch"),
            ("source_saved_revision_id", "revision"),
            ("working_draft_id", "draft"),
            ("viewer_branch_id", "branch"),
        ),
        frozenset({"viewer_branch_id"}),
    ),
}


def validate_identity_text(value, *, code="invalid_copy_reference"):
    if not isinstance(value, str):
        fail(code, "A copy identity reference must be a string")
    if len(value) > 128 or re.fullmatch(r"\S(?:.*\S)?", value) is None:
        fail(code, "A copy identity reference must be nonblank and at most 128 characters")
    return value


def _record_inventory(archive):
    return {
        "run": {archive.run.run_id},
        "branch": {row.branch_id for row in archive.branches},
        "revision": {row.revision_id for row in archive.revisions},
        "audit": {row.audit_event_id for row in archive.audits},
        "checkpoint": {row.checkpoint_id for row in archive.checkpoints},
        "draft": set(),
    }


def _include_reference(inventory, kind, value):
    identity = validate_identity_text(value)
    if kind == "draft":
        inventory[kind].add(identity)
    elif identity not in inventory[kind]:
        fail(
            "missing_copy_reference",
            f"Required {kind} reference {identity!r} is outside the archive inventory",
        )


def _include_audit_references(inventory, audit):
    schema = _AUDIT_REFERENCES.get(audit.event_kind)
    if schema is None:
        fail(
            "unsupported_copy_audit",
            f"Copy identity planning has no reference schema for {audit.event_kind!r}",
        )
    payload = decode(audit.payload_json)
    if not isinstance(payload, dict) or set(payload) != schema.fields:
        fail(
            "unsupported_copy_audit_fields",
            f"Copy identity planning requires the exact {audit.event_kind!r} audit fields",
        )
    for field, kind in schema.references:
        value = payload[field]
        if value is None and field in schema.nullable:
            continue
        _include_reference(inventory, kind, value)


def declared_archive_identities(archive):
    """Return all declared record identities and known historical Draft refs.

    Archive construction supplies the original hash/graph checks. Production
    replay and isolated installation remain the caller's separate validation.
    Component-specific embedded references and command IDs are not rewritten.
    """
    inventory = _record_inventory(archive)
    for checkpoint in archive.checkpoints:
        _include_reference(inventory, "draft", checkpoint.draft_id)
    for audit in archive.audits:
        _include_audit_references(inventory, audit)
    result = []
    for kind in IDENTITY_KINDS:
        result.extend((kind, identity) for identity in sorted(inventory[kind]))
    return tuple(result)
