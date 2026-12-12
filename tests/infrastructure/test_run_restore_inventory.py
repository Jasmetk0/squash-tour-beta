"""Physical Run ownership over the real bootstrap schema; no sporting fixtures.

Rows populated directly below test inventory/SQLite types, not Saved semantic
validity. The API preparation tests separately exercise real v1/v2 Run creation.
"""

from __future__ import annotations

from contextlib import closing
import json
import sqlite3
import sys

import pytest

from beta_engine.infrastructure.db.engine import (
    DatabaseSettings, create_session_factory, create_sqlite_engine,
)
from beta_engine.infrastructure.db.repositories import SimulationPersistenceRepository
from beta_engine.infrastructure.db.run_restore_inventory import (
    RunRestoreInventoryError, read_run_restore_inventory,
)
from beta_engine.infrastructure.db.run_restore_inventory_records import RawTable
from beta_engine.infrastructure.db.run_restore_inventory_registry import TABLE_COLUMNS
from beta_engine.infrastructure.db.saved_v2_store import FORMAT as SAVED_V2_FORMAT

pytestmark = pytest.mark.pr_critical


def _insert(connection, table: str, values: dict):
    names = ", ".join('"' + name + '"' for name in values)
    placeholders = ", ".join("?" for _ in values)
    connection.execute(
        f'INSERT INTO "{table}" ({names}) VALUES ({placeholders})', tuple(values.values()),
    )


def _seed_run(connection, run_id: str):
    branch, revision = f"{run_id}.branch", f"{run_id}.saved"
    _insert(connection, "runs", {
        "run_id": run_id, "display_name": f"Run {run_id}",
        "storage_kind": "custom_local", "read_only": 0,
        "timeline_start_season": 2000, "timeline_end_season": 2049,
        "official_branch_id": branch, "status": "working", "metadata_json": "{}",
    })
    _insert(connection, "run_branches", {
        "branch_id": branch, "run_id": run_id, "display_name": "Main",
        "status": "active", "read_only": 0,
        "saved_head_revision_id": revision, "metadata_json": "{}",
    })
    _insert(connection, "branch_saved_revisions", {
        "revision_id": revision, "run_id": run_id, "branch_id": branch,
        "sequence": 1, "kind": "initial_run_creation",
        "payload_schema_version": "run_initial_state_v1",
        "content_hash_algorithm": "sha256", "content_hash": "a" * 64,
        "payload_json": "{}", "change_summary_json": "{}",
    })
    _insert(connection, "branch_working_drafts", {
        "draft_id": f"{run_id}.draft", "run_id": run_id, "branch_id": branch,
        "base_revision_id": revision, "status": "clean", "change_count": 0,
        "draft_version": 0, "draft_schema_version": "run_working_draft_v1",
        "changes_json": "[]",
    })


@pytest.fixture(scope="module")
def template(tmp_path_factory):
    path = tmp_path_factory.mktemp("restore-inventory") / "template.db"
    engine = create_sqlite_engine(DatabaseSettings(
        url=f"sqlite:///{path}", new_run_saved_storage="v1",
    ))
    repository = SimulationPersistenceRepository(
        engine=engine, session_factory=create_session_factory(engine),
    )
    try:
        repository.bootstrap_schema()
    finally:
        engine.dispose()
    with closing(sqlite3.connect(path)) as connection:
        _seed_run(connection, "A")
        _seed_run(connection, "B")
        connection.commit()
    return path


@pytest.fixture
def database(template, tmp_path):
    path = tmp_path / "inventory.db"
    with closing(sqlite3.connect(template.as_uri() + "?mode=ro", uri=True)) as source:
        connection = sqlite3.connect(path, isolation_level=None)
        source.backup(connection)
    connection.execute("PRAGMA journal_mode=WAL")
    try:
        yield connection, path
    finally:
        connection.close()


def _read(connection, run_id: str = "A"):
    connection.execute("BEGIN")
    try:
        return read_run_restore_inventory(connection, run_id)
    finally:
        connection.rollback()


def _table(inventory, name: str):
    return next(row for row in inventory.to_dict()["tables"] if row["table"] == name)


def _codes(inventory):
    return {row["code"] for row in inventory.to_dict()["blockers"]}


def _cold_payload(run_id: str, command_id: str = "import"):
    return {
        "schema_version": "run_branch_archive_restore_receipt.v1",
        "command_id": command_id, "archive_digest": "a" * 64,
        "preview_fingerprint": "b" * 64, "run_id": run_id,
        "display_name": f"Run {run_id}", "selected_branch_id": f"{run_id}.branch",
        "saved_head_revision_id": f"{run_id}.saved", "viewer_branch_id": f"{run_id}.branch",
        "restored_branch_ids": [f"{run_id}.branch"],
        "restored_revision_ids": [f"{run_id}.saved"],
    }


def _copy_payload():
    value = _cold_payload("B", "copy")
    branches = value.pop("restored_branch_ids")
    revisions = value.pop("restored_revision_ids")
    value.update({
        "schema_version": "run_archive_metadata_copy_receipt.v1",
        "created_at": "2026-12-11 12:00:00", "source_archive_digest": "c" * 64,
        "source_run_id": "A", "plan_fingerprint": "d" * 64,
        "source_canonical_digest": "e" * 64, "origin_manifest_digest": "f" * 64,
        "boundary_revision_id": "B.saved", "boundary_audit_id": "B.copy-audit",
        "copied_branch_ids": branches, "copied_revision_ids": revisions,
    })
    return value


def _receipt(connection, payload: dict):
    _insert(connection, "run_branch_archive_receipts", {
        "command_id": payload["command_id"], "request_fingerprint": "1" * 64,
        "archive_digest": "a" * 64,
        "preview_fingerprint": "b" * 64,
        "operator_label": "inventory test", "audit_reason": "physical ownership",
        "result_json": json.dumps(payload),
        "created_at": "2026-12-12 08:00:00",
    })


def _copy_receipt(connection):
    _insert(connection, "branch_revision_audit_events", {
        "audit_event_id": "B.copy-audit", "run_id": "B", "branch_id": "B.branch",
        "saved_revision_id": "B.saved", "event_kind": "archive_copy_created", "payload_json": "{}",
    })
    _receipt(connection, _copy_payload())


def test_complete_production_schema_is_read_only_and_compact(database):
    connection, _path = database
    before_changes = connection.total_changes
    write_actions = {
        sqlite3.SQLITE_INSERT, sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE,
        sqlite3.SQLITE_CREATE_TABLE, sqlite3.SQLITE_DROP_TABLE, sqlite3.SQLITE_ALTER_TABLE,
        sqlite3.SQLITE_CREATE_INDEX, sqlite3.SQLITE_DROP_INDEX,
        sqlite3.SQLITE_CREATE_TRIGGER, sqlite3.SQLITE_DROP_TRIGGER,
    }

    def authorise(action, *_arguments):
        return sqlite3.SQLITE_DENY if action in write_actions else sqlite3.SQLITE_OK

    connection.set_authorizer(authorise)
    try:
        connection.execute("BEGIN")
        inventory = read_run_restore_inventory(connection, "A")
        assert connection.in_transaction
        assert inventory.coverage_complete, inventory.to_dict()["blockers"]
        assert inventory.target_exists
        assert connection.total_changes == before_changes
        assert len(TABLE_COLUMNS) == 112
        assert _table(inventory, "branch_saved_revisions")["row_count"] == 1
        assert "rows" not in _table(inventory, "branch_saved_revisions")
        detached = inventory.to_dict()
        detached["tables"].clear()
        assert inventory.to_dict()["tables"]
    finally:
        connection.set_authorizer(None)
        connection.rollback()


@pytest.mark.parametrize("sql", [
    "UPDATE branch_working_drafts SET draft_version=1 WHERE run_id='A'",
    "UPDATE branch_working_drafts SET changes_json='[{\"kind\":\"future\"}]' WHERE run_id='A'",
    "INSERT INTO run_follows VALUES ('A','player','p1',1)",
    "INSERT INTO run_notification_states VALUES ('A','A.branch','n1','seen',1)",
    "INSERT INTO run_package_identity_allocators VALUES ('A',17)",
])
def test_every_target_draft_preference_and_allocator_change_binds(database, sql):
    connection, _path = database
    before = _read(connection)
    connection.execute(sql)
    after = _read(connection)
    assert after.coverage_complete
    assert after.fingerprint != before.fingerprint


def test_unrelated_copy_source_provenance_never_becomes_target_ownership(database):
    connection, _path = database
    before = _read(connection)
    _copy_receipt(connection)
    connection.execute("INSERT INTO run_follows VALUES ('B','player','p1',1)")
    after = _read(connection)
    assert after.coverage_complete, after.to_dict()["blockers"]
    assert after.fingerprint == before.fingerprint
    assert _table(after, "run_branch_archive_receipts")["row_count"] == 0
    assert after.to_dict()["global_state"]["fingerprint"] != before.to_dict()["global_state"]["fingerprint"]
    own_b = _read(connection, "B")
    assert _table(own_b, "run_branch_archive_receipts")["row_count"] == 1


def test_cold_receipt_owner_is_its_typed_target_run(database):
    connection, _path = database
    before = _read(connection)
    _receipt(connection, _cold_payload("A"))
    after = _read(connection)
    assert after.coverage_complete
    assert after.fingerprint != before.fingerprint
    assert _table(after, "run_branch_archive_receipts")["row_count"] == 1


def test_known_copy_schema_cannot_claim_another_runs_roster(database):
    connection, _path = database
    _copy_receipt(connection)
    before = _read(connection)
    payload = _copy_payload()
    payload.update(run_id="A", source_run_id="an-inert-historical-source")
    connection.execute(
        "UPDATE run_branch_archive_receipts SET result_json=? WHERE command_id='copy'",
        (json.dumps(payload),),
    )
    after = _read(connection)
    assert not after.coverage_complete
    assert "unknown_archive_receipt_ownership" in _codes(after)
    assert _table(after, "run_branch_archive_receipts")["row_count"] == 0
    assert after.fingerprint != before.fingerprint


@pytest.mark.parametrize("mutation", [
    {"schema_version": "future_receipt.v9"},
    {"schema_version": ["run_branch_archive_restore_receipt.v1"]},
    {"future_owner": "A"},
    {"archive_digest": "2" * 64},
    {"run_id": False},
    {"restored_revision_ids": ["missing"]},
])
def test_unknown_or_contradictory_global_receipt_blocks_coverage(database, mutation):
    connection, _path = database
    before = _read(connection)
    payload = _cold_payload("B")
    payload.update(mutation)
    _receipt(connection, payload)
    after = _read(connection)
    assert not after.coverage_complete
    assert "unknown_archive_receipt_ownership" in _codes(after)
    assert after.fingerprint != before.fingerprint


@pytest.mark.parametrize("raw", [
    "{invalid-json",
    "[" * (sys.getrecursionlimit() + 1) + "0" + "]" * (sys.getrecursionlimit() + 1),
])
def test_corrupt_or_over_nested_archive_receipt_has_explicit_incomplete_coverage(database, raw):
    connection, _path = database
    _receipt(connection, _cold_payload("B"))
    before = _read(connection)
    connection.execute("UPDATE run_branch_archive_receipts SET result_json=?", (raw,))
    after = _read(connection)
    assert not after.coverage_complete
    assert "unknown_archive_receipt_ownership" in _codes(after)
    assert after.fingerprint != before.fingerprint


def test_product_run_id_commands_are_scoped_but_globally_reserved(database):
    connection, _path = database
    before = _read(connection)
    _insert(connection, "official_branch_selection_commands", {
        "command_id": "selection", "product_run_id": "B",
        "request_fingerprint": "a" * 64, "target_branch_id": "B.branch",
        "result_official_branch_id": "B.branch", "audit_reason": "selection",
    })
    unrelated = _read(connection)
    assert unrelated.coverage_complete
    assert unrelated.fingerprint == before.fingerprint
    assert unrelated.to_dict()["global_state"]["fingerprint"] != before.to_dict()["global_state"]["fingerprint"]
    connection.execute(
        "UPDATE official_branch_selection_commands SET product_run_id='A',"
        "target_branch_id='A.branch',result_official_branch_id='A.branch'",
    )
    assert _read(connection).fingerprint != before.fingerprint


def test_tasks_are_owned_but_execution_lease_is_global(database):
    connection, _path = database
    before = _read(connection)
    _insert(connection, "full_simulation_execution_leases", {
        "lease_scope": "database", "owner_token": "owner",
        "run_id": "A", "branch_id": "A.branch", "command_id": "task",
        "expires_at_unix": 1,
    })
    leased = _read(connection)
    assert leased.fingerprint == before.fingerprint
    assert leased.to_dict()["global_state"]["execution_leases"]["rows"]
    _insert(connection, "full_simulation_tasks", {
        "task_id": "task", "run_id": "A", "branch_id": "A.branch",
        "parent_command_id": "parent", "start_request_id": "start",
        "payload_json": '{"status":"stopped"}', "payload_fingerprint": "a" * 64,
    })
    tasked = _read(connection)
    assert tasked.coverage_complete
    assert tasked.fingerprint != leased.fingerprint


@pytest.mark.parametrize("sql", [
    "UPDATE runs SET official_branch_id='A.branch' WHERE run_id='B'",
    "UPDATE run_branches SET saved_head_revision_id='A.saved' WHERE run_id='B'",
    "UPDATE run_branches SET forked_from_branch_id='A.branch' WHERE run_id='B'",
    "UPDATE run_branches SET forked_from_saved_revision_id='A.saved' WHERE run_id='B'",
    "UPDATE branch_saved_revisions SET parent_revision_id='A.saved' WHERE run_id='B'",
    "UPDATE branch_working_drafts SET base_revision_id='A.saved' WHERE run_id='B'",
])
def test_fk_less_incoming_reference_is_not_silently_owned_or_ignored(database, sql):
    connection, _path = database
    before = _read(connection)
    connection.execute(sql)
    after = _read(connection)
    assert not after.coverage_complete
    assert "incoming_cross_run_reference" in _codes(after)
    assert after.to_dict()["dependencies"]
    assert after.fingerprint != before.fingerprint


def _legacy_run(connection, identity: str, **relations):
    _insert(connection, "simulation_runs", {
        "run_id": identity, "season": 2000, "seed": 1,
        "source_type": "fresh_seed", **relations,
    })


def test_legacy_connected_ancestor_child_and_rollover_scope_is_incomplete(database):
    connection, _path = database
    _legacy_run(connection, "ancestor")
    _legacy_run(connection, "mapped", parent_run_id="ancestor")
    _legacy_run(connection, "descendant", source_rollover_run_id="mapped")
    _insert(connection, "legacy_simulation_run_mappings", {
        "simulation_run_id": "mapped", "run_id": "A",
        "mapping_kind": "legacy_single_attempt", "metadata_json": "{}",
    })
    result = _read(connection)
    assert not result.coverage_complete
    graph = next(row for row in result.to_dict()["dependencies"] if row["table"] == "simulation_runs")
    assert graph["row_count"] == 3
    assert "legacy_or_mixed_namespace" in _codes(result)


def test_same_string_in_unmapped_legacy_namespace_is_not_product_ownership(database):
    connection, _path = database
    _insert(connection, "season_state", {
        "run_id": "A", "season": 2000, "next_event_index": 0,
        "ordered_events_json": "[]", "completed_event_ids_json": "[]",
    })
    result = _read(connection)
    assert not result.coverage_complete
    assert all(row["table"] != "season_state" for row in result.to_dict()["tables"])
    assert any(row["table"] == "season_state" for row in result.to_dict()["dependencies"])


@pytest.mark.parametrize("sql,code", [
    ("CREATE TABLE future_state (run_id TEXT, payload BLOB)", "unknown_schema_object"),
    ("ALTER TABLE run_follows ADD COLUMN future_run_id TEXT", "unknown_or_missing_columns"),
    ("CREATE INDEX future_index ON run_follows(subject_id)", "unknown_schema_object"),
    ("CREATE VIEW future_view AS SELECT * FROM runs", "unknown_schema_object"),
    ("CREATE TRIGGER future_trigger BEFORE DELETE ON runs BEGIN SELECT 1; END", "unknown_schema_object"),
    ("DROP TABLE run_notification_states", "missing_schema_object"),
    (
        "DROP TRIGGER saved_revision_nodes_no_update;"
        "CREATE TRIGGER saved_revision_nodes_no_update BEFORE UPDATE ON saved_revision_nodes BEGIN SELECT 1; END",
        "changed_schema_object",
    ),
])
def test_unknown_missing_or_rewritten_persistent_schema_is_incomplete(database, sql, code):
    connection, _path = database
    before = _read(connection)
    connection.executescript(sql)
    after = _read(connection)
    assert not after.coverage_complete
    assert code in _codes(after)
    assert after.fingerprint != before.fingerprint


def test_temp_shadow_cannot_change_main_snapshot_inventory(database):
    connection, _path = database
    before = _read(connection)
    connection.execute("CREATE TEMP TABLE runs AS SELECT * FROM main.runs WHERE 0")
    assert _read(connection).to_dict() == before.to_dict()


def test_explicit_read_snapshot_survives_concurrent_wal_commit(database):
    connection, path = database
    connection.execute("BEGIN")
    try:
        before = read_run_restore_inventory(connection, "A")
        with closing(sqlite3.connect(path)) as writer:
            writer.execute("UPDATE branch_working_drafts SET draft_version=3 WHERE run_id='A'")
            writer.commit()
        assert read_run_restore_inventory(connection, "A").fingerprint == before.fingerprint
    finally:
        connection.rollback()
    assert _read(connection).fingerprint != before.fingerprint


def test_plain_sqlite_types_and_row_order_have_exact_deterministic_hashes(database):
    connection, _path = database
    integer, real, text, blob, null = connection.execute(
        "SELECT 1, 1.0, 'same', X'73616D65', NULL"
    ).fetchone()
    values = [integer, real, text, blob, null]
    hashes = {
        RawTable("typed", ("value",), ((value,),)).evidence("test")["rows_fingerprint"]
        for value in values
    }
    assert len(hashes) == 5
    forward = RawTable("typed", ("value",), tuple((value,) for value in values))
    reverse = RawTable("typed", ("value",), tuple((value,) for value in reversed(values)))
    assert forward.evidence("test") == reverse.evidence("test")


def test_physical_saved_storage_and_blob_bytes_are_bound_without_decoding(database):
    connection, _path = database
    before = _read(connection)
    _insert(connection, "run_saved_storage_formats", {"run_id": "A", "storage_format": SAVED_V2_FORMAT})
    _insert(connection, "saved_revision_nodes", {
        "run_id": "A", "digest": "b" * 64, "body": b"physical\x00node",
    })
    connection.execute(
        "UPDATE branch_saved_revisions SET payload_json=? WHERE run_id='A'",
        (b"opaque\x00physical-envelope",),
    )
    after = _read(connection)
    assert after.coverage_complete
    assert after.fingerprint != before.fingerprint
    assert _table(after, "saved_revision_nodes")["row_count"] == 1
    assert "physical" not in json.dumps(after.to_dict())


def test_read_transaction_and_cooperative_cancellation_are_enforced(database):
    connection, _path = database
    with pytest.raises(RunRestoreInventoryError) as missing:
        read_run_restore_inventory(connection, "A")
    assert missing.value.code == "read_transaction_required"
    changes = connection.total_changes
    connection.execute("BEGIN")

    def cancelled():
        raise RuntimeError("cancelled inventory")

    try:
        with pytest.raises(RuntimeError, match="cancelled inventory"):
            read_run_restore_inventory(connection, "A", check=cancelled)
        assert connection.in_transaction
        assert connection.total_changes == changes
    finally:
        connection.rollback()
