"""Real metadata Run state for selective replacement/return integration.

No match is simulated. A has an older incoming archive, one genuinely newer
Viewer Save, a dirty Draft and preferences. B is a genuine independently copied
Run whose immutable receipt names A only as its source.
"""

from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.domain.run_branch_archive import Archive
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.run_restore_reservations import IDENTITIES, TABLE, declared_objects
from tests.api.test_full_run_archive_api import _full_archive_bytes
from tests.api.test_run_restore_preparation_api import (
    _create_reviewed_state, _delete_database, _stage_viewer,
)
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.support.sqlite_safety_backup import get_json, read_physical_database


def _save_reviewed_viewer(server, run_id, branch_id):
    path = f"/run-containers/{run_id}/branches/{branch_id}/working-draft"
    draft = get_json(server, path)
    assert draft["status"] == "dirty"
    status, saved = _request(
        "POST", server.base_url + path + "/save",
        {"expected_draft_version": draft["draft_version"]},
    )
    assert status == 201, saved


def _newer_target_history(server, raw, fixture):
    incoming = Archive(raw)
    run_id, branch_id = fixture["run_id"], incoming.envelope.selected_branch_id
    _save_reviewed_viewer(server, run_id, branch_id)
    newer_raw, preview = _full_archive_bytes(server, run_id, branch_id)
    assert len(preview["history"]) == 2
    assert preview["audit_event_count"] == 1
    assert preview["selected_head_revision_id"] != incoming.envelope.selected_head_revision_id
    _stage_viewer(server, run_id, branch_id, branch_id)
    fixture["branch_id"] = branch_id
    fixture["newer_saved_revision_id"] = preview["selected_head_revision_id"]
    return newer_raw


def create_replacement_source(storage, directory):
    database = directory / "source.db"
    with pytest.MonkeyPatch.context() as environment:
        environment.setenv(ENVIRONMENT_VARIABLE, storage)
        with ApiServer(database_url=f"sqlite:///{database}") as server:
            raw, _, fixture = _create_reviewed_state(server, database)
            newer_raw = _newer_target_history(server, raw, fixture)
            fixture["views"] = {
                path: get_json(server, path) for path in fixture["views"]
            }
        server.app.state.runtime.repository._engine.dispose()
    physical, database_bytes = read_physical_database(database), database.read_bytes()
    _delete_database(database)
    return {
        **fixture, "source_database": database, "storage": storage,
        "raw": raw, "newer_raw": newer_raw,
        "physical": physical, "database_bytes": database_bytes,
    }


def raise_fixture_allocator(database, run_id, floor):
    """Author a spent high-water mark, without claiming a Package was applied."""
    with closing(sqlite3.connect(database)) as connection:
        connection.execute(
            "INSERT INTO run_package_identity_allocators(run_id, next_run_local_id) "
            "VALUES (?, ?) ON CONFLICT(run_id) DO UPDATE SET "
            "next_run_local_id=MAX(next_run_local_id, excluded.next_run_local_id)",
            (run_id, floor),
        )
        connection.commit()


def fixture_allocator(database, run_id):
    with closing(sqlite3.connect(database.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        row = connection.execute(
            "SELECT next_run_local_id FROM run_package_identity_allocators WHERE run_id=?",
            (run_id,),
        ).fetchone()
    assert row is not None
    return row[0]


def run_rows(snapshot, run_id, *, excluded=()):
    """Exact raw rows for this deliberately non-legacy fixture's Run namespaces."""
    result = {}
    for table, content in snapshot["tables"].items():
        if table in excluded:
            continue
        if "run_id" not in content["columns"]:
            continue
        owner = content["columns"].index("run_id")
        rows = tuple(row for row in content["rows"] if row[owner] == run_id)
        if rows:
            result[table] = {"columns": content["columns"], "rows": rows}
    return result


def command_row(snapshot, table, command_id):
    content = snapshot["tables"][table]
    command = content["columns"].index("command_id")
    rows = tuple(row for row in content["rows"] if row[command] == command_id)
    assert len(rows) == 1
    return {"columns": content["columns"], "rows": rows}


def source_views(server, fixture, run_id):
    return {
        path: get_json(server, path) for path in fixture["views"]
        if f"/{run_id}/" in path
    }


def assert_incoming_saved_state(server, fixture):
    incoming = Archive(fixture["raw"])
    raw, _ = _full_archive_bytes(server, fixture["run_id"], fixture["branch_id"])
    installed = Archive(raw)
    assert installed.run == incoming.run
    assert installed.branches == incoming.branches
    assert installed.revisions == incoming.revisions
    assert installed.audits == incoming.audits
    assert installed.allocator >= incoming.allocator
    draft_path = f"/run-containers/{fixture['run_id']}/branches/{fixture['branch_id']}/working-draft"
    draft = get_json(server, draft_path)
    assert draft["status"] == "clean"
    assert draft["base_saved_revision_id"] == incoming.envelope.selected_head_revision_id


def assert_immutable_nodes_retained(before, after, run_id):
    table = "saved_revision_nodes"
    previous = run_rows(before, run_id).get(table, {"columns": (), "rows": ()})
    current = run_rows(after, run_id).get(table, {"columns": (), "rows": ()})
    assert previous["columns"] == current["columns"]
    assert set(previous["rows"]) <= set(current["rows"])


def bundle_bytes(directory):
    return {
        str(path.relative_to(directory)): path.read_bytes()
        for path in directory.rglob("*") if path.is_file()
    }


def command_in_fresh_process(database, operation, call, directory):
    root = Path(__file__).resolve().parents[2]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(root / "src")
    code = """
import hashlib, json, os, sys
from pathlib import Path
from beta_engine.application.run_restore_command_service import RunRestoreCommandService
from beta_engine.infrastructure.db.engine import DatabaseSettings, create_sqlite_engine, create_session_factory
from beta_engine.infrastructure.db.repositories import SimulationPersistenceRepository

engine = create_sqlite_engine(DatabaseSettings(url='sqlite:///' + sys.argv[1]))
repository = SimulationPersistenceRepository(engine=engine, session_factory=create_session_factory(engine))
call = json.loads(sys.argv[3])
if call.get('fault_after_delete'):
    from beta_engine.infrastructure.db import run_restore_replacement as replacement
    original_delete = replacement.delete_metadata

    def delete_then_exit(session, run_id, check):
        original_delete(session, run_id, check)
        if Path(session.get_bind().url.database).resolve() != Path(sys.argv[1]).resolve():
            return
        connection = session.connection().connection.driver_connection
        assert connection.in_transaction
        assert connection.execute(
            'SELECT COUNT(*) FROM branch_saved_revisions WHERE run_id=?', (run_id,),
        ).fetchone() == (0,)
        expected = call.get('fault_runtime_digests')
        if expected is not None:
            assert run_id == call['fault_run_id']
            assert connection.execute(
                'SELECT COUNT(*) FROM run_branches WHERE run_id=?', (run_id,),
            ).fetchone() == (0,)
            tables = (
                'initial_world_states', 'player_lifecycle_week_states',
                'player_health_week_states', 'player_sporting_week_states',
                'simulation_slots', 'simulation_event_groups',
                'authoritative_simulation_commands',
            )
            assert set(expected) == set(tables)
            for table in tables:
                cursor = connection.execute(
                    'SELECT * FROM ' + table + ' WHERE run_id=?', (run_id,),
                )
                columns = tuple(item[0] for item in cursor.description)
                rows = tuple(sorted(cursor.fetchall(), key=repr))
                assert rows, table
                actual = hashlib.sha256(repr((columns, rows)).encode('utf-8')).hexdigest()
                assert actual == expected[table], table
        os._exit(73)

    replacement.delete_metadata = delete_then_exit

result = getattr(RunRestoreCommandService(repository), call['method'])(
    Path(sys.argv[2]), **call['kwargs'],
)
engine.dispose()
print(json.dumps(result, sort_keys=True))
"""
    completed = subprocess.run(
        [sys.executable, "-c", code, str(database), str(operation), json.dumps(call)],
        cwd=directory, env=environment, check=True, capture_output=True,
        text=True, timeout=60,
    )
    return json.loads(completed.stdout)


def _physical_identity_keys(snapshot, run_id):
    keys = set()
    for table, primary_key in IDENTITIES.items():
        content = snapshot["tables"][table]
        owner = content["columns"].index("run_id")
        identity = content["columns"].index(primary_key)
        keys.update(
            (table, row[identity], run_id)
            for row in content["rows"] if row[owner] == run_id
        )
    return keys


def _reserved_identity_keys(snapshot, run_id):
    content = snapshot["tables"].get(TABLE)
    if content is None:
        return set()
    records = (dict(zip(content["columns"], row)) for row in content["rows"])
    return {
        (row["namespace"], row["identity"], row["run_id"])
        for row in records if row["run_id"] == run_id
    }


def assert_spent_identity_union(before, after, run_id):
    expected = _reserved_identity_keys(before, run_id)
    expected |= _physical_identity_keys(before, run_id)
    expected |= _physical_identity_keys(after, run_id)
    assert _reserved_identity_keys(after, run_id) == expected
    return expected


def assert_only_declared_reservation_schema_added(before, after):
    declared = declared_objects()
    autoindex = ("index", "sqlite_autoindex_" + TABLE + "_1")
    expected = set(declared) | {autoindex}
    actual = {(row[0], row[1]): row for row in after["schema"] if (row[0], row[1]) in expected}
    assert set(actual) == expected
    assert len(declared) == 25  # One table and four guards for each of six namespaces.
    for key, ddl in declared.items():
        assert actual[key][4] == ddl
    assert actual[autoindex][2] == TABLE
    assert actual[autoindex][4] is None
    original = tuple(row for row in before["schema"] if (row[0], row[1]) not in expected)
    remaining = tuple(row for row in after["schema"] if (row[0], row[1]) not in expected)
    assert remaining == original
