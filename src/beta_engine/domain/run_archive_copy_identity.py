"""Immutable identity planning for a future independent archive copy.

This module does not rename historical snapshots, remap component payloads,
produce a derived archive or authorize installation. The requested display name
is planned context only. A copy needs an explicit new Saved boundary for its
current name and durable, exportable source provenance before any target write.
"""

from __future__ import annotations

from dataclasses import dataclass, field

from beta_engine.domain.run_archive_copy_references import (
    IDENTITY_KINDS,
    declared_archive_identities,
    validate_identity_text,
)
from beta_engine.domain.run_branch_archive import Archive, FULL_RUN_SCOPE, digest, encode, fail
from beta_engine.domain.run_containers import normalize_run_display_name

SCHEMA_VERSION = "run_archive_copy_identity_plan.v1"
STAGE = "identity_planning_only"


@dataclass(frozen=True)
class ArchiveCopyIdentity:
    kind: str
    source_id: str
    target_id: str

    def to_dict(self):
        return {
            "kind": self.kind,
            "source_id": self.source_id,
            "target_id": self.target_id,
        }


@dataclass(frozen=True)
class ArchiveCopyIdentityPlan:
    """Derived planning data; rebuild from source bytes at a command boundary."""

    source_raw: bytes = field(repr=False)
    archive_digest: str
    archive_size_bytes: int
    source_run_id: str
    source_format: str
    source_scope: str
    command_id: str
    target_display_name: str
    identities: tuple[ArchiveCopyIdentity, ...]

    def mapping_for(self, kind):
        if kind not in IDENTITY_KINDS:
            fail("unknown_copy_identity_kind", f"Unknown copy identity kind {kind!r}")
        return {
            entry.source_id: entry.target_id
            for entry in self.identities
            if entry.kind == kind
        }

    def target_id(self, kind, source_id):
        mapped = self.mapping_for(kind)
        if source_id not in mapped:
            fail(
                "missing_copy_identity",
                f"No planned target for {kind} identity {source_id!r}",
            )
        return mapped[source_id]

    @property
    def target_run_id(self):
        return self.target_id("run", self.source_run_id)

    def _fingerprint_payload(self):
        return {
            "schema_version": SCHEMA_VERSION,
            "stage": STAGE,
            "archive_digest": self.archive_digest,
            "archive_size_bytes": self.archive_size_bytes,
            "source_run_id": self.source_run_id,
            "source_format": self.source_format,
            "source_scope": self.source_scope,
            "command_id": self.command_id,
            "target_run_id": self.target_run_id,
            "target_display_name": self.target_display_name,
            "identities": [entry.to_dict() for entry in self.identities],
        }

    @property
    def fingerprint(self):
        return digest(encode(self._fingerprint_payload()))

    def to_dict(self):
        return {**self._fingerprint_payload(), "plan_fingerprint": self.fingerprint}


def _copy_name(value):
    try:
        normalized = normalize_run_display_name(value)
    except ValueError as exc:
        fail("invalid_copy_name", str(exc))
    if normalized != value:
        fail("invalid_copy_name", "The planned copy name must already be normalized")
    return normalized


def _identity_namespace(archive_digest, command_id):
    return digest(encode({
        "schema_version": SCHEMA_VERSION,
        "archive_digest": archive_digest,
        "command_id": command_id,
    }))


def _new_identity(namespace, kind, source_id):
    suffix = digest(encode({
        "namespace": namespace,
        "kind": kind,
        "source_id": source_id,
    }))
    return f"copy-{kind}-{suffix}"


def _checked_allocations(inventory, namespace):
    identities = tuple(
        ArchiveCopyIdentity(kind, source_id, _new_identity(namespace, kind, source_id))
        for kind, source_id in inventory
    )
    source_ids = {entry.source_id for entry in identities}
    target_ids = {entry.target_id for entry in identities}
    if len(target_ids) != len(identities):
        fail("copy_identity_collision", "Copy identities collide with one another")
    if source_ids & target_ids:
        fail("copy_identity_collision", "A planned target reuses an archived identity")
    for identity in target_ids:
        validate_identity_text(identity, code="invalid_copy_identity")
    return identities


def plan_archive_copy_identities(raw: bytes, *, command_id: str, target_display_name: str):
    """Plan a complete declared namespace; source bytes remain the sole source.

    A caller must separately validate production replay and target collisions.
    No returned fingerprint or map permits a target write. Unknown audit reference
    schemas fail closed, even though no embedded component is remapped here.
    """
    if not isinstance(raw, bytes):
        fail("invalid_copy_source", "Copy planning requires immutable archive bytes")
    command_id = validate_identity_text(command_id, code="invalid_copy_command")
    target_display_name = _copy_name(target_display_name)
    archive = Archive(raw)
    if archive.envelope.scope != FULL_RUN_SCOPE:
        fail("unsupported_copy_scope", "Identity planning currently requires a full Saved Run archive")
    inventory = declared_archive_identities(archive)
    namespace = _identity_namespace(archive.raw_digest, command_id)
    return ArchiveCopyIdentityPlan(
        source_raw=raw,
        archive_digest=archive.raw_digest,
        archive_size_bytes=archive.size,
        source_run_id=archive.run.run_id,
        source_format=archive.envelope.format,
        source_scope=archive.envelope.scope,
        command_id=command_id,
        target_display_name=target_display_name,
        identities=_checked_allocations(inventory, namespace),
    )
