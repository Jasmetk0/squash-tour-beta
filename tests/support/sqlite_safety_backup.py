"""Real HTTP fixtures and raw SQLite evidence for whole-database recovery."""

from __future__ import annotations

import hashlib
import sqlite3
import time
from contextlib import closing, contextmanager

from beta_engine.domain.run_branch_archive import Archive
from tests.api.test_full_run_archive_api import create_branch
from tests.api.test_run_branch_archive_api import confirm, upload_preview
from tests.api.test_saved_revision_history_api import _create_run, _request
from tests.application.test_full_simulation_http_flow import reviewed_command


def get_json(server, path):
    status, payload = _request("GET", server.base_url + path)
    assert status == 200, payload
    return payload


def read_physical_database(path):
    """Read persisted schema and every raw row, with no ORM/UDF/bootstrap."""
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as db:
        db.execute("BEGIN")
        schema = tuple(db.execute(
            "SELECT type, name, tbl_name, rootpage, sql "
            "FROM sqlite_schema ORDER BY type, name"
        ))
        tables = {}
        for (name,) in db.execute(
            "SELECT name FROM sqlite_schema WHERE type='table' ORDER BY name"
        ).fetchall():
            quoted = '"' + name.replace('"', '""') + '"'
            cursor = db.execute("SELECT * FROM " + quoted)
            tables[name] = {
                "columns": tuple(column[0] for column in cursor.description),
                "rows": tuple(sorted(cursor.fetchall(), key=repr)),
            }
        return {
            "schema": schema,
            "tables": tables,
            "pragmas": {
                name: db.execute("PRAGMA " + name).fetchone()[0]
                for name in ("user_version", "application_id", "page_size")
            },
        }


def table_column(snapshot, table, column):
    values = snapshot["tables"][table]
    index = values["columns"].index(column)
    return tuple(row[index] for row in values["rows"])


def durable_file_hashes(path):
    """SHM read marks are volatile; the database and committed WAL are not."""
    return {
        suffix: hashlib.sha256(path.with_name(path.name + suffix).read_bytes()).hexdigest()
        for suffix in ("", "-wal")
    }


def assert_application_inventory(snapshot, storage):
    tables = snapshot["tables"]
    expected_counts = {
        "runs": 2,
        "run_branches": 3,
        "branch_saved_revisions": 3,
        "branch_working_drafts": 3,
        "run_branch_archive_receipts": 1,
        "run_follows": 2,
        "full_simulation_tasks": 1,
        "full_simulation_execution_leases": 0,
        "simulation_slots": 1,
        "simulation_event_groups": 1,
    }
    for table, count in expected_counts.items():
        assert len(tables[table]["rows"]) == count, table
    assert "dirty" in table_column(snapshot, "branch_working_drafts", "status")
    payloads = table_column(snapshot, "branch_saved_revisions", "payload_json")
    formats = tables["run_saved_storage_formats"]["rows"]
    nodes = tables["saved_revision_nodes"]["rows"]
    if storage == "saved_v2":
        assert len(formats) == 2
        assert nodes
        assert all(payload.startswith('{"saved_v2":') for payload in payloads)
        assert set(table_column(snapshot, "saved_revision_nodes", "run_id")) == set(
            table_column(snapshot, "runs", "run_id")
        )
    else:
        assert not formats
        assert not nodes
        assert all(not payload.startswith('{"saved_v2":') for payload in payloads)


def _wait_for_stopped_task(server, path):
    deadline = time.monotonic() + 30
    while time.monotonic() < deadline:
        task = get_json(server, path)["tasks"][0]
        observed = (task["state"], task["desired_state"], task["heartbeat_health"])
        if observed == ("stopped", "stopped", "inactive"):
            return task
        time.sleep(0.05)
    raise AssertionError(task)


def stop_real_task(server, run_id, branch_id):
    """Start/stop the real worker; never invent a Task or sporting outcome."""
    scope = f"/admin/runs/{run_id}/branches/{branch_id}/authoritative-simulation"
    command = reviewed_command(server, {"scope": scope}, command_id="backup-task")
    start = {"request_id": "backup-task-start", "command": command}
    status, ack = _request("POST", server.base_url + scope + "/full-simulation/tasks", start)
    assert status == 202, ack
    control = {
        "control_command_id": "backup-task-stop",
        "target_command_id": command["command_id"],
        "action": "stop",
        "operator_label": "Backup acceptance",
        "audit_reason": "Stop at the real transaction boundary before the snapshot",
    }
    status, stopped = _request(
        "POST", server.base_url + scope + "/full-simulation/control", control,
    )
    assert status == 200, stopped
    path = scope + "/full-simulation/tasks/" + ack["task_id"]
    task = _wait_for_stopped_task(server, path)
    assert task["progress_evidence"]["kind"] == "terminal_frozen"
    assert task["original_command"]["command_id"] == command["command_id"]
    assert task["events"][0]["state"] == "queued"
    assert task["events"][-1]["state"] == "stopped"
    assert _request("POST", server.base_url + scope + "/full-simulation/tasks", start) == (202, ack)
    return path


def _dirty_other_run(server):
    run_id, branch_id, root = _create_run(server, display_name="Second Run with unsaved choice")
    fork = create_branch(server, run_id, branch_id, root)
    path = f"/run-containers/{run_id}/branches/{branch_id}/working-draft"
    draft = get_json(server, path)
    status, staged = _request("PUT", server.base_url + path + "/viewer-branch", {
        "viewer_branch_id": fork,
        "expected_draft_version": draft["draft_version"],
    })
    assert status == 200, staged
    assert staged["status"] == "dirty"
    assert staged["change_count"] == 1
    assert staged["base_saved_revision_id"] == root
    return run_id, branch_id, fork


def _expected_sporting_activity_conflict(archive):
    # The pre-existing recovery projection accepts Viewer-selection Saves.
    # Keep its exact rejection of this valid sporting Save across recovery.
    [audit] = archive.audits
    [revision] = [
        item for item in archive.revisions if item.revision_id == audit.saved_revision_id
    ]
    assert audit.event_kind == "saved_revision_created"
    assert revision.kind == "authoritative_simulation"
    return 409, {"detail": {
        "code": "saved_revision_recovery_activity_conflict",
        "message": (
            f"save audit event {audit.audit_event_id!r} points to "
            "an incompatible Saved Revision kind"
        ),
    }}


def prepare_application_database(server, raw, database):
    archive = Archive(raw)
    preview = upload_preview(server, raw)
    status, receipt = confirm(server, raw, preview, command_id="backup-import")
    assert status == 201, receipt
    run_id, branch_id = archive.run.run_id, archive.envelope.selected_branch_id
    before_task = read_physical_database(database)["tables"]
    task_path = stop_real_task(server, run_id, branch_id)
    after_task = read_physical_database(database)["tables"]
    for table in ("branch_saved_revisions", "simulation_slots", "simulation_event_groups"):
        assert after_task[table] == before_task[table], table
    other_run, other_branch, fork = _dirty_other_run(server)
    follows = f"/admin/runs/{run_id}/follows"
    status, preference = _request(
        "PUT", server.base_url + follows + "/player/P-A", {"alerts_enabled": False},
    )
    assert status == 200, preference
    manual_root = f"/run-containers/{run_id}/branches/{branch_id}"
    other_root = f"/run-containers/{other_run}/branches/"
    paths = [
        manual_root + "/saved-revisions",
        other_root + other_branch + "/saved-revision-recovery-activity",
        other_root + other_branch + "/saved-revisions",
        other_root + fork + "/saved-revisions",
        other_root + other_branch + "/working-draft",
        follows,
        f"/admin/runs/{other_run}/follows",
        task_path,
    ]
    return {
        "raw": raw, "preview": preview, "receipt": receipt,
        "run_id": run_id, "branch_id": branch_id, "other_run_id": other_run,
        "paths": paths,
        "sporting_activity_path": manual_root + "/saved-revision-recovery-activity",
        "sporting_activity_response": _expected_sporting_activity_conflict(archive),
    }


@contextmanager
def committed_wal_preference(server, source, run_id):
    """Keep the final real preference commit out of the main database file."""
    with closing(sqlite3.connect(source, isolation_level=None)) as reader:
        assert reader.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()[0] == 0
        reader.execute("BEGIN")
        reader.execute("SELECT COUNT(*) FROM runs").fetchone()
        status, preference = _request(
            "PUT", server.base_url + f"/admin/runs/{run_id}/follows/country/CZE",
            {"alerts_enabled": False},
        )
        assert status == 200, preference
        assert source.with_name(source.name + "-wal").stat().st_size > 32
        with closing(sqlite3.connect(source.resolve().as_uri() + "?immutable=1", uri=True)) as main_only:
            assert main_only.execute(
                "SELECT COUNT(*) FROM run_follows WHERE subject_kind='country' AND subject_id='CZE'"
            ).fetchone()[0] == 0
        try:
            yield
        finally:
            reader.rollback()


def capture_application_views(server, fixture):
    views = {path: get_json(server, path) for path in fixture["paths"]}
    path = fixture["sporting_activity_path"]
    response = _request("GET", server.base_url + path)
    assert response == fixture["sporting_activity_response"]
    views[path] = response
    return views


def assert_restored_application(server, fixture, expected, replay):
    assert capture_application_views(server, fixture) == expected
    root = f"/admin/runs/{fixture['run_id']}/branches/{fixture['branch_id']}/authoritative-simulation"
    assert get_json(server, root + "/match-replay?group_id=standalone-match-group-1") == replay
    assert confirm(server, fixture["raw"], fixture["preview"], command_id="backup-import") == (
        201, fixture["receipt"],
    )
