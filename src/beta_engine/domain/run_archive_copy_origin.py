"""Verify durable metadata-copy origin against actual immutable records.

The manifest seals a reconstructable canonical source, not a purported copy of
the original upload bytes. Its input digest is explicitly a recorded claim.
This module checks consistency and SHA-256 integrity, not an author's signature.
No verifier calls a repository or recursively reads the origin witness.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime

from beta_engine.domain.run_archive_copy_derivation import CopyOriginDerivations

from beta_engine.domain.run_archive_copy_identity import (
    ArchiveCopyIdentityPlan, _checked_allocations, _copy_name, _identity_namespace,
)
from beta_engine.domain.run_archive_copy_metadata_source import (
    SOURCE_SCHEMAS, reconstruct_source, require, source_snapshot,
)
from beta_engine.domain.run_archive_copy_metadata_transform import (
    audit_record, copied_snapshot, field_value, json_value, revision_record,
)
from beta_engine.domain.run_archive_copy_references import (
    declared_archive_identities, validate_identity_text,
)
from beta_engine.domain.run_branch_archive import MAX_ARCHIVE_BYTES, digest, encode, pack
from beta_engine.domain.run_revisions import (
    ARCHIVE_COPY_AUDIT_EVENT_KIND,
    ARCHIVE_COPY_ORIGIN_REFERENCE,
    ARCHIVE_COPY_SAVED_REVISION_KIND,
    ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
)

ORIGIN_SCHEMA = "run_archive_copy_origin.v1"
ADAPTER_VERSION = "metadata_only_archive_copy.v1"
STANDALONE_ADAPTER_VERSION = "standalone_match_archive_copy.v1"
STANDALONE_HISTORY_ADAPTER_VERSION = "standalone_match_archive_copy.v2"
SUPPORTED_ADAPTER_VERSIONS = frozenset({
    ADAPTER_VERSION, STANDALONE_ADAPTER_VERSION, STANDALONE_HISTORY_ADAPTER_VERSION,
})
MANIFEST_FIELDS = frozenset({
    "schema_version", "adapter_version", "source", "source_canonical_digest",
    "input_claim", "identities", "target_display_name",
    "copy_revision_id", "copy_audit_id", "copy_created_at",
})
CLAIM_FIELDS = frozenset({
    "archive_digest", "archive_size_bytes", "command_id", "plan_fingerprint",
})
BOUNDARY_SUMMARY_FIELDS = frozenset({
    "kind", "summary", ARCHIVE_COPY_ORIGIN_REFERENCE, "origin_manifest",
})


def _origin_require(condition, message):
    require(condition, message, code="invalid_copy_origin")


def _known_adapter(value):
    return isinstance(value, str) and value in SUPPORTED_ADAPTER_VERSIONS


def _digest_text(value):
    return isinstance(value, str) and len(value) == 64 and all(
        char in "0123456789abcdef" for char in value
    )


def validate_copy_created_at(value):
    _origin_require(isinstance(value, str) and 19 <= len(value) <= 32,
                    "Copy creation requires an explicit timestamp")
    try:
        datetime.fromisoformat(value)
    except ValueError:
        _origin_require(False, "Copy creation timestamp is invalid")
    return value


def copy_boundary_ids(plan, *, adapter_version=ADAPTER_VERSION):
    def identity(kind):
        suffix = digest(encode({
            "adapter_version": adapter_version,
            "plan_fingerprint": plan.fingerprint,
            "kind": kind,
        }))
        return f"archive-copy-{kind}-{suffix}"

    revision_id, audit_id = identity("revision"), identity("audit")
    allocated = {entry.target_id for entry in plan.identities}
    original = {entry.source_id for entry in plan.identities}
    _origin_require(
        revision_id != audit_id and not {revision_id, audit_id} & (allocated | original),
        "The copy boundary collides with an original or planned identity",
    )
    return revision_id, audit_id


def make_origin_manifest(source, plan, *, created_at, adapter_version=ADAPTER_VERSION):
    _origin_require(_known_adapter(adapter_version),
                    "Copy origin adapter is unsupported")
    snapshot = source_snapshot(source)
    revision_id, audit_id = copy_boundary_ids(plan, adapter_version=adapter_version)
    return {
        "schema_version": ORIGIN_SCHEMA,
        "adapter_version": adapter_version,
        "source": snapshot,
        "source_canonical_digest": digest(pack(**snapshot)),
        "input_claim": {
            "archive_digest": plan.archive_digest,
            "archive_size_bytes": plan.archive_size_bytes,
            "command_id": plan.command_id,
            "plan_fingerprint": plan.fingerprint,
        },
        "identities": [entry.to_dict() for entry in plan.identities],
        "target_display_name": plan.target_display_name,
        "copy_revision_id": revision_id,
        "copy_audit_id": audit_id,
        "copy_created_at": validate_copy_created_at(created_at),
    }


def copy_origin_revision_id(revision):
    """Read the hash-covered reference from ORM/spec/dict or decoded records."""
    summary = json_value(revision, "change_summary_json", "change_summary")
    _origin_require(isinstance(summary, dict), "Saved summary is not an object")
    schema = field_value(revision, "payload_schema_version")
    kind = field_value(revision, "kind")
    tagged = (
        schema == ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION
        or kind == ARCHIVE_COPY_SAVED_REVISION_KIND
        or ARCHIVE_COPY_ORIGIN_REFERENCE in summary
    )
    if not tagged:
        return None
    _origin_require(schema == ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
                    "Copy provenance cannot be downgraded to an ordinary Saved schema")
    _origin_require(kind in {*SOURCE_SCHEMAS, "authoritative_simulation", ARCHIVE_COPY_SAVED_REVISION_KIND},
                    "Copy Saved kind is unsupported")
    origin_id = validate_identity_text(
        summary.get(ARCHIVE_COPY_ORIGIN_REFERENCE), code="invalid_copy_origin",
    )
    if kind == ARCHIVE_COPY_SAVED_REVISION_KIND:
        _origin_require(origin_id == field_value(revision, "revision_id"),
                        "Copy boundary must reference its own origin")
        _origin_require(set(summary) == BOUNDARY_SUMMARY_FIELDS,
                        "Copy boundary summary fields are unsupported")
    else:
        _origin_require("origin_manifest" not in summary,
                        "Only the explicit copy boundary may carry an origin manifest")
    return origin_id


def _read_manifest(boundary):
    _origin_require(field_value(boundary, "kind") == ARCHIVE_COPY_SAVED_REVISION_KIND,
                    "Copy origin witness is not a copy boundary")
    copy_origin_revision_id(boundary)
    manifest = json_value(boundary, "change_summary_json", "change_summary")["origin_manifest"]
    _origin_require(isinstance(manifest, dict) and set(manifest) == MANIFEST_FIELDS,
                    "Copy origin manifest fields are unsupported")
    _origin_require(
        manifest["schema_version"] == ORIGIN_SCHEMA
        and _known_adapter(manifest["adapter_version"]),
        "Copy origin proof version is unsupported",
    )
    validate_copy_created_at(manifest["copy_created_at"])
    return manifest


def _claim(manifest):
    claim = manifest["input_claim"]
    _origin_require(isinstance(claim, dict) and set(claim) == CLAIM_FIELDS,
                    "Copy input claim fields are unsupported")
    _origin_require(_digest_text(claim["archive_digest"])
                    and _digest_text(claim["plan_fingerprint"]),
                    "Copy input claim has an invalid digest")
    _origin_require(type(claim["archive_size_bytes"]) is int
                    and 1 <= claim["archive_size_bytes"] <= MAX_ARCHIVE_BYTES,
                    "Copy input claim has an invalid byte count")
    validate_identity_text(claim["command_id"], code="invalid_copy_origin")
    return claim


def _reconstructed_plan(source, manifest):
    claim = _claim(manifest)
    identities = _checked_allocations(
        declared_archive_identities(source),
        _identity_namespace(claim["archive_digest"], claim["command_id"]),
    )
    _origin_require(manifest["identities"] == [entry.to_dict() for entry in identities],
                    "Copy identity map differs from its declared input plan")
    plan = ArchiveCopyIdentityPlan(
        source_raw=b"",  # No raw upload is reconstructed or asserted by this proof.
        archive_digest=claim["archive_digest"],
        archive_size_bytes=claim["archive_size_bytes"],
        source_run_id=source.run.run_id,
        source_format=source.envelope.format,
        source_scope=source.envelope.scope,
        command_id=claim["command_id"],
        target_display_name=_copy_name(manifest["target_display_name"]),
        identities=identities,
    )
    _origin_require(plan.fingerprint == claim["plan_fingerprint"],
                    "Copy plan fingerprint does not match the recorded input claim")
    _origin_require(
        copy_boundary_ids(plan, adapter_version=manifest["adapter_version"])
        == (manifest["copy_revision_id"], manifest["copy_audit_id"]),
        "Copy boundary identities differ from the deterministic plan",
    )
    return plan


def _source_and_copy_adapter(manifest):
    if manifest["adapter_version"] == ADAPTER_VERSION:
        return reconstruct_source(manifest["source"]), copied_snapshot
    if manifest["adapter_version"] == STANDALONE_ADAPTER_VERSION:
        from beta_engine.domain.run_archive_copy_standalone import copied_standalone_snapshot
        from beta_engine.domain.run_archive_copy_standalone_source import reconstruct_standalone_source

        return reconstruct_standalone_source(manifest["source"]), copied_standalone_snapshot
    # Both published v1 derivations remain exact. A v2 source is reconstructed
    # only through its own closed history validator.
    from beta_engine.domain.run_archive_copy_standalone_history import (
        copied_standalone_history_snapshot,
    )
    from beta_engine.domain.run_archive_copy_standalone_history_source import (
        reconstruct_standalone_history_source,
    )

    return reconstruct_standalone_history_source(manifest["source"]), copied_standalone_history_snapshot


def _derive_expected_copy(boundary):
    manifest = _read_manifest(boundary)
    source, copy_snapshot = _source_and_copy_adapter(manifest)
    _origin_require(
        digest(pack(**manifest["source"])) == manifest["source_canonical_digest"],
        "Canonical source digest does not match its reconstructable evidence",
    )
    plan = _reconstructed_plan(source, manifest)
    expected = copy_snapshot(source, plan, manifest, digest(encode(manifest)))
    expected_boundary = next(
        row for row in expected["revisions"] if row["revision_id"] == manifest["copy_revision_id"]
    )
    _origin_require(encode(revision_record(boundary)) == encode(revision_record(expected_boundary)),
                    "Actual copy boundary differs from its sealed origin")
    return expected


def _expected_copy(boundary, derivations=None):
    if derivations is None:
        return _derive_expected_copy(boundary)
    # Include every field used by the pure derivation, including the complete
    # manifest, original serialized source fields and unhashed boundary time.
    signature = digest(encode(revision_record(boundary)))
    expected = derivations.get(signature)
    if expected is None:
        expected = _derive_expected_copy(boundary)
        derivations.put(signature, expected)
    return expected


def _index(rows, key):
    result = {}
    for row in rows:
        identity = field_value(row, key)
        _origin_require(identity not in result, f"Duplicate copy-context {key}")
        result[identity] = row
    return result


def _compare_records(expected, actual, *, projection, require_complete):
    for identity, row in expected.items():
        if identity not in actual:
            _origin_require(not require_complete, f"Copy origin requires missing record {identity}")
            continue
        _origin_require(encode(projection(actual[identity])) == encode(projection(row)),
                        f"Actual copied record differs from its origin: {identity}")


@dataclass(frozen=True)
class _OriginRecords:
    revisions: dict
    audits: dict
    require_complete: bool
    derivations: CopyOriginDerivations | None


def _verify_origin_group(origin_group, records):
    origin_id, members = origin_group
    revisions, audits = records.revisions, records.audits
    _origin_require(origin_id in revisions, "Copy history is missing its origin witness")
    expected = _expected_copy(revisions[origin_id], records.derivations)
    expected_ids = {row["revision_id"] for row in expected["revisions"]}
    expected_audits = {row["audit_event_id"] for row in expected["audits"]}
    _origin_require(members <= expected_ids, "A Saved row claims an unrelated copy origin")
    _compare_records(_index(expected["revisions"], "revision_id"), revisions,
                     projection=revision_record, require_complete=records.require_complete)
    _compare_records(_index(expected["audits"], "audit_event_id"), audits,
                     projection=audit_record, require_complete=records.require_complete)
    for audit in audits.values():
        if field_value(audit, "saved_revision_id") in expected_ids:
            _origin_require(field_value(audit, "audit_event_id") in expected_audits,
                            "An unrelated audit claims a copied Saved row")
    boundary_audit = next(
        row for row in expected["audits"] if row["event_kind"] == ARCHIVE_COPY_AUDIT_EVENT_KIND
    )
    _origin_require(boundary_audit["audit_event_id"] in audits,
                    "Copy boundary audit is required with its origin witness")

def _group_origin_revisions(revisions):
    groups = {}
    for revision in revisions.values():
        origin_id = copy_origin_revision_id(revision)
        if origin_id is not None:
            groups.setdefault(origin_id, set()).add(field_value(revision, "revision_id"))
    return groups


def _validate_audit_witness_pairing(audits, groups):
    for audit in audits.values():
        if field_value(audit, "event_kind") == ARCHIVE_COPY_AUDIT_EVENT_KIND:
            _origin_require(field_value(audit, "saved_revision_id") in groups,
                            "Copy audit has no authenticated boundary")


def validate_copy_origin_records(*, revisions, audits, require_complete=True, derivations=None):
    """Validate actual group rows without recursive reads or mutable HEAD checks.

    Full imports and live Run validation require every copied record. Subsequent
    ordinary Saved rows are allowed; they remain subject to normal validation.
    """
    revisions = _index(revisions, "revision_id")
    audits = _index(audits, "audit_event_id")
    groups = _group_origin_revisions(revisions)
    records = _OriginRecords(revisions, audits, require_complete, derivations)
    for origin_group in groups.items():
        _verify_origin_group(origin_group, records)
    _validate_audit_witness_pairing(audits, groups)


def validate_archive_copy_origin(archive):
    """Archive hook: incomplete copied groups fail closed, including partial exports."""
    validate_copy_origin_records(revisions=archive.revisions, audits=archive.audits)


def validate_copy_boundary_audit(revision, audit, *, derivations=None):
    """Recheck a separately read activity audit against its sealed Saved boundary."""
    expected = _expected_copy(revision, derivations)
    expected_audit = next(
        row for row in expected["audits"] if row["event_kind"] == ARCHIVE_COPY_AUDIT_EVENT_KIND
    )
    _origin_require(encode(audit_record(audit)) == encode(audit_record(expected_audit)),
                    "Copy activity audit differs from its sealed boundary")
