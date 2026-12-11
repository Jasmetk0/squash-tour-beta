"""Offline Windows preview backup contract tests; no real installed engine needed."""
from __future__ import annotations

import errno
import hashlib
import importlib.util
import json
import os
import shutil
import sqlite3
import zipfile
from pathlib import Path

import pytest

SPEC = importlib.util.spec_from_file_location(
    "backup_launcher", Path(__file__).parents[1] / "desktop" / "launcher.py"
)
launcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(launcher)


@pytest.fixture
def running_data(tmp_path):
    program = tmp_path / "program"
    (program / "config").mkdir(parents=True)
    (program / "config" / "world.json").write_text('{"default":true}', encoding="utf-8")
    (program / "web" / "dist").mkdir(parents=True)
    (program / "web" / "dist" / "index.html").write_text("<html></html>", encoding="utf-8")
    build = {"format": "squash-desktop-preview.v1", "source_commit": "a" * 40}
    (program / "build-info.json").write_text(json.dumps(build), encoding="utf-8")
    data = tmp_path / "user data český"
    with launcher.DataLock(data):
        launcher.prepare_data(program, data, build)
    (data / "config" / "world.json").write_text('{"user":"custom"}', encoding="utf-8")
    with sqlite3.connect(data / "beta_engine.db") as connection:
        connection.execute("CREATE TABLE run_marker (id INTEGER PRIMARY KEY, name TEXT)")
        connection.execute("INSERT INTO run_marker VALUES (1, 'Saved run český')")
        connection.commit()
    (data / "launcher.log").write_text("startup complete", encoding="utf-8")
    return program, data, build


def test_offline_zip_preserves_saved_sqlite_config_and_owner(running_data, tmp_path):
    program, data, build = running_data
    before_db = hashlib.sha256((data / "beta_engine.db").read_bytes()).hexdigest()
    before_config = (data / "config" / "world.json").read_bytes()
    destination = tmp_path / "backups" / "Run český.zip"

    result = launcher.offline_backup(program, data, destination)
    assert result["verified"] is True
    assert result["source_commit"] == build["source_commit"]
    assert result["archive"] == str(destination)
    assert launcher.verify_offline_backup(destination)["verified"] is True
    assert (data / "config" / "world.json").read_bytes() == before_config
    assert hashlib.sha256((data / "beta_engine.db").read_bytes()).hexdigest() == before_db

    with zipfile.ZipFile(destination) as archive:
        entries = set(archive.namelist())
        assert entries == {
            "backup-manifest.json", "data/preview-owner.json",
            "data/config/world.json", "data/beta_engine.db", "data/launcher.log"
        }
        assert archive.read("data/config/world.json") == b'{"user":"custom"}'
        assert b"Saved run" in archive.read("data/beta_engine.db")
        extracted = tmp_path / "temporary extraction"
        extracted.mkdir()
        (extracted / "beta_engine.db").write_bytes(archive.read("data/beta_engine.db"))
        with sqlite3.connect(extracted / "beta_engine.db") as db:
            assert db.execute("SELECT name FROM run_marker").fetchone() == ("Saved run český",)


def test_cannot_back_up_a_running_engine_or_release_a_partial_file(running_data, tmp_path):
    program, data, _ = running_data
    output = tmp_path / "locked.zip"
    with launcher.DataLock(data), pytest.raises(launcher.LaunchError, match="already in use"):
        launcher.offline_backup(program, data, output)
    assert not output.exists()
    assert launcher.verify_offline_backup(
        launcher.offline_backup(program, data, tmp_path / "unlocked.zip")["archive"]
    )["verified"]


def test_foreign_identity_missing_database_and_invalid_sqlite_fail_closed(running_data, tmp_path):
    program, data, build = running_data
    destination = tmp_path / "backup.zip"
    owner = data / "preview-owner.json"
    owner.write_text(json.dumps({**build, "source_commit": "b" * 40}), encoding="utf-8")
    with pytest.raises(launcher.LaunchError, match="another build"):
        launcher.offline_backup(program, data, destination)
    assert not destination.exists()
    owner.write_text(json.dumps(build), encoding="utf-8")

    db = data / "beta_engine.db"
    db.write_bytes(b"not sqlite")
    with pytest.raises(launcher.LaunchError, match="SQLite"):
        launcher.offline_backup(program, data, destination)
    assert db.read_bytes() == b"not sqlite"
    assert not destination.exists()

    # A separate data fixture proves missing-DB rejection without requiring
    # immediate deletion of a SQLite file that Windows or a scanner may still
    # have open following its corruption probe.
    missing = tmp_path / "missing database"
    missing.mkdir()
    (missing / "preview-owner.json").write_bytes(owner.read_bytes())
    import shutil
    shutil.copytree(data / "config", missing / "config")
    with pytest.raises(launcher.LaunchError, match="missing"):
        launcher.offline_backup(program, missing, destination)
    assert not destination.exists()
    assert db.read_bytes() == b"not sqlite"


def test_refuses_overwrite_inside_data_and_installed_program(running_data, tmp_path):
    program, data, _ = running_data
    output = tmp_path / "original.zip"
    output.write_bytes(b"KEEP ME")
    for destination in (output, data / "unsafe.zip", program / "unsafe.zip"):
        with pytest.raises(launcher.LaunchError):
            launcher.offline_backup(program, data, destination)
    assert output.read_bytes() == b"KEEP ME"
    assert not (data / "unsafe.zip").exists()
    assert not (program / "unsafe.zip").exists()


def test_symlink_in_data_is_rejected_without_reading_external_file(running_data, tmp_path):
    program, data, _ = running_data
    private = tmp_path / "outside-secret.txt"
    private.write_text("do not include", encoding="utf-8")
    try:
        (data / "outside").symlink_to(private)
    except (NotImplementedError, OSError):
        pytest.skip("Symlinks unavailable under the current user privileges")
    destination = tmp_path / "linked.zip"
    with pytest.raises(launcher.LaunchError, match="linked"):
        launcher.offline_backup(program, data, destination)
    assert not destination.exists()
    assert private.read_text() == "do not include"


def test_incomplete_or_corrupted_zip_manifest_is_not_trusted(running_data, tmp_path):
    program, data, _ = running_data
    clean = tmp_path / "clean.zip"
    launcher.offline_backup(program, data, clean)

    with zipfile.ZipFile(clean) as original:
        payloads = {name: original.read(name) for name in original.namelist()}
    corrupt = tmp_path / "corrupt.zip"
    with zipfile.ZipFile(corrupt, "w") as writer:
        for name, payload in payloads.items():
            writer.writestr(name, b"ALTERED" if name == "data/config/world.json" else payload)
    with pytest.raises(launcher.LaunchError, match="checksum"):
        launcher.verify_offline_backup(corrupt)

    for name in ("data/../escape.txt", "data/evil\\windows", "/absolute.txt"):
        forged = tmp_path / ("forged-" + str(len(name)) + "-" + name[-3:] + ".zip")
        with zipfile.ZipFile(forged, "w") as writer:
            writer.writestr("backup-manifest.json", payloads["backup-manifest.json"])
            writer.writestr(name, b"malicious")
        with pytest.raises(launcher.LaunchError):
            launcher.verify_offline_backup(forged)

    duplicate = tmp_path / "duplicate.zip"
    with zipfile.ZipFile(duplicate, "w") as writer:
        writer.writestr("backup-manifest.json", payloads["backup-manifest.json"])
        writer.writestr("backup-manifest.json", payloads["backup-manifest.json"])
    with pytest.raises(launcher.LaunchError, match="duplicate"):
        launcher.verify_offline_backup(duplicate)


def test_snapshot_includes_committed_wal_state_without_copying_wal_files(running_data, tmp_path):
    program, data, _ = running_data
    with sqlite3.connect(data / "beta_engine.db") as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("INSERT INTO run_marker VALUES (2, 'WAL world')")
        connection.commit()
        result = launcher.offline_backup(program, data, tmp_path / "wal.zip")
    with zipfile.ZipFile(result["archive"]) as reader:
        assert "data/beta_engine.db-wal" not in reader.namelist()
        assert "data/beta_engine.db-shm" not in reader.namelist()
        snapshot = tmp_path / "restored-only-for-test.db"
        snapshot.write_bytes(reader.read("data/beta_engine.db"))
    with sqlite3.connect(snapshot) as connection:
        assert connection.execute("SELECT name FROM run_marker ORDER BY id").fetchall() == [
            ("Saved run český",), ("WAL world",)
        ]


# --- Resilience V3: durability and space faults (also run on the Windows runner) ----


def test_archive_is_fsynced_before_it_is_published(running_data, tmp_path, monkeypatch):
    program, data, _ = running_data
    destination = tmp_path / "durable.zip"
    events = []
    real_fsync, real_publish = launcher._fsync_path, (os.rename if os.name == "nt" else os.link)

    def fsync(path):
        events.append(("fsync", Path(path).name))
        real_fsync(path)

    def publish(source, target):
        events.append(("publish", Path(source).name))
        real_publish(source, target)

    monkeypatch.setattr(launcher, "_fsync_path", fsync)
    monkeypatch.setattr(launcher.os, "rename" if os.name == "nt" else "link", publish)
    launcher.offline_backup(program, data, destination)
    part = [name for kind, name in events if kind == "publish"]
    assert len(part) == 1 and part[0].endswith(".part")
    assert events.index(("fsync", part[0])) < events.index(("publish", part[0]))
    assert launcher.verify_offline_backup(destination)["verified"] is True


def test_full_destination_disk_publishes_nothing_and_names_the_cause(running_data, tmp_path, monkeypatch):
    """Synthetic ENOSPC while the ZIP is written (portable; Linux also has a real-volume test)."""
    program, data, _ = running_data
    destination = tmp_path / "full.zip"
    original = launcher._archive_one

    def full_disk(writer, source, name):
        if name == "data/beta_engine.db":
            raise OSError(errno.ENOSPC, "No space left on device")
        return original(writer, source, name)

    monkeypatch.setattr(launcher, "_archive_one", full_disk)
    with pytest.raises(launcher.LaunchError, match="Not enough free space at the backup destination"):
        launcher.offline_backup(program, data, destination)
    assert not destination.exists()
    assert not [p for p in tmp_path.iterdir() if p.name.endswith(".part")]
    with sqlite3.connect(data / "beta_engine.db") as connection:
        assert connection.execute("SELECT count(*) FROM run_marker").fetchone() == (1,)


def test_full_temporary_volume_is_not_reported_as_a_damaged_database(running_data, tmp_path, monkeypatch):
    program, data, _ = running_data
    real_connect = sqlite3.connect

    class FullTarget:
        def __init__(self, *args, **kwargs):
            self.inner = real_connect(*args, **kwargs)

        def backup(self, target, **kwargs):
            error = sqlite3.OperationalError("database or disk is full")
            error.sqlite_errorcode, error.sqlite_errorname = 13, "SQLITE_FULL"
            raise error

        def close(self):
            self.inner.close()

        def __getattr__(self, name):
            return getattr(self.inner, name)

    monkeypatch.setattr(launcher.sqlite3, "connect", FullTarget)
    with pytest.raises(launcher.LaunchError, match="Not enough free space for the temporary database snapshot"):
        launcher.offline_backup(program, data, tmp_path / "temp-full.zip")
    monkeypatch.setattr(launcher.sqlite3, "connect", real_connect)
    assert not (tmp_path / "temp-full.zip").exists()


# --- Resilience V3: experimental verified backup, portable checks (Windows runner too) --


def _engine_database(path):
    """A real engine database with two Runs, each with its initial Saved Revision."""
    from beta_engine.application.run_container_creation_service import RunContainerCreationService
    from beta_engine.infrastructure.db import (
        DatabaseSettings,
        SimulationPersistenceRepository,
        create_session_factory,
        create_sqlite_engine,
    )

    engine = create_sqlite_engine(DatabaseSettings(url=f"sqlite:///{path}"))
    repository = SimulationPersistenceRepository(engine=engine, session_factory=create_session_factory(engine))
    repository.bootstrap_schema()
    counter = iter(range(1, 1000))
    service = RunContainerCreationService(repository=repository,
                                          id_factory=lambda kind: f"{kind}-{next(counter)}")
    for name in ("Kariéra Žan", "Second world"):
        service.create_empty_run(display_name=name)
    return engine


def test_verified_backup_restores_into_a_clean_folder_and_releases_every_file(tmp_path):
    from tools.resilience import verified_backup as vb

    source = tmp_path / "live data" / "beta_engine.db"
    source.parent.mkdir()
    engine = _engine_database(source)
    try:
        # The engine is still open (WAL, as when running): the snapshot reads it.
        manifest = vb.create_backup(source, tmp_path / "zálohy" / "first")
    finally:
        engine.dispose()
    assert len(manifest["saved_boundary"]["branches"]) == 2
    report = vb.restore_backup(tmp_path / "zálohy" / "first", tmp_path / "clean pc" / "beta_engine.db")
    assert report["saved_revisions"] == 2
    with pytest.raises(vb.BackupError) as refused:
        vb.restore_backup(tmp_path / "zálohy" / "first", tmp_path / "clean pc" / "beta_engine.db")
    assert refused.value.code == "target_exists"
    # Windows refuses to delete a file that any handle still holds open.
    shutil.rmtree(tmp_path / "zálohy")
    (tmp_path / "clean pc" / "beta_engine.db").unlink()
    assert vb.incomplete_parts(tmp_path / "clean pc") == []


def test_verified_backup_never_publishes_over_an_existing_destination(tmp_path):
    from tools.resilience import verified_backup as vb

    source = tmp_path / "beta_engine.db"
    _engine_database(source).dispose()
    destination = tmp_path / "backup"

    def appear(phase):
        if phase == "before_publish":
            destination.mkdir()
            (destination / "someone-else.txt").write_text("keep", encoding="utf-8")

    with pytest.raises(vb.BackupError) as refused:
        vb.create_backup(source, destination, hook=appear)
    assert refused.value.code == "destination_exists"
    assert sorted(p.name for p in destination.iterdir()) == ["someone-else.txt"]
    assert vb.incomplete_parts(tmp_path) == []


def test_directory_sync_failure_after_publish_reports_uncertain_durability(
    running_data, tmp_path, monkeypatch
):
    program, data, _ = running_data
    destination = tmp_path / "backups" / "post-publish.zip"

    def fail_after_publish(folder):
        assert folder == destination.parent
        assert destination.is_file()
        raise OSError(errno.ENOSPC, "directory sync failed")

    monkeypatch.setattr(launcher, "_fsync_folder", fail_after_publish)
    with pytest.raises(launcher.LaunchError, match="published.*could not be confirmed"):
        launcher.offline_backup(program, data, destination)
    assert launcher.verify_offline_backup(destination)["verified"] is True
