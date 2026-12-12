"""Prepared recovery binds real HTTP state without replacing either Run."""

from __future__ import annotations

import hashlib
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.application.run_restore_preparation_service import (
    PrepareRunRestoreRequest,
    load_run_restore_preparation,
    prepare_run_restore,
)
from beta_engine.infrastructure.db.run_restore_inventory import read_run_restore_inventory
from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.sqlite_safety_backup import (
    SqliteSnapshotDescriptor,
    restore_sqlite_safety_backup,
)
from tests.api.test_full_run_archive_api import _full_archive_bytes, create_branch
from tests.api.test_saved_revision_history_api import ApiServer, _create_run, _request
from tests.support.run_archive_copy_http import copy_confirm, copy_preview
from tests.support.run_branch_archive_http import ColdApiServer
from tests.support.sqlite_safety_backup import get_json, read_physical_database

pytestmark = pytest.mark.pr_critical


def _inventory(path, run_id):
    with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
        connection.execute("BEGIN")
        connection.execute("SELECT COUNT(*) FROM sqlite_schema").fetchone()
        before_changes = connection.total_changes
        result = read_run_restore_inventory(connection, run_id)
        assert connection.in_transaction
        assert connection.total_changes == before_changes == 0
        return result


def _follow(server, run_id, enabled):
    status, payload = _request(
        "PUT", server.base_url + f"/admin/runs/{run_id}/follows/country/CZE",
        {"alerts_enabled": enabled},
    )
    assert status == 200, payload


def _stage_viewer(server, run_id, branch_id, viewer):
    path = f"/run-containers/{run_id}/branches/{branch_id}/working-draft"
    draft = get_json(server, path)
    status, result = _request(
        "PUT", server.base_url + path + "/viewer-branch",
        {"viewer_branch_id": viewer, "expected_draft_version": draft["draft_version"]},
    )
    assert status == 200, result
    assert result["status"] == "dirty"
    assert result["change_count"] == 1
    return path


def _create_reviewed_state(server, database):
    run_id, branch_id, revision = _create_run(server, display_name="Recovery target A")
    fork = create_branch(server, run_id, branch_id, revision)
    raw, source_preview = _full_archive_bytes(server, run_id, branch_id)
    assert len(source_preview["branches"]) == 2
    original = _inventory(database, run_id)

    preview = copy_preview(server, raw, command_id="recovery-foreign-copy")
    status, receipt = copy_confirm(server, raw, preview)
    assert status == 201, receipt
    other_run = receipt["run_id"]
    assert other_run != run_id
    assert receipt["source_run_id"] == run_id
    assert _inventory(database, run_id).fingerprint == original.fingerprint

    _follow(server, other_run, False)
    assert _inventory(database, run_id).fingerprint == original.fingerprint
    draft_path = _stage_viewer(server, run_id, branch_id, fork)
    changed_draft = _inventory(database, run_id)
    assert changed_draft.fingerprint != original.fingerprint
    _follow(server, run_id, False)
    reviewed = _inventory(database, run_id)
    assert reviewed.fingerprint != changed_draft.fingerprint
    assert reviewed.coverage_complete, reviewed.to_dict()
    paths = [
        draft_path,
        f"/run-containers/{run_id}/branches/{branch_id}/saved-revisions",
        f"/run-containers/{run_id}/branches/{fork}/saved-revisions",
        f"/admin/runs/{run_id}/follows",
        f"/admin/runs/{other_run}/follows",
        f"/run-containers/{other_run}/branches/{receipt['viewer_branch_id']}/saved-revisions",
    ]
    return raw, reviewed, {
        "run_id": run_id, "copy_preview": preview, "copy_receipt": receipt,
        "views": {path: get_json(server, path) for path in paths},
    }


def _delete_database(path):
    for suffix in ("", "-wal", "-shm"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)
    assert not path.exists()


def _load_in_fresh_process(directory, bundle, expected_fingerprint):
    root = Path(__file__).resolve().parents[2]
    environment = os.environ.copy()
    environment["PYTHONPATH"] = str(root / "src")
    code = (
        "import json,sys; from pathlib import Path; "
        "from beta_engine.application.run_restore_preparation_service "
        "import load_run_restore_preparation; "
        "result=load_run_restore_preparation(Path(sys.argv[1]),"
        "expected_fingerprint=sys.argv[2]); "
        "print(json.dumps(result.to_dict(),sort_keys=True))"
    )
    completed = subprocess.run(
        [sys.executable, "-c", code, str(bundle), expected_fingerprint],
        cwd=directory, env=environment, check=True, capture_output=True,
        text=True, timeout=60,
    )
    return json.loads(completed.stdout)


@pytest.mark.parametrize("storage", ("v1", "saved_v2"))
def test_preparation_binds_actual_dirty_target_and_reopens_without_source(
    tmp_path, monkeypatch, storage,
):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, storage)
    database = tmp_path / "source.db"
    operation = tmp_path / "preparation"
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        raw, reviewed, fixture = _create_reviewed_state(server, database)
        before = read_physical_database(database)
        prepared = prepare_run_restore(
            PrepareRunRestoreRequest(raw, fixture["run_id"]), database, operation,
        )
        wire = prepared.to_dict()
        assert read_physical_database(database) == before
        # The target inventory and backup bytes describe the same SQLite boundary.
        assert _inventory(operation / "backup" / "engine.db", fixture["run_id"]).to_dict() == reviewed.to_dict()
        assert wire["schema_version"] == "run_restore_preparation.v1"
        assert wire["preparation_status"] == "prepared"
        assert wire["target_run_id"] == fixture["run_id"]
        assert wire["target_inventory"] == reviewed.to_dict()
        assert wire["target_inventory_fingerprint"] == reviewed.fingerprint
        assert wire["verification"]["independent_restore_verified"] is True
        assert wire["verification"]["inventory_from_verified_restore"] is True
        assert wire["can_replace"] is False
        assert wire["selective_run_rollback"] is False
        assert wire["source"]["archive_size_bytes"] == len(raw)
        assert wire["source"]["archive_digest"] == hashlib.sha256(raw).hexdigest()
        assert (operation / "source.sqbranch").read_bytes() == raw
        _follow(server, fixture["run_id"], True)
        assert _inventory(database, fixture["run_id"]).fingerprint != reviewed.fingerprint
        # Reloading retains the reviewed state; it never silently adopts a changed target.
        assert load_run_restore_preparation(
            operation, expected_fingerprint=prepared.fingerprint,
        ).to_dict() == wire
    server.app.state.runtime.repository._engine.dispose()
    _delete_database(database)

    transported = tmp_path / "transported"
    shutil.copytree(operation, transported)
    shutil.rmtree(operation)
    independent_directory = tmp_path / "fresh-process"
    independent_directory.mkdir()
    assert _load_in_fresh_process(
        independent_directory, transported, prepared.fingerprint,
    ) == wire
    assert not operation.exists() and not database.exists()
    assert read_physical_database(transported / "backup" / "engine.db") == before

    destination = tmp_path / "independent-restore"
    descriptor = SqliteSnapshotDescriptor.from_dict(wire["backup"]["descriptor"])
    restore_sqlite_safety_backup(
        transported / "backup" / "engine.db", destination,
        expected_descriptor=descriptor,
    )
    restored = destination / "engine.db"
    assert read_physical_database(restored) == before
    with ColdApiServer(database_url=f"sqlite:///{restored}", directory=independent_directory) as cold:
        opened = read_physical_database(restored)
        for path, expected in fixture["views"].items():
            assert get_json(cold, path) == expected
        assert copy_confirm(cold, raw, fixture["copy_preview"]) == (201, fixture["copy_receipt"])
        assert read_physical_database(restored) == opened
    assert read_physical_database(transported / "backup" / "engine.db") == before
