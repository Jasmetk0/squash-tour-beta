"""Closed, provisional transport contract for identity-preserving cold restore.

Transport hashes detect byte damage. They never replace the original Saved hash,
owner, source or replay validators. No imported path or executable data is used.
"""

from __future__ import annotations

import hashlib
import json
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

from beta_engine.domain.run_revisions import (
    ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    BRANCH_FORK_MATERIALIZED_AUDIT_EVENT_KIND,
    BRANCH_FORK_MATERIALIZED_SAVED_REVISION_KIND,
    branch_fork_materialized_change_summary,
    saved_revision_content_hash,
)

FORMAT = "run_branch_archive.v1"
ENGINE_CAPABILITY = "run_branch_archive.v1"
MINIMUM_ENGINE_BASE = "9980628243f6ac637cb6ab803af1e4c632520849+archive.v1"
FULL_RUN_FORMAT = "run_full_archive.v1"
FULL_RUN_MINIMUM_ENGINE = "engine+full-run-archive.v1"
BRANCH_SCOPE = "custom_selected_saved_branch_with_dependency_history"
FULL_RUN_SCOPE = "full_saved_run"
CUSTOM_FORMAT = "run_custom_archive.v1"
CUSTOM_SCOPE = "custom_saved_branches"
CUSTOM_MINIMUM_ENGINE = "engine+custom-run-archive.v1"
MAX_CUSTOM_BRANCHES = 128
FULL_RUN_OMITTED_AREAS = (
    "recovery_drafts",
    "working_changes",
    "caches",
    "temporary_calculations",
    "worker_processes_and_task_controls",
    "global_packages",
    "non_saved_authoring_receipts",
)
# Per-request parser budget, not a Run/history quota. No compression/extraction.
MAX_ARCHIVE_BYTES = 128 * 1024 * 1024
# Master §24.1 scope 3: the current Saved state of ONE Branch. A separate,
# independently versioned format: it is never a trimmed restore envelope, so
# no archive v1 contract (closed lineage from sequence 1) is weakened.
COMPACT_FORMAT = "run_compact_snapshot.v1"
COMPACT_SCOPE = "compact_saved_branch_snapshot"
COMPACT_MINIMUM_ENGINE = "engine+compact-snapshot.v1"
COMPACT_PART_NAMES = ("run", "branch", "head")
COMPACT_OMITTED_AREAS = (
    "older_saved_revisions",
    "other_branches",
    "run_viewer_selection",
    "revision_audits",
    "restore_checkpoints",
    "package_identity_allocator",
    *FULL_RUN_OMITTED_AREAS,
)
# Components whose meaning lives in ANOTHER Branch's Saved revision (native
# fork: InitialWorld, Package provenance and replay source). Carrying that
# revision would package foreign state, so the compact scope rejects them.
COMPACT_FOREIGN_SOURCE_COMPONENTS = frozenset(
    {"native_fork_baseline", "native_fork_runtime"}
)
COMPACT_RUN_FIELDS = (
    "display_name",
    "status",
    "timeline_start_season",
    "timeline_end_season",
)
COMPACT_BRANCH_FIELDS = (
    "branch_id",
    "display_name",
    "status",
    "forked_from_branch_id",
    "forked_from_saved_revision_id",
)
ID = Annotated[str, Field(min_length=1, max_length=128, pattern=r"^\S(?:.*\S)?$")]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
PART_NAMES = ("run", "branches", "revisions", "audits", "checkpoints", "allocator")
OMITTED_AREAS = (
    "unselected_branch_future",
    *FULL_RUN_OMITTED_AREAS,
)
SUPPORTED_SCHEMAS = {
    ARCHIVE_COPY_SAVED_REVISION_PAYLOAD_SCHEMA_VERSION,
    "empty_run_saved_revision_v1",
    "run_saved_revision_v1",
    "native_fork_saved_root.v2",
}
SUPPORTED_COMPONENTS = frozenset(
    {
        "initial_world",
        "run_package_state",
        "player_lifecycle",
        "player_health_state",
        "player_sporting_state",
        "simulation_slot_match_state",
        "calendar_standalone_match",
        "calendar_player_sporting_checkpoint",
        "calendar_tour_authority",
        "native_fork_baseline",
        "native_fork_runtime",
        "run_prospect_source",
        "application_validation_slots",
        "definitive_wild_card_assignments",
        "player_tour_entry_triggers",
        "run_entry_decision_slots",
        "tournament_application_submissions",
    }
)


class ArchiveError(ValueError):
    def __init__(self, code: str, message: str):
        super().__init__(message)
        self.code = code


def fail(code, message):
    raise ArchiveError(code, message)


def digest(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def encode(value) -> bytes:
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), allow_nan=False
    ).encode("utf-8")


def _pairs(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            fail("duplicate_json_key", f"Duplicate JSON key: {key}")
        result[key] = value
    return result


def decode(raw: bytes | str):
    try:
        return json.loads(
            raw,
            object_pairs_hook=_pairs,
            parse_constant=lambda x: fail(
                "invalid_json", f"Nonfinite JSON number: {x}"
            ),
        )
    except (ValueError, UnicodeError, RecursionError) as exc:
        if isinstance(exc, ArchiveError):
            raise
        raise ArchiveError(
            "invalid_json",
            "Archive contains invalid, truncated or excessively nested JSON",
        ) from exc


class Closed(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, frozen=True)


class RunSpec(Closed):
    run_id: ID
    display_name: Annotated[str, Field(min_length=1, max_length=256)]
    status: Literal["working", "active", "completed", "archived"]
    timeline_start_season: int
    timeline_end_season: int
    viewer_branch_id: ID
    activation_revision_id: ID
    metadata_json: str


class BranchSpec(Closed):
    branch_id: ID
    display_name: Annotated[str, Field(min_length=1, max_length=256)]
    status: Literal["active"] = "active"
    branch_seed: Annotated[int, Field(ge=-(2**63), le=2**63 - 1)] | None
    forked_from_branch_id: ID | None
    forked_from_saved_revision_id: ID | None
    saved_head_revision_id: ID
    metadata_json: str
    role: Literal["selected", "dependency", "included"]
    # A fresh CLEAN draft is created; no source draft identity or contents travel.


class RevisionSpec(Closed):
    revision_id: ID
    run_id: ID
    branch_id: ID
    sequence: Annotated[int, Field(ge=1)]
    parent_revision_id: ID | None
    kind: Annotated[str, Field(min_length=1, max_length=64)]
    payload_schema_version: str
    content_hash_algorithm: Literal["sha256"]
    content_hash: Digest
    payload_json: str
    change_summary_json: str
    created_at: str

    def original_authority(self):
        if self.payload_schema_version not in SUPPORTED_SCHEMAS:
            fail(
                "unsupported_saved_schema",
                f"Unsupported Saved schema: {self.payload_schema_version}",
            )
        payload, summary = decode(self.payload_json), decode(self.change_summary_json)
        if not isinstance(payload, dict) or set(payload) != {
            "run",
            "branch",
            "content",
        }:
            fail(
                "invalid_saved_payload",
                "Saved payload must contain Run, Branch and content",
            )
        if (
            not isinstance(payload["run"], dict)
            or not isinstance(payload["branch"], dict)
            or not isinstance(summary, dict)
            or not isinstance(payload["content"], dict)
        ):
            fail("invalid_saved_payload", "Saved summary/content must be objects")
        run_fields = {
            "run_id",
            "display_name",
            "status",
            "timeline_start_season",
            "timeline_end_season",
            "viewer_branch_id",
            "run_calendar",
            "run_calendar_content_origin",
        }
        branch_fields = {
            "branch_id",
            "display_name",
            "status",
            "forked_from_branch_id",
            "forked_from_saved_revision_id",
        }
        if set(payload["run"]) - run_fields or set(payload["branch"]) - branch_fields:
            fail(
                "unsupported_saved_metadata",
                "Saved Run/Branch contains unsupported activation metadata; no fields may be discarded",
            )
        if any(
            not isinstance(component, dict) for component in payload["content"].values()
        ):
            fail("invalid_component", "Saved components must be objects")
        unknown = set(payload["content"]) - SUPPORTED_COMPONENTS
        if unknown:
            fail(
                "unsupported_component",
                f"Unsupported components: {', '.join(sorted(unknown))}",
            )
        if (payload["run"].get("run_id"), payload["branch"].get("branch_id")) != (
            self.run_id,
            self.branch_id,
        ):
            fail(
                "foreign_saved_owner",
                "Saved payload differs from its original Run/Branch owner",
            )
        fields = self.model_dump(
            exclude={
                "content_hash_algorithm",
                "content_hash",
                "payload_json",
                "change_summary_json",
                "created_at",
            }
        )
        if (
            saved_revision_content_hash(
                **fields, payload=payload, change_summary=summary
            )
            != self.content_hash
        ):
            fail(
                "invalid_saved_hash", f"Original Saved hash failed: {self.revision_id}"
            )
        from beta_engine.domain.run_archive_copy_origin import copy_origin_revision_id

        # A new schema without its hash-covered origin, or an origin marker
        # disguised as an ordinary Saved row, is never a legacy revision.
        copy_origin_revision_id(self)
        return self


class AuditSpec(Closed):
    audit_event_id: ID
    run_id: ID
    branch_id: ID
    saved_revision_id: ID
    event_kind: str
    payload_json: str
    created_at: str


class CheckpointSpec(Closed):
    checkpoint_id: ID
    run_id: ID
    branch_id: ID
    saved_revision_id: ID
    target_saved_revision_id: ID
    restore_saved_revision_id: ID
    kind: Literal["pre_restore_saved_revision"]
    draft_id: ID
    draft_version: Annotated[int, Field(ge=0, le=2**63 - 1)]
    viewer_branch_id: ID
    content_hash_algorithm: Literal["sha256"]
    content_hash: Digest
    created_at: str


class Part(Closed):
    name: str
    size: Annotated[int, Field(ge=0)]
    sha256: Digest
    data_json: str


def _decoded_parts(parts):
    """Transport integrity of each declared part, then strict JSON decoding."""
    decoded = {}
    for part in parts:
        data = part.data_json.encode("utf-8")
        if len(data) != part.size or digest(data) != part.sha256:
            fail("invalid_part_integrity", f"Part size or digest failed: {part.name}")
        decoded[part.name] = decode(data)
    return decoded


def _encoded_parts(names, values):
    parts = []
    for name, value in zip(names, values, strict=True):
        raw = encode(value)
        parts.append(
            {
                "name": name,
                "size": len(raw),
                "sha256": digest(raw),
                "data_json": raw.decode("utf-8"),
            }
        )
    return parts


class ArchiveSelection(Closed):
    selected_branch_id: ID
    selected_head_revision_id: ID
    omitted_branch_ids: list[ID]
    omitted_areas: list[str]
    parts: list[Part]


class Envelope(ArchiveSelection):
    format: Literal["run_branch_archive.v1"]
    engine_capability: Literal["run_branch_archive.v1"]
    minimum_engine: Literal["9980628243f6ac637cb6ab803af1e4c632520849+archive.v1"]
    scope: Literal["custom_selected_saved_branch_with_dependency_history"]


class FullRunEnvelope(ArchiveSelection):
    format: Literal["run_full_archive.v1"]
    engine_capability: Literal["run_full_archive.v1"]
    minimum_engine: Literal["engine+full-run-archive.v1"]
    scope: Literal["full_saved_run"]
    branch_ids: list[ID]


class CustomEnvelope(ArchiveSelection):
    format: Literal["run_custom_archive.v1"]
    engine_capability: Literal["run_custom_archive.v1"]
    minimum_engine: Literal["engine+custom-run-archive.v1"]
    scope: Literal["custom_saved_branches"]
    selected_branch_ids: list[ID] = Field(min_length=2, max_length=MAX_CUSTOM_BRANCHES)


ORDINARY_FORK_ROOT_SCHEMA = "run_saved_revision_v1"
FORK_ROOT_AUDIT_FIELDS = frozenset(
    {
        "source_branch_id",
        "source_saved_revision_id",
        "saved_revision_content_hash",
        "working_draft_id",
        "viewer_branch_id",
        "command_id",
    }
)


def _ordinary_fork_root(revision):
    # Native fork roots use their own schemas and their own original audit.
    return (
        revision.kind == BRANCH_FORK_MATERIALIZED_SAVED_REVISION_KIND
        and revision.payload_schema_version == ORDINARY_FORK_ROOT_SCHEMA
    )


def _on_lineage(head_revision_id, target_revision_id, revisions):
    seen, current = set(), head_revision_id
    while current is not None and current not in seen:
        if current == target_revision_id:
            return True
        seen.add(current)
        node = revisions.get(current)
        current = node.parent_revision_id if node is not None else None
    return False


def _fork_root_owner(revision, branches, revisions):
    """Owner Branch when this root is exactly the first child of its fork origin."""
    owner = branches.get(revision.branch_id)
    parent = revisions.get(revision.parent_revision_id)
    if (
        owner is None
        or parent is None
        or not owner.forked_from_branch_id
        or owner.forked_from_saved_revision_id != parent.revision_id
        or parent.branch_id == owner.branch_id
        or revision.sequence != parent.sequence + 1
    ):
        return None
    source = branches.get(owner.forked_from_branch_id)
    if source is None or not _on_lineage(
        source.saved_head_revision_id, parent.revision_id, revisions
    ):
        return None
    signed = decode(revision.payload_json)["branch"]
    if (
        signed.get("branch_id"),
        signed.get("forked_from_branch_id"),
        signed.get("forked_from_saved_revision_id"),
    ) != (owner.branch_id, owner.forked_from_branch_id, parent.revision_id):
        return None
    return owner


def _legacy_unaudited_fork_root(revision, branches, revisions):
    """Identify an unaudited root consistent with the historical fork writer.

    Both the historical and current writers produce this hash-bound summary.
    It establishes lineage, but cannot date the root or establish why its audit
    is missing. Check the original Saved hash (in ``original_authority``),
    the declared fork origin as parent on
    the source Branch's archived lineage, the signed Branch identity and the
    byte-exact summary bound to the root's own component fingerprints.
    """
    if not _ordinary_fork_root(revision):
        return False
    owner = _fork_root_owner(revision, branches, revisions)
    if owner is None:
        return False
    content = decode(revision.payload_json)["content"]

    def fingerprint(key):
        component = content.get(key)
        return None if component is None else component.get("fingerprint")

    return revision.change_summary_json == encode(
        branch_fork_materialized_change_summary(
            source_branch_id=owner.forked_from_branch_id,
            source_saved_revision_id=revision.parent_revision_id,
            ranking_fingerprint=fingerprint("ranking_preparation"),
            initial_world_fingerprint=fingerprint("initial_world"),
        )
    ).decode("utf-8")


def _check_fork_root_audit(audit, revision, branches, revisions):
    owner = _fork_root_owner(revision, branches, revisions) if _ordinary_fork_root(revision) else None
    payload = decode(audit.payload_json)
    if not (
        audit.event_kind == BRANCH_FORK_MATERIALIZED_AUDIT_EVENT_KIND
        and owner is not None
        and audit.branch_id == revision.branch_id
        and isinstance(payload, dict)
        and set(payload) == FORK_ROOT_AUDIT_FIELDS
        and payload["source_branch_id"] == owner.forked_from_branch_id
        and payload["source_saved_revision_id"]
        == revision.parent_revision_id
        == owner.forked_from_saved_revision_id
        and payload["saved_revision_content_hash"] == revision.content_hash
    ):
        fail(
            "invalid_fork_audit",
            "Materialized fork root audit does not match its original root, owner or source",
        )


class Archive:
    """Decoded, integrity-checked envelope; production validation still required."""

    def __init__(self, raw: bytes):
        if len(raw) > MAX_ARCHIVE_BYTES:
            fail(
                "archive_request_too_large",
                f"Archive exceeds this operation's {MAX_ARCHIVE_BYTES}-byte parser budget",
            )
        value = decode(raw)
        formats = {FORMAT: Envelope, FULL_RUN_FORMAT: FullRunEnvelope, CUSTOM_FORMAT: CustomEnvelope}
        archive_format = value.get("format") if isinstance(value, dict) else None
        if archive_format == COMPACT_FORMAT:
            fail(
                "compact_snapshot_not_restorable",
                "This is a Compact snapshot: it can be read and validated on its own, "
                "but it carries no Saved history and cannot restore a playable Run. "
                "Use a full or custom Run archive for import/restore.",
            )
        if not isinstance(archive_format, str) or archive_format not in formats:
            fail(
                "unsupported_archive_version",
                "Unsupported Saved archive format; unknown versions cannot be downgraded",
            )
        self.envelope = formats[archive_format].model_validate(value)
        self.raw_digest, self.size = digest(raw), len(raw)
        if [p.name for p in self.envelope.parts] != list(PART_NAMES):
            fail(
                "invalid_manifest", "Archive must contain exactly the ordered v1 parts"
            )
        omitted_areas = (
            FULL_RUN_OMITTED_AREAS
            if isinstance(self.envelope, FullRunEnvelope)
            else OMITTED_AREAS
        )
        if self.envelope.omitted_areas != list(omitted_areas):
            fail("invalid_manifest", "Unsupported omitted-area declaration")
        parts = _decoded_parts(self.envelope.parts)
        for name in ("branches", "revisions", "audits", "checkpoints"):
            if not isinstance(parts[name], list):
                fail("invalid_manifest", f"Part {name} must be a list")
        self.run = RunSpec.model_validate(parts["run"])
        self.branches = [BranchSpec.model_validate(x) for x in parts["branches"]]
        self.revisions = [RevisionSpec.model_validate(x) for x in parts["revisions"]]
        for revision in self.revisions:
            revision.original_authority()
        self.audits = [AuditSpec.model_validate(x) for x in parts["audits"]]
        self.checkpoints = [
            CheckpointSpec.model_validate(x) for x in parts["checkpoints"]
        ]
        self.allocator = parts["allocator"]
        if type(self.allocator) is not int or not 1 <= self.allocator <= 2**63 - 1:
            fail(
                "invalid_allocator",
                "Package allocator must be a positive SQLite integer",
            )
        self._graph()
        from beta_engine.domain.run_archive_copy_origin import validate_archive_copy_origin

        # The complete immutable copy group must survive every transport. An
        # archive's own hashes do not prove a faithful derivation from its source.
        validate_archive_copy_origin(self)

    def _graph(self):
        def unique(rows, key):
            values = [getattr(x, key) for x in rows]
            if len(set(values)) != len(values):
                fail("duplicate_identity", f"Duplicate {key}")
            return {getattr(x, key): x for x in rows}

        branches = unique(self.branches, "branch_id")
        revisions = unique(self.revisions, "revision_id")
        unique(self.audits, "audit_event_id")
        unique(self.checkpoints, "checkpoint_id")
        if len({b.display_name for b in self.branches}) != len(branches):
            fail("duplicate_branch_name", "Branch names must be unique in the Run")
        selected = branches.get(self.envelope.selected_branch_id)
        requested = (
            self.envelope.selected_branch_ids
            if isinstance(self.envelope, CustomEnvelope)
            else [self.envelope.selected_branch_id]
        )
        if (
            selected is None
            or selected.saved_head_revision_id
            != self.envelope.selected_head_revision_id
            or [b.branch_id for b in self.branches if b.role == "selected"]
            != requested
            or selected.branch_id not in requested
            or self.run.viewer_branch_id not in branches
        ):
            fail(
                "invalid_selection",
                "Selected HEAD or saved Viewer Branch is missing/inconsistent",
            )
        if set(
            self.envelope.omitted_branch_ids
        ) & branches.keys() or self.envelope.omitted_branch_ids != sorted(
            set(self.envelope.omitted_branch_ids)
        ):
            fail(
                "invalid_manifest",
                "Omitted Branch identities overlap or are not unique/ordered",
            )
        full_run = isinstance(self.envelope, FullRunEnvelope)
        if full_run:
            if (
                self.envelope.omitted_branch_ids
                or self.envelope.branch_ids != sorted(branches)
                or any(b.role == "dependency" for b in self.branches)
            ):
                fail("invalid_manifest", "Full archive must include its entire declared Branch roster")
        elif any(b.role == "included" for b in self.branches):
            fail("invalid_manifest", "Branch archive only accepts selected and dependency Branches")
        reached = set()
        for branch in self.branches:
            if (
                branch.forked_from_branch_id is not None
                and branch.forked_from_branch_id not in branches
            ):
                fail("missing_owner", "Fork source Branch context is missing")
            seen, current = set(), branch.saved_head_revision_id
            while current is not None and current not in reached:
                if current in seen:
                    fail("lineage_cycle", "Saved lineage contains a cycle")
                seen.add(current)
                revision = revisions.get(current)
                if revision is None:
                    fail(
                        "missing_revision",
                        f"Missing required Saved Revision: {current}",
                    )
                if (
                    revision.run_id != self.run.run_id
                    or revision.branch_id not in branches
                ):
                    fail("foreign_saved_owner", "Missing/foreign original Saved owner")
                parent = revisions.get(revision.parent_revision_id)
                if (
                    revision.parent_revision_id is not None
                    and parent is None
                    or parent is not None
                    and revision.sequence != parent.sequence + 1
                    or revision.parent_revision_id is None
                    and revision.sequence != 1
                ):
                    fail(
                        "invalid_lineage",
                        "Saved lineage has missing/noncontiguous parents",
                    )
                current = revision.parent_revision_id
            reached.update(seen)
        # The Branch graph is also acyclic, even when a Branch currently shares
        # another owner's HEAD and therefore has no own revision rows yet.
        for branch in self.branches:
            seen, current = set(), branch.branch_id
            while current is not None:
                if current in seen:
                    fail(
                        "branch_cycle", "Original Branch fork contexts contain a cycle"
                    )
                seen.add(current)
                current = branches[current].forked_from_branch_id
        activation = revisions.get(self.run.activation_revision_id)
        if activation is None:
            fail(
                "missing_run_activation",
                "Original Saved authority for the Run/Viewer choice is absent",
            )
        needed = {
            *requested,
            self.run.viewer_branch_id,
            activation.branch_id,
        }
        if full_run:
            needed.update(branches)
        # Each included dependency is expanded once. Shared history must not
        # trigger another decode for every fork or every closure iteration.
        checkpoint_viewers = {}
        for checkpoint in self.checkpoints:
            checkpoint_viewers.setdefault(checkpoint.restore_saved_revision_id, set()).add(
                checkpoint.viewer_branch_id
            )
        pending = sorted(needed, reverse=True)
        processed_revisions = set()
        while pending:
            bid = pending.pop()
            branch = branches.get(bid)
            if branch is None:
                fail(
                    "missing_owner",
                    "A required historical owner/Viewer/source context is missing",
                )
            dependencies = set()
            if branch.forked_from_branch_id:
                dependencies.add(branch.forked_from_branch_id)
            rid = branch.saved_head_revision_id
            while rid is not None and rid not in processed_revisions:
                processed_revisions.add(rid)
                revision = revisions[rid]  # HEAD and full parent chain were validated above
                payload = decode(revision.payload_json)
                dependencies.add(revision.branch_id)
                dependencies.add(payload["run"].get("viewer_branch_id"))
                baseline = payload["content"].get("native_fork_baseline", {}).get("state")
                if baseline:
                    dependencies.add(baseline["selected_source_branch_id"])
                dependencies.update(checkpoint_viewers.get(rid, ()))
                rid = revision.parent_revision_id
            if not dependencies <= branches.keys():
                fail(
                    "missing_owner",
                    "A required historical owner/Viewer/source context is missing",
                )
            pending.extend(sorted(dependencies - needed, reverse=True))
            needed.update(dependencies)
        if needed != branches.keys():
            fail(
                "unrelated_branch",
                "Archive contains a Branch outside the selected dependency closure",
            )
        if reached != revisions.keys():
            fail(
                "unreachable_revision",
                "Archive contains revisions outside declared Branch history",
            )
        audited = {a.saved_revision_id for a in self.audits}
        if len(audited) != len(self.audits):
            fail(
                "duplicate_audit",
                "Each Saved revision may have only one original revision audit",
            )
        # Legacy writers omitted this audit. Only a root with matching Saved
        # provenance and summary is eligible for derived missing-audit evidence.
        self.legacy_unaudited_fork_roots = [
            r
            for r in self.revisions
            if r.revision_id not in audited
            and _legacy_unaudited_fork_root(r, branches, revisions)
        ]
        exempt = {r.revision_id for r in self.legacy_unaudited_fork_roots}
        if any(
            r.kind != "initial_run_creation"
            and r.revision_id not in audited
            and r.revision_id not in exempt
            for r in self.revisions
        ):
            fail(
                "missing_audit",
                "A noninitial Saved revision is missing its original revision audit",
            )
        for audit in self.audits:
            revision = revisions.get(audit.saved_revision_id)
            if revision is not None and (
                _ordinary_fork_root(revision)
                or audit.event_kind == BRANCH_FORK_MATERIALIZED_AUDIT_EVENT_KIND
            ):
                _check_fork_root_audit(audit, revision, branches, revisions)
        for row in [*self.audits, *self.checkpoints]:
            if (
                row.run_id != self.run.run_id
                or row.branch_id not in branches
                or row.saved_revision_id not in revisions
            ):
                fail(
                    "foreign_history",
                    "Audit/checkpoint has a foreign or unreachable owner",
                )
            if isinstance(row, AuditSpec) and (
                revisions[row.saved_revision_id].branch_id != row.branch_id
                or not isinstance(decode(row.payload_json), dict)
            ):
                fail(
                    "foreign_audit", "Audit does not belong to its original Saved owner"
                )
        for row in self.checkpoints:
            from beta_engine.domain.run_revisions import (
                saved_revision_checkpoint_content_hash,
            )

            values = row.model_dump(
                exclude={"content_hash_algorithm", "content_hash", "created_at"}
            )
            if (
                row.target_saved_revision_id not in revisions
                or row.restore_saved_revision_id not in revisions
                or row.viewer_branch_id not in branches
                or saved_revision_checkpoint_content_hash(**values) != row.content_hash
            ):
                fail("invalid_checkpoint", "Checkpoint hash or dependencies failed")
        if [a.audit_event_id for a in self.audits] != sorted(
            a.audit_event_id for a in self.audits
        ) or [c.checkpoint_id for c in self.checkpoints] != sorted(
            c.checkpoint_id for c in self.checkpoints
        ):
            fail(
                "invalid_manifest",
                "Audit/checkpoint identities must be canonically ordered",
            )
        if [b.branch_id for b in self.branches] != sorted(branches):
            fail("invalid_manifest", "Branches must be ordered by identity")
        if [(r.sequence, r.revision_id) for r in self.revisions] != sorted(
            (r.sequence, r.revision_id) for r in self.revisions
        ):
            fail("invalid_manifest", "Revisions must be ordered by sequence/identity")


def pack(
    *,
    run,
    branches,
    revisions,
    audits,
    checkpoints,
    allocator,
    selected_branch_id,
    selected_head_revision_id,
    omitted_branch_ids,
    full_run=False,
    custom_branch_ids=(),
):
    values = (run, branches, revisions, audits, checkpoints, allocator)
    parts = _encoded_parts(PART_NAMES, values)
    envelope = {
        "format": FORMAT,
        "engine_capability": ENGINE_CAPABILITY,
        "minimum_engine": MINIMUM_ENGINE_BASE,
        "scope": BRANCH_SCOPE,
        "selected_branch_id": selected_branch_id,
        "selected_head_revision_id": selected_head_revision_id,
        "omitted_branch_ids": omitted_branch_ids,
        "omitted_areas": list(OMITTED_AREAS),
        "parts": parts,
    }
    if full_run:
        envelope.update(
            format=FULL_RUN_FORMAT,
            engine_capability=FULL_RUN_FORMAT,
            minimum_engine=FULL_RUN_MINIMUM_ENGINE,
            scope=FULL_RUN_SCOPE,
            branch_ids=[branch["branch_id"] for branch in branches],
            omitted_areas=list(FULL_RUN_OMITTED_AREAS),
        )
    elif custom_branch_ids:
        envelope.update(
            format=CUSTOM_FORMAT,
            engine_capability=CUSTOM_FORMAT,
            minimum_engine=CUSTOM_MINIMUM_ENGINE,
            scope=CUSTOM_SCOPE,
            selected_branch_ids=list(custom_branch_ids),
        )
    return encode(envelope)


class CompactRunSpec(Closed):
    run_id: ID
    display_name: Annotated[str, Field(min_length=1, max_length=256)]
    status: Literal["working", "active", "completed", "archived"]
    timeline_start_season: int
    timeline_end_season: int
    metadata_json: str


class CompactBranchSpec(Closed):
    branch_id: ID
    display_name: Annotated[str, Field(min_length=1, max_length=256)]
    status: Literal["active"] = "active"
    branch_seed: Annotated[int, Field(ge=-(2**63), le=2**63 - 1)] | None
    # References only: the fork source Branch/revision content is NOT included.
    forked_from_branch_id: ID | None
    forked_from_saved_revision_id: ID | None
    metadata_json: str


class CompactEnvelope(Closed):
    format: Literal["run_compact_snapshot.v1"]
    engine_capability: Literal["run_compact_snapshot.v1"]
    minimum_engine: Literal["engine+compact-snapshot.v1"]
    scope: Literal["compact_saved_branch_snapshot"]
    run_id: ID
    selected_branch_id: ID
    selected_head_revision_id: ID
    content_hash: Digest
    omitted_areas: list[str]
    parts: list[Part]


class CompactSnapshot:
    """One Branch's exact Saved HEAD, verifiable from the file bytes alone.

    The original Saved hash covers the HEAD's identity, sequence, parent
    reference, payload and summary, so the HEAD is authenticated without the
    omitted parents. The parent id stays a reference only: the snapshot proves
    WHAT the Saved state is, never that it can continue or restore a Run.
    Component validators are applied by the application layer.
    """

    def __init__(self, raw: bytes):
        if len(raw) > MAX_ARCHIVE_BYTES:
            fail(
                "archive_request_too_large",
                f"Snapshot exceeds this operation's {MAX_ARCHIVE_BYTES}-byte parser budget",
            )
        value = decode(raw)
        snapshot_format = value.get("format") if isinstance(value, dict) else None
        if snapshot_format != COMPACT_FORMAT:
            fail(
                "unsupported_snapshot_version",
                "Not a supported Compact snapshot; unknown versions cannot be downgraded",
            )
        self.envelope = CompactEnvelope.model_validate(value)
        self.raw_digest, self.size = digest(raw), len(raw)
        if [p.name for p in self.envelope.parts] != list(COMPACT_PART_NAMES):
            fail("invalid_manifest", "Snapshot must contain exactly the ordered v1 parts")
        if self.envelope.omitted_areas != list(COMPACT_OMITTED_AREAS):
            fail("invalid_manifest", "Unsupported omitted-area declaration")
        parts = _decoded_parts(self.envelope.parts)
        self.run = CompactRunSpec.model_validate(parts["run"])
        self.branch = CompactBranchSpec.model_validate(parts["branch"])
        # Schema, closed component set, original owner and original Saved hash.
        self.head = RevisionSpec.model_validate(parts["head"]).original_authority()
        from beta_engine.domain.run_archive_copy_origin import copy_origin_revision_id

        if copy_origin_revision_id(self.head) is not None:
            fail(
                "compact_copy_origin_missing",
                "Compact snapshots omit the history and audit required to verify "
                "an archive-copy Saved origin; use a full Run archive",
            )
        envelope, head = self.envelope, self.head
        if (
            head.revision_id != envelope.selected_head_revision_id
            or head.content_hash != envelope.content_hash
            or (head.run_id, self.run.run_id) != (envelope.run_id, envelope.run_id)
            or (head.branch_id, self.branch.branch_id)
            != (envelope.selected_branch_id, envelope.selected_branch_id)
        ):
            fail(
                "invalid_selection",
                "Snapshot Run, Branch, Saved HEAD and content digest are not bound together",
            )
        self.payload = decode(head.payload_json)
        foreign = COMPACT_FOREIGN_SOURCE_COMPONENTS & self.payload["content"].keys()
        if foreign:
            fail(
                "compact_foreign_source_dependency",
                "Saved HEAD depends on another Branch's Saved source state: "
                + ", ".join(sorted(foreign)),
            )
        signed_run, signed_branch = self.payload["run"], self.payload["branch"]
        self.metadata = decode(self.run.metadata_json)
        if not isinstance(self.metadata, dict) or set(self.metadata) - {"run_calendar"}:
            fail(
                "unsupported_run_metadata",
                "Compact snapshot v1 carries only the Saved Run calendar metadata",
            )
        if any(
            signed_run.get(name) != getattr(self.run, name) for name in COMPACT_RUN_FIELDS
        ) or signed_run.get("run_calendar") != self.metadata.get("run_calendar"):
            fail(
                "compact_foreign_run_witness",
                "Snapshot Run name/status/timeline/calendar differ from the Saved HEAD",
            )
        if any(
            signed_branch.get(name) != getattr(self.branch, name)
            for name in COMPACT_BRANCH_FIELDS
        ) or not isinstance(decode(self.branch.metadata_json), dict):
            fail(
                "invalid_branch_context",
                "Snapshot Branch differs from its original owned Saved HEAD",
            )
        from beta_engine.domain.calendar.run_calendar import RunCalendar

        clock = (
            RunCalendar.from_metadata(self.metadata["run_calendar"])
            if "run_calendar" in self.metadata
            else RunCalendar.legacy_fax()
        )
        if (self.run.timeline_start_season, self.run.timeline_end_season) != (
            clock.start_year,
            clock.start_year + clock.season_count - 1,
        ):
            fail("invalid_run_calendar", "Run timeline and Saved calendar disagree")
        # Descriptive only (legacy calendars have no writable v1 metadata).
        self.calendar = {
            "schema_version": clock.schema_version,
            "weeks_per_year": clock.weeks_per_year,
            "season_start_year_week": clock.season_start_year_week,
            "start_year": clock.start_year,
            "season_count": clock.season_count,
        }


def pack_compact(*, run, branch, head):
    parts = _encoded_parts(COMPACT_PART_NAMES, (run, branch, head))
    return encode(
        {
            "format": COMPACT_FORMAT,
            "engine_capability": COMPACT_FORMAT,
            "minimum_engine": COMPACT_MINIMUM_ENGINE,
            "scope": COMPACT_SCOPE,
            "run_id": run["run_id"],
            "selected_branch_id": branch["branch_id"],
            "selected_head_revision_id": head["revision_id"],
            "content_hash": head["content_hash"],
            "omitted_areas": list(COMPACT_OMITTED_AREAS),
            "parts": parts,
        }
    )
