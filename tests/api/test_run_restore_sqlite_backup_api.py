"""Whole SQLite recovery retains real application state before any bootstrap."""

from __future__ import annotations

import hashlib
import json
import shutil

import pytest

from beta_engine.infrastructure.db.saved_v2_hooks import ENVIRONMENT_VARIABLE
from beta_engine.infrastructure.db.sqlite_safety_backup import (
    DATABASE_FILENAME,
    SqliteSnapshotDescriptor,
    create_sqlite_safety_backup,
    restore_sqlite_safety_backup,
)
from tests.api.test_run_branch_archive_api import export, manual_match
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.run_branch_archive_http import ColdApiServer
from tests.support.sqlite_safety_backup import (
    assert_application_inventory,
    assert_restored_application,
    capture_application_views,
    committed_wal_preference,
    durable_file_hashes,
    prepare_application_database,
    read_physical_database,
)

pytestmark = pytest.mark.pr_critical


def _remove_database(path):
    for suffix in ("", "-wal", "-shm"):
        path.with_name(path.name + suffix).unlink(missing_ok=True)
    assert not path.exists()


def _one_real_match(directory):
    database = directory / "donor.db"
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        run_id, branch_id, played, _ = manual_match(server)
        raw, preview = export(server, run_id, branch_id)
        assert len(preview["history"]) == 2
    server.app.state.runtime.repository._engine.dispose()
    _remove_database(database)
    return raw, played["stored_replay"]


def _check_snapshot_descriptor(descriptor, snapshot, before):
    wire = descriptor.to_dict()
    assert wire["format"] == "squash_engine_sqlite_safety_snapshot.v1"
    assert wire["scope"] == "whole_sqlite_database"
    assert wire["database_file"] == DATABASE_FILENAME
    assert wire["physical_verified"] is True
    assert wire["durability"]["file_fsynced"] is True
    assert descriptor.size_bytes == snapshot.stat().st_size
    assert descriptor.sha256 == hashlib.sha256(snapshot.read_bytes()).hexdigest()
    assert wire["sqlite"]["table_row_counts"] == {
        name: len(table["rows"]) for name, table in before["tables"].items()
    }
    assert read_physical_database(snapshot) == before
    assert {path.name for path in snapshot.parent.iterdir()} == {DATABASE_FILENAME}
    return wire


def _snapshot_live_application(directory, raw, storage):
    database = directory / "source.db"
    snapshot_directory = directory / "snapshot"
    with ApiServer(database_url=f"sqlite:///{database}") as server:
        fixture = prepare_application_database(server, raw, database)
        with committed_wal_preference(server, database, fixture["other_run_id"]):
            observed = capture_application_views(server, fixture)
            before = read_physical_database(database)
            assert_application_inventory(before, storage)
            original_files = durable_file_hashes(database)
            descriptor = create_sqlite_safety_backup(database, snapshot_directory)
            assert durable_file_hashes(database) == original_files
            assert read_physical_database(database) == before
            snapshot = snapshot_directory / DATABASE_FILENAME
            wire = _check_snapshot_descriptor(descriptor, snapshot, before)
    server.app.state.runtime.repository._engine.dispose()
    _remove_database(database)
    return snapshot, wire, before, fixture, observed


def _transport_artifact(directory, snapshot, descriptor):
    transport = directory / "transported"
    transport.mkdir()
    moved = transport / "renamed-snapshot.sqlite"
    shutil.copyfile(snapshot, moved)
    evidence = transport / "descriptor.json"
    evidence.write_text(json.dumps(descriptor, sort_keys=True), encoding="utf-8")
    shutil.rmtree(snapshot.parent)
    expected = SqliteSnapshotDescriptor.from_dict(json.loads(evidence.read_text(encoding="utf-8")))
    assert expected.to_dict() == descriptor
    assert not snapshot.exists()
    return moved, expected


@pytest.mark.parametrize("storage", ("v1", "saved_v2"))
def test_whole_sqlite_snapshot_restores_real_app_without_source(tmp_path, monkeypatch, storage):
    monkeypatch.setenv(ENVIRONMENT_VARIABLE, storage)
    raw, replay = _one_real_match(tmp_path)
    snapshot, wire, before, fixture, observed = _snapshot_live_application(tmp_path, raw, storage)
    transported, expected = _transport_artifact(tmp_path, snapshot, wire)
    destination = tmp_path / "isolated-restore"
    restored = restore_sqlite_safety_backup(
        transported, destination, expected_descriptor=expected,
    )
    restored_file = destination / DATABASE_FILENAME
    # Raw SQL first: application bootstrap/migrations cannot conceal missing data.
    assert read_physical_database(restored_file) == before
    assert restored.sha256 == expected.sha256
    assert restored.size_bytes == expected.size_bytes
    assert restored.physical_verified is True
    assert restored.facts == expected.facts
    assert {path.name for path in destination.iterdir()} == {DATABASE_FILENAME}
    cold_working_directory = tmp_path / "empty-process-directory"
    cold_working_directory.mkdir()
    with ColdApiServer(
        database_url=f"sqlite:///{restored_file}", directory=cold_working_directory,
    ) as cold:
        before_reads = read_physical_database(restored_file)
        assert_restored_application(cold, fixture, observed, replay)
        assert read_physical_database(restored_file) == before_reads
    assert hashlib.sha256(transported.read_bytes()).hexdigest() == expected.sha256
    assert not (tmp_path / "source.db").exists()
    assert not (tmp_path / "donor.db").exists()
