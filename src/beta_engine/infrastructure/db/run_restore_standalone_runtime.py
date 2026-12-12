"""Read-only proof for retaining one original standalone match in place.

Only the seven current production tables below belong to this profile. Every
physical row is compared with the authenticated original Saved match, including
the complete simulation command receipt. No sporting row is reconstructed,
rewritten, replayed or filtered away during replacement or return.
"""

from __future__ import annotations

from beta_engine.domain.run_archive_copy_standalone_history_source import (
    validate_standalone_history_copy_source,
)
from beta_engine.domain.run_archive_copy_standalone_players import read_standalone_players
from beta_engine.domain.run_archive_copy_standalone_records import Owner, model_value
from beta_engine.domain.run_branch_archive import ArchiveError, decode, encode
from beta_engine.infrastructure.db.run_branch_archive_components import capture_content
from beta_engine.infrastructure.db.run_restore_inventory_records import (
    SnapshotReader, blocker, canonical_bytes, no_check,
)
from beta_engine.infrastructure.db.run_restore_inventory_registry import TABLE_COLUMNS
from beta_engine.infrastructure.db.run_restore_projection import MetadataRestoreError

RUNTIME_TABLES = (
    "initial_world_states", "player_lifecycle_week_states", "player_health_week_states",
    "player_sporting_week_states", "simulation_slots", "simulation_event_groups",
    "authoritative_simulation_commands",
)
_STATE_TABLES = (
    ("player_lifecycle_week_states", "lifecycle"),
    ("player_health_week_states", "health"),
    ("player_sporting_week_states", "sporting"),
)
_ENCODED_STATES = frozenset({"initial_world_states", *(table for table, _ in _STATE_TABLES)})
_BRANCH_ORIGIN = ("branch_id", "branch_seed", "forked_from_branch_id", "forked_from_saved_revision_id")


def require_standalone(condition: bool, table: str, detail: str) -> None:
    if not condition:
        issue = blocker("unsupported_restore_profile", table, detail)
        raise MetadataRestoreError(issue["code"], detail, blockers=(issue,))


def validate_standalone_source(archive) -> None:
    try:
        validate_standalone_history_copy_source(archive)
    except ArchiveError as exc:
        require_standalone(False, "branch_saved_revisions", str(exc))


def _only_revision(archive, kind):
    rows = [row for row in archive.revisions if row.kind == kind]
    require_standalone(len(rows) == 1, "branch_saved_revisions",
                       f"Same-match recovery requires exactly one original {kind} row")
    return rows[0]


def _branch_origins(archive) -> list:
    return sorted(
        ({key: getattr(branch, key) for key in _BRANCH_ORIGIN} for branch in archive.branches),
        key=lambda row: row["branch_id"],
    )


def _match_audit(archive, revision_id):
    rows = [row.model_dump() for row in archive.audits if row.saved_revision_id == revision_id]
    require_standalone(len(rows) == 1, "branch_revision_audit_events",
                       "The original match must retain exactly one original Save audit")
    return rows[0]


def require_same_match(previous, incoming) -> None:
    """Same identity and original sporting history; later Viewer Saves may differ."""
    validate_standalone_source(previous)
    validate_standalone_source(incoming)
    require_standalone(previous.run.run_id == incoming.run.run_id, "runs",
                       "Same-match recovery must retain the original Run identity")
    require_standalone(encode(_branch_origins(previous)) == encode(_branch_origins(incoming)),
                       "run_branches", "Same-match recovery requires the complete unchanged ordinary Branch roster")
    for kind in ("initial_run_creation", "authoritative_simulation"):
        old = _only_revision(previous, kind)
        new = _only_revision(incoming, kind)
        require_standalone(encode(old.model_dump()) == encode(new.model_dump()),
                           "branch_saved_revisions", "The original creation and match records must be identical")
    match_id = _only_revision(incoming, "authoritative_simulation").revision_id
    require_standalone(encode(_match_audit(previous, match_id)) == encode(_match_audit(incoming, match_id)),
                       "branch_revision_audit_events", "The original match audit must be identical")


def _state_row(state) -> dict:
    return {
        "run_id": state.run_id, "branch_id": state.branch_id, "week_ordinal": state.week.ordinal,
        "fingerprint": state.fingerprint, "payload_json": model_value(state),
    }


def _expected_runtime(archive) -> dict:
    match = _only_revision(archive, "authoritative_simulation")
    content = decode(match.payload_json)["content"]
    players = read_standalone_players(content, Owner(run_id=match.run_id, branch_id=match.branch_id))
    world = players.world
    expected = {"initial_world_states": [{
        "run_id": world.run_id, "branch_id": world.branch_id,
        "fingerprint": world.fingerprint, "payload_json": model_value(world),
    }]}
    for table, field in _STATE_TABLES:
        expected[table] = [_state_row(getattr(players, field))]
    simulation = content["simulation_slot_match_state"]
    expected.update({
        "simulation_slots": simulation["slots"],
        "simulation_event_groups": simulation["groups"],
        "authoritative_simulation_commands": simulation["commands"],
    })
    return expected


def _logical_runtime_row(table, row) -> dict:
    if table in _ENCODED_STATES:
        require_standalone(type(row["payload_json"]) is str, table, "Runtime state must contain encoded text")
        row["payload_json"] = decode(row["payload_json"])
    return row


def validate_runtime_tables(tables, archive, check=no_check) -> None:
    """Compare every column and every row, including exact command/result text."""
    require_standalone(tuple(table.name for table in tables) == RUNTIME_TABLES,
                       "runs", "The standalone runtime table set is incomplete")
    expected = _expected_runtime(archive)
    for table in tables:
        check()
        require_standalone(table.columns == TABLE_COLUMNS[table.name], table.name,
                           "Standalone runtime columns differ from the supported schema")
        rows = [_logical_runtime_row(table.name, row) for row in table.dictionaries()]
        require_standalone(canonical_bytes(rows, check) == canonical_bytes(expected[table.name], check),
                           table.name, "Physical runtime differs from the original authenticated match")


def read_runtime_tables(connection, run_id: str, check=no_check) -> tuple:
    reader = SnapshotReader(connection, TABLE_COLUMNS, check)
    return tuple(reader.owned(table, "run_id", run_id) for table in RUNTIME_TABLES)


def require_runtime_unchanged(previous, current, check=no_check) -> None:
    require_standalone(tuple(table.name for table in previous) == tuple(table.name for table in current),
                       "runs", "Retained runtime table set changed")
    for before, after in zip(previous, current, strict=True):
        check()
        require_standalone(
            canonical_bytes(before.evidence("retained_runtime", check), check)
            == canonical_bytes(after.evidence("retained_runtime", check), check),
            before.name, "Same-match recovery must preserve every physical sporting byte",
        )


def _capture_head(session, archive, branch) -> None:
    revision = next(row for row in archive.revisions if row.revision_id == branch.saved_head_revision_id)
    payload = decode(revision.payload_json)
    actual = capture_content(session, payload, run_id=archive.run.run_id, branch_id=branch.branch_id)
    require_standalone(encode(actual) == encode(payload["content"]), "run_branches",
                       "Current live components differ from this Branch's authenticated Saved HEAD")


def validate_live_heads(session, archive, check=no_check) -> None:
    """Keep normal component loaders as a separate production integrity gate."""
    try:
        for branch in archive.branches:
            check()
            _capture_head(session, archive, branch)
    except MetadataRestoreError:
        raise
    except (ArchiveError, ValueError, TypeError, KeyError) as exc:
        require_standalone(False, "runs", "Standalone live component validation failed: " + str(exc))
