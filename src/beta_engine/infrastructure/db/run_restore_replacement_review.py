"""Read-only collision and retained-journal gates for metadata replacement."""

from __future__ import annotations

from beta_engine.domain.run_branch_archive import decode, encode
from beta_engine.infrastructure.db.run_branch_archive import _draft_id
from beta_engine.infrastructure.db.run_restore_inventory_records import (
    SnapshotReader, blocker, no_check,
)
from beta_engine.infrastructure.db.run_restore_inventory_registry import (
    BRANCH_REFERENCES, SAVED_REFERENCES, TABLE_COLUMNS,
)
from beta_engine.infrastructure.db.run_restore_projection import (
    MetadataRestoreError, require_metadata,
)
from beta_engine.infrastructure.db.run_restore_receipt_ownership import (
    ArchiveReceiptOwnershipError, archive_receipt_ownership,
    validate_archive_receipt_references,
)
from beta_engine.infrastructure.db.run_restore_reservations import (
    ReservedIdentity, foreign_reservations, keys_from_tables, live_identity_conflicts,
    retired_immutable_identities,
)

_BRANCH_RESULT_FIELDS = frozenset({
    "branch_id", "run_id", "display_name", "status", "read_only", "branch_seed",
    "forked_from_branch_id", "forked_from_checkpoint_id", "head_checkpoint_id",
    "legacy_simulation_run_id", "metadata", "saved_head_revision_id",
    "forked_from_saved_revision_id", "is_official",
})


def _historical_drafts(archive) -> set[ReservedIdentity]:
    from beta_engine.domain.run_restore_native_history import native_audit_draft

    result = set()
    revisions = {row.revision_id: row for row in archive.revisions}
    for row in archive.audits:
        if row.event_kind in {"native_fork_baseline_installed", "native_fork_save"}:
            identity = native_audit_draft(row, revisions[row.saved_revision_id])
            if identity is None:
                continue
        else:
            identity = decode(row.payload_json)["draft_id"]
        require_metadata(type(identity) is str, "branch_revision_audit_events", "Historical Draft ID must be text")
        require_metadata(0 < len(identity) <= 128, "branch_revision_audit_events", "Historical Draft ID is invalid")
        result.add(ReservedIdentity("branch_working_drafts", identity, archive.run.run_id))
    return result


def archive_keys(archive) -> frozenset[ReservedIdentity]:
    run_id = archive.run.run_id
    by_table = {
        "run_branches": [row.branch_id for row in archive.branches],
        "branch_states": [row.branch_id for row in archive.branches],
        "branch_saved_revisions": [row.revision_id for row in archive.revisions],
        "branch_revision_audit_events": [row.audit_event_id for row in archive.audits],
        "branch_saved_revision_checkpoints": [row.checkpoint_id for row in archive.checkpoints],
        "branch_working_drafts": [_draft_id(row.branch_id) for row in archive.branches],
    }
    result = {ReservedIdentity(table, identity, run_id)
              for table, identities in by_table.items() for identity in identities}
    return frozenset(result | _historical_drafts(archive))


def projection_keys(projection) -> frozenset[ReservedIdentity]:
    return keys_from_tables(projection.tables) | _historical_drafts(projection.archive)


def _targets(archive) -> dict:
    run_id = archive.run.run_id
    return {
        "run": {run_id: run_id},
        "branch": {row.branch_id: run_id for row in archive.branches},
        "revision": {row.revision_id: run_id for row in archive.revisions},
        "audit": {row.audit_event_id: run_id for row in archive.audits},
    }


def _referenced_members(row: dict, targets: dict, table: str) -> None:
    for name in BRANCH_REFERENCES & row.keys():
        value = row[name]
        require_metadata(value is None or value in targets["branch"], table, f"Retained {name} would be removed")
    for name in SAVED_REFERENCES & row.keys():
        value = row[name]
        require_metadata(value is None or value in targets["revision"], table, f"Retained {name} would be removed")


def _branch_command(row: dict, targets: dict) -> None:
    table = "saved_revision_branch_commands"
    result = decode(row["result_json"])
    require_metadata(type(result) is dict, table, "Unknown Branch command result")
    require_metadata(set(result) == _BRANCH_RESULT_FIELDS, table, "Unknown Branch command fields")
    require_metadata((result["run_id"], result["branch_id"]) == (row["run_id"], row["branch_id"]),
                     table, "Branch command owner differs from its stored result")
    require_metadata(result["metadata"] == {}, table, "Unsupported Branch command metadata")
    obsolete = ("forked_from_checkpoint_id", "head_checkpoint_id", "legacy_simulation_run_id")
    require_metadata(all(result[name] is None for name in obsolete), table, "Unsupported Branch command provenance")
    _referenced_members(result, targets, table)
    _referenced_members(row, targets, table)


def _retained_commands(projection, targets: dict, check) -> None:
    for row in projection.table("saved_revision_branch_commands").dictionaries():
        check()
        _branch_command(row, targets)
    for row in projection.table("official_branch_selection_commands").dictionaries():
        check()
        _referenced_members(row, targets, "official_branch_selection_commands")
    for row in projection.table("run_notification_states").dictionaries():
        check()
        _referenced_members(row, targets, "run_notification_states")


def _archive_receipts(connection, archive, targets: dict, check) -> None:
    table = "run_branch_archive_receipts"
    reader = SnapshotReader(connection, {table: TABLE_COLUMNS[table]}, check)
    for row in reader.read(table).dictionaries():
        check()
        ownership = archive_receipt_ownership(row)
        if ownership.run_id != archive.run.run_id:
            continue
        try:
            validate_archive_receipt_references(ownership, targets)
        except ArchiveReceiptOwnershipError as exc:
            require_metadata(False, table, str(exc))


def _same_rows(previous, incoming, key: str, table: str) -> None:
    old = {getattr(row, key): row for row in previous}
    for row in incoming:
        known = old.get(getattr(row, key))
        if known is not None:
            require_metadata(encode(known.model_dump()) == encode(row.model_dump()),
                             table, "An existing immutable identity has different original data")


def _same_branches(previous, incoming) -> None:
    old = {row.branch_id: row for row in previous}
    fields = ("branch_seed", "forked_from_branch_id", "forked_from_saved_revision_id")
    for row in incoming:
        known = old.get(row.branch_id)
        if known is not None:
            require_metadata(all(getattr(known, key) == getattr(row, key) for key in fields),
                             "run_branches", "An existing Branch identity has different fork provenance")


def _immutable_overlap(projection, archive) -> None:
    previous = projection.archive
    _same_rows(previous.revisions, archive.revisions, "revision_id", "branch_saved_revisions")
    _same_rows(previous.audits, archive.audits, "audit_event_id", "branch_revision_audit_events")
    _same_branches(previous.branches, archive.branches)


def _name_conflict(connection, archive) -> None:
    other = connection.execute(
        "SELECT run_id FROM main.runs WHERE display_name=? AND run_id<>? LIMIT 1",
        (archive.run.display_name, archive.run.run_id),
    ).fetchone()
    require_metadata(other is None, "runs", "The restored name belongs to another Run")


def _identity_conflicts(connection, keys, check) -> None:
    conflicts = live_identity_conflicts(connection, keys, check)
    conflicts.extend(foreign_reservations(connection, keys, check))
    if conflicts:
        issues = tuple(blocker("restore_identity_conflict", row.namespace, row.identity)
                       for row in sorted(set(conflicts)))
        raise MetadataRestoreError("restore_identity_conflict", "Another Run owns a required identity", blockers=issues)


def review_candidate(connection, projection, archive, *, check=no_check) -> None:
    """The actual target and retained global journals are read in this snapshot."""
    require_metadata(projection.run_id == archive.run.run_id, "runs", "Archive must retain this Run ID")
    _immutable_overlap(projection, archive)
    _name_conflict(connection, archive)
    targets = _targets(archive)
    _retained_commands(projection, targets, check)
    _archive_receipts(connection, archive, targets, check)
    _identity_conflicts(connection, archive_keys(archive), check)


def review_return_keys(connection, projection, check=no_check) -> None:
    _identity_conflicts(connection, projection_keys(projection), check)


def review_external_ids(connection, archive, check=no_check) -> None:
    retired = retired_immutable_identities(connection, archive_keys(archive), check)
    if retired:
        issues = tuple(blocker("retired_restore_identity", row.namespace, row.identity) for row in retired)
        raise MetadataRestoreError(
            "retired_restore_identity",
            "A retired immutable identity requires its verified original backup projection",
            blockers=issues,
        )
