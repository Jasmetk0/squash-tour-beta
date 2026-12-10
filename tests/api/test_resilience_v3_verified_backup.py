"""V3: experimental verified backup — consistent boundary, clean restore, continuation, faults.

The base is a real engine database (HTTP/SQLite): a Run whose season was
played to its saved terminal week through two real week transitions and
Saves. ``tools/resilience/verified_backup.py`` is experimental and wired
nowhere in the product; these tests pin the behaviour a product backup
would have to keep:

* a backup taken while another connection keeps committing is one
  consistent commit boundary; every Saved lineage verifies;
* restored into a clean location, the engine continues the simulation
  (Season Transition + Save) exactly like an uninterrupted control;
* a kill at every backup/restore phase, a real per-process file-size limit
  (``RLIMIT_FSIZE``: the kernel refuses the write, no disk is filled),
  damaged bytes, damaged Saved content behind a re-signed manifest, a
  truncated file, missing/extra files and a manifest mismatch are all
  refused, never published, and never touch the source.
"""

from __future__ import annotations

import json
import shutil
import sqlite3
import sys
import threading

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup
from tests.api.test_crash_phase_recovery_http import _comparable
from tests.api.test_saved_revision_history_api import ApiServer
from tests.api.test_storage_fault_resilience_http import Ids, history
from tests.support.fault_kit import (
    KILLED,
    child_python,
    compact_copy,
    engine_of,
    fill_leaving,
    flip_byte,
    integrity,
    kill_at,
    logical_dump,
    small_volume,
    truncate_half,
)
from tools.resilience import verified_backup as vb

pytestmark = [pytest.mark.pr_critical]

@pytest.fixture(scope="module")
def terminal(tmp_path_factory):
    """The saved terminal week of a 4-week season (a season boundary)."""
    directory = tmp_path_factory.mktemp("v3-backup")
    source, terminal = directory / "source.db", directory / "terminal.db"
    with pytest.MonkeyPatch.context() as patch:
        import beta_engine.api.deps as deps

        patch.setattr(deps, "uuid4", Ids())
        with ApiServer(database_url=f"sqlite:///{source}") as server:
            setup(server, RunCalendar(4, 2, 2030, 3))
            for week in (2, 3):
                execute(server, command(inspect(server), "transition", name=f"v3-finish-{week}"))
                save_tour(server)
            compact_copy(source, terminal)
        engine_of(server).dispose()
    return terminal


@pytest.fixture
def source(terminal, tmp_path):
    copy = tmp_path / "live" / "beta_engine.db"
    copy.parent.mkdir()
    shutil.copyfile(terminal, copy)
    return copy


@pytest.fixture(scope="module")
def backup(terminal, tmp_path_factory):
    destination = tmp_path_factory.mktemp("v3-backups") / "season-boundary"
    vb.create_backup(terminal, destination, label="season boundary")
    return destination


def _saved_rows(database):
    with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as connection:
        return connection.execute("SELECT count(*) FROM branch_saved_revisions").fetchone()[0]


def _child(code, *, fsize=None):
    return child_python("from tools.resilience import verified_backup as vb\n" + code, fsize=fsize)


def _resign(backup_dir, database):
    """Keep the manifest's byte hash in step with a deliberately altered database."""
    manifest = json.loads((backup_dir / vb.MANIFEST).read_text())
    size, sha = vb._digest(database)
    manifest["database"].update(size=size, sha256=sha)
    (backup_dir / vb.MANIFEST).write_text(json.dumps(manifest))


def _damaged_copy(backup, tmp_path, name):
    target = tmp_path / name
    shutil.copytree(backup, target)
    return target


# --- consistent boundary, verification, clean restore, continuation -------------------


def test_backup_is_one_consistent_boundary_while_a_writer_keeps_committing(source, tmp_path):
    with sqlite3.connect(source) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("CREATE TABLE resilience_probe (n INTEGER NOT NULL)")
    stop, written = threading.Event(), []

    def writer():
        with sqlite3.connect(source, timeout=30) as connection:
            while not stop.is_set():
                connection.execute("INSERT INTO resilience_probe VALUES (?)", (len(written),))
                connection.commit()
                written.append(1)

    thread = threading.Thread(target=writer)
    thread.start()
    try:
        manifest = vb.create_backup(source, tmp_path / "online", label="online")
    finally:
        stop.set()
        thread.join()
    probe = manifest["database"]["row_counts"]["resilience_probe"]
    assert 0 <= probe <= len(written)
    report = vb.verify_backup(tmp_path / "online")
    assert report["saved_revisions"] == _saved_rows(source) and report["branches"] >= 1
    assert sorted(p.name for p in (tmp_path / "online").iterdir()) == [vb.DATABASE, vb.MANIFEST]


def test_manifest_records_every_verified_saved_lineage(backup, terminal):
    manifest = json.loads((backup / vb.MANIFEST).read_text())
    branches = manifest["saved_boundary"]["branches"]
    assert sum(b["saved_revision_count"] for b in branches) == _saved_rows(terminal)
    with sqlite3.connect(f"file:{terminal}?mode=ro", uri=True) as connection:
        heads = dict(connection.execute("SELECT branch_id, saved_head_revision_id FROM run_branches"))
    assert {b["branch_id"]: b["saved_head_revision_id"] for b in branches} == heads
    assert manifest["database"]["sha256"] == vb._digest(backup / vb.DATABASE)[1]


def _continue_season(database):
    with pytest.MonkeyPatch.context() as patch:
        import beta_engine.api.deps as deps

        patch.setattr(deps, "uuid4", Ids(2_000_000))
        with ApiServer(database_url=f"sqlite:///{database}") as server:
            execute(server, command(inspect(server), "season-transition", name="v3-next-season"))
            save_tour(server)
            result = _comparable(inspect(server), history(server))
        engine_of(server).dispose()
    return result


def test_restore_into_a_clean_location_continues_exactly_like_the_original(backup, terminal, tmp_path):
    control_db = tmp_path / "control.db"
    shutil.copyfile(terminal, control_db)
    control = _continue_season(control_db)

    restored = tmp_path / "clean machine" / "data" / "beta_engine.db"
    report = vb.restore_backup(backup, restored)
    assert report["verified"] and report["saved_revisions"] == _saved_rows(terminal)
    assert logical_dump(restored) == logical_dump(terminal)
    assert _continue_season(restored) == control
    assert integrity(restored) == [("ok",)]


def test_restore_never_overwrites_an_existing_database(backup, source):
    before = logical_dump(source)
    with pytest.raises(vb.BackupError) as refused:
        vb.restore_backup(backup, source)
    assert refused.value.code == "target_exists"
    assert logical_dump(source) == before


def test_restore_requires_the_backup_generation_it_verified(backup, source, tmp_path, monkeypatch):
    active = _damaged_copy(backup, tmp_path, "rotating")
    alternate = tmp_path / "alternate"
    with sqlite3.connect(source) as connection:
        connection.execute("PRAGMA application_id = 1042")
    vb.create_backup(source, alternate)
    assert vb._digest(alternate / vb.DATABASE) != vb._digest(active / vb.DATABASE)

    describe = vb._describe

    def describe_then_rotate(database):
        result = describe(database)
        for name in (vb.DATABASE, vb.MANIFEST):
            shutil.copyfile(alternate / name, active / name)
        return result

    monkeypatch.setattr(vb, "_describe", describe_then_rotate)
    target = tmp_path / "restore" / vb.DATABASE
    with pytest.raises(vb.BackupError) as refused:
        vb.restore_backup(active, target)
    assert refused.value.code in {"checksum_mismatch", "database_incomplete"}
    assert not target.exists()


# --- interrupted backup / restore (real process kill) ---------------------------------


@pytest.mark.parametrize("phase", ["after_snapshot", "before_manifest", "before_publish"])
def test_backup_killed_at_any_phase_publishes_nothing_and_leaves_the_source_intact(source, tmp_path, phase):
    before = logical_dump(source)
    destination = tmp_path / "backups" / "killed"
    result = _child(f"vb.create_backup({str(source)!r}, {str(destination)!r}, hook={kill_at(phase)})")
    assert result.returncode == KILLED, result.stderr[-2000:]
    assert not destination.exists()
    leftovers = vb.incomplete_parts(destination.parent)
    assert len(leftovers) == 1
    with pytest.raises(vb.BackupError):
        vb.verify_backup(leftovers[0])  # a part is never mistaken for a backup
    assert vb.discard_incomplete(destination.parent) == [leftovers[0].name]
    assert logical_dump(source) == before and integrity(source) == [("ok",)]
    vb.create_backup(source, destination)  # a retry succeeds
    assert vb.verify_backup(destination)["verified"]


def test_restore_killed_before_publish_leaves_no_database_at_the_target(backup, tmp_path):
    target = tmp_path / "restore" / "beta_engine.db"
    result = _child(f"vb.restore_backup({str(backup)!r}, {str(target)!r}, hook={kill_at('before_publish')})")
    assert result.returncode == KILLED, result.stderr[-2000:]
    assert not target.exists()  # the engine can never start on a partial file
    assert len(vb.incomplete_parts(target.parent)) == 1
    vb.discard_incomplete(target.parent)
    vb.restore_backup(backup, target)
    assert integrity(target) == [("ok",)]


# --- not enough space ----------------------------------------------------------------


def test_backup_refuses_up_front_on_a_volume_that_is_too_small(source, tmp_path):
    """Real tmpfs volume smaller than the database: nothing is written at all."""
    with small_volume(tmp_path / "usb", source.stat().st_size // 2) as volume:
        with pytest.raises(vb.BackupError) as refused:
            vb.create_backup(source, volume / "backup")
        assert refused.value.code == "insufficient_space"
        assert list(volume.iterdir()) == []


def test_disk_filling_up_during_the_backup_is_a_real_enospc_and_publishes_nothing(source, tmp_path):
    """The preflight passes, then another writer takes the space: SQLite's own SQLITE_FULL."""
    before = logical_dump(source)
    with small_volume(tmp_path / "usb", 3 * source.stat().st_size) as volume:
        destination = volume / "backup"

        def competitor(phase):
            if phase == "after_preflight":
                fill_leaving(volume, source.stat().st_size // 3)

        with pytest.raises(vb.BackupError) as refused:
            vb.create_backup(source, destination, hook=competitor)
        assert refused.value.code == "insufficient_space"
        assert not destination.exists() and vb.incomplete_parts(volume) == []
        (volume / "filler.bin").unlink()
        vb.create_backup(source, destination)  # space freed: the retry succeeds
        assert vb.verify_backup(destination, scratch=tmp_path)["verified"]
    assert logical_dump(source) == before


def test_disk_filling_up_during_a_restore_leaves_no_partial_database(backup, tmp_path):
    size = (backup / vb.DATABASE).stat().st_size
    with small_volume(tmp_path / "target-volume", 3 * size) as volume:
        target = volume / "data" / "beta_engine.db"

        def competitor(phase):
            if phase == "after_preflight":
                fill_leaving(volume, size // 3)

        with pytest.raises(vb.BackupError) as refused:
            vb.restore_backup(backup, target, scratch=tmp_path, hook=competitor)
        assert refused.value.code == "insufficient_space"
        assert not target.exists() and vb.incomplete_parts(target.parent) == []


@pytest.mark.skipif(not sys.platform.startswith("linux"), reason="RLIMIT_FSIZE child limit is exercised on Linux")
def test_a_write_the_kernel_refuses_is_reported_as_a_write_failure_not_as_success(source, tmp_path):
    """RLIMIT_FSIZE (EFBIG): SQLite reports SQLITE_IOERR_WRITE, not SQLITE_FULL; nothing published."""
    before = logical_dump(source)
    destination = tmp_path / "backups" / "refused"
    code = (f"try:\n    vb.create_backup({str(source)!r}, {str(destination)!r})\n"
            "except vb.BackupError as exc:\n    print(json.dumps({'code': exc.code}))\n")
    result = _child(code, fsize=source.stat().st_size // 2)
    assert result.returncode == 0, result.stderr[-2000:]
    assert json.loads(result.stdout.strip().splitlines()[-1]) == {"code": "write_failed"}
    assert not destination.exists() and vb.incomplete_parts(destination.parent) == []
    assert logical_dump(source) == before


# --- damaged, incomplete or mismatched backups ---------------------------------------


def test_flipped_byte_is_a_checksum_mismatch(backup, tmp_path):
    damaged = _damaged_copy(backup, tmp_path, "flipped")
    flip_byte(damaged / vb.DATABASE, 4096 + 100)
    with pytest.raises(vb.BackupError) as refused:
        vb.verify_backup(damaged)
    assert refused.value.code == "checksum_mismatch"


def test_verification_rejects_bytes_changed_during_the_copy(backup, monkeypatch):
    copy = shutil.copyfile

    def copy_with_damage(source, destination):
        result = copy(source, destination)
        flip_byte(result, 4096 + 100)
        return result

    monkeypatch.setattr(vb.shutil, "copyfile", copy_with_damage)
    with pytest.raises(vb.BackupError) as refused:
        vb.verify_backup(backup)
    assert refused.value.code == "checksum_mismatch"


def test_truncated_database_is_incomplete(backup, tmp_path):
    damaged = _damaged_copy(backup, tmp_path, "truncated")
    truncate_half(damaged / vb.DATABASE)
    with pytest.raises(vb.BackupError) as refused:
        vb.restore_backup(damaged, tmp_path / "never" / "beta_engine.db")
    assert refused.value.code == "database_incomplete"
    assert not (tmp_path / "never" / "beta_engine.db").exists()


def test_damaged_saved_revision_behind_a_resigned_manifest_is_refused(backup, tmp_path):
    damaged = _damaged_copy(backup, tmp_path, "forged")
    with sqlite3.connect(damaged / vb.DATABASE) as connection:
        revision_id, payload = connection.execute(
            "SELECT revision_id, payload_json FROM branch_saved_revisions ORDER BY sequence DESC LIMIT 1"
        ).fetchone()
        forged = payload.replace('"week":', '"week" :', 1)
        assert forged != payload
        connection.execute("UPDATE branch_saved_revisions SET payload_json=? WHERE revision_id=?",
                           (forged, revision_id))
    _resign(damaged, damaged / vb.DATABASE)
    with pytest.raises(vb.BackupError) as refused:
        vb.verify_backup(damaged)
    assert refused.value.code in {"saved_verification_failed", "manifest_mismatch"}


def test_physically_damaged_page_behind_a_resigned_manifest_fails_integrity(backup, tmp_path):
    damaged = _damaged_copy(backup, tmp_path, "page")
    database = damaged / vb.DATABASE
    with sqlite3.connect(f"file:{database}?mode=ro", uri=True) as connection:
        page_size = connection.execute("PRAGMA page_size").fetchone()[0]
        root = connection.execute(
            "SELECT rootpage FROM sqlite_master WHERE name='branch_saved_revisions'").fetchone()[0]
    with open(database, "r+b") as handle:
        handle.seek((root - 1) * page_size + 8)
        handle.write(b"\xff" * 64)
    _resign(damaged, database)
    with pytest.raises(vb.BackupError) as refused:
        vb.verify_backup(damaged)
    assert refused.value.code in {"integrity_failed", "saved_verification_failed"}


@pytest.mark.parametrize("defect", ["missing_manifest", "extra_file", "head_mismatch", "unknown_format"])
def test_incomplete_or_mismatched_manifest_is_refused(backup, tmp_path, defect):
    damaged = _damaged_copy(backup, tmp_path, defect)
    manifest = json.loads((damaged / vb.MANIFEST).read_text())
    if defect == "missing_manifest":
        (damaged / vb.MANIFEST).unlink()
    elif defect == "extra_file":
        (damaged / "beta_engine.db-wal").write_bytes(b"stale")
    elif defect == "head_mismatch":
        manifest["saved_boundary"]["branches"][0]["saved_head_revision_id"] = "saved-revision-forged"
        (damaged / vb.MANIFEST).write_text(json.dumps(manifest))
    else:
        manifest["format"] = "squash_engine_verified_backup.v999"
        (damaged / vb.MANIFEST).write_text(json.dumps(manifest))
    expected = {
        "missing_manifest": "incomplete_or_extra_files", "extra_file": "incomplete_or_extra_files",
        "head_mismatch": "manifest_mismatch", "unknown_format": "manifest_invalid",
    }[defect]
    with pytest.raises(vb.BackupError) as refused:
        vb.restore_backup(damaged, tmp_path / "never.db")
    assert refused.value.code == expected
    assert not (tmp_path / "never.db").exists()
