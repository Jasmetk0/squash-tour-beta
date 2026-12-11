"""V2: file durability around atomic renames and the bounded storage check.

* A real child process is killed between the two renames of an editable World
  Package dataset replacement; the next read must recover the last complete
  dataset instead of failing on a missing ``countries`` directory.
* ``fsync`` failing before the rename keeps the original file; failing after
  the rename (directory fsync) is reported as an I/O fault whose outcome must
  be verified, never as a rollback.
* An online integrity check is interrupted by SQLite at its time budget and
  releases its read snapshot (otherwise the WAL keeps growing).
"""

from __future__ import annotations

import errno
import json
import os
import shutil
import sqlite3
import subprocess
import sys
from contextlib import closing
from pathlib import Path

import pytest

from beta_engine.infrastructure.db.storage_faults import STORAGE_IO_ERROR, VERIFY, classify_storage_error

pytestmark = [pytest.mark.pr_critical, pytest.mark.smoke]

ROOT = Path(__file__).resolve().parents[2]
OFFICIAL = ROOT / "config" / "world_packages" / "official_fax_world"
KILLED = 86

_CHILD = r"""
import os, sys
from pathlib import Path
from beta_engine.infrastructure.world_package_storage import WorldPackageCountryStore

root = Path(sys.argv[1])
store = WorldPackageCountryStore(root)
config = store.load_config()
original_rename = Path.rename

def rename(self, target):
    result = original_rename(self, target)
    if Path(target).name == ".countries-backup":
        os._exit(86)  # killed after the live dataset moved away, before promotion
    return result

Path.rename = rename
store.replace_dataset(config.model_copy(update={"dataset_status": "replaced"}))
"""


def _package_copy(tmp_path):
    root = tmp_path / "custom_world"
    shutil.copytree(OFFICIAL, root)
    return root


def test_world_package_dataset_replacement_killed_between_renames_recovers_last_complete_dataset(tmp_path):
    from beta_engine.infrastructure.world_package_storage import WorldPackageCountryStore

    root = _package_copy(tmp_path)
    before = WorldPackageCountryStore(root).load_config()
    env = {**os.environ, "PYTHONPATH": os.pathsep.join([str(ROOT / "src"), str(ROOT)])}
    child = subprocess.run([sys.executable, "-c", _CHILD, str(root)], env=env, cwd=ROOT, timeout=120)
    assert child.returncode == KILLED
    # The crash window itself: no live dataset, the complete one in the backup.
    assert not (root / "countries").exists() and (root / ".countries-backup").is_dir()

    recovered = WorldPackageCountryStore(root).load_config()
    assert recovered == before
    assert (root / "countries").is_dir() and not (root / ".countries-backup").exists()
    # The killed writer's staging copy stays behind (never read; removing it
    # automatically could race a concurrent writer) - a documented limitation.
    assert len(list(root.glob(".countries-stage-*"))) == 1

    store = WorldPackageCountryStore(root)
    store.replace_dataset(before.model_copy(update={"dataset_status": "replaced"}))
    assert store.load_config().dataset_status == "replaced"
    assert not (root / ".countries-backup").exists()


def test_interrupted_swap_recovery_never_follows_a_symlinked_backup(tmp_path):
    from beta_engine.infrastructure.world_package_storage import WorldPackageCountryStore

    root = _package_copy(tmp_path)
    elsewhere = tmp_path / "elsewhere"
    (root / "countries").rename(elsewhere)
    (root / ".countries-backup").symlink_to(elsewhere, target_is_directory=True)
    store = WorldPackageCountryStore(root)
    assert store.recover_interrupted_swap() is False
    assert not (root / "countries").exists()


def _eio(*_args, **_kwargs):
    raise OSError(errno.EIO, "Input/output error")


def test_fsync_failure_before_rename_keeps_original_and_leaves_no_temporary(tmp_path, monkeypatch):
    from beta_engine.infrastructure import atomic_json_file

    path = tmp_path / "countries.json"
    path.write_text(json.dumps({"old": True}), encoding="utf-8")
    monkeypatch.setattr(atomic_json_file.os, "fsync", _eio)
    with pytest.raises(OSError) as raised:
        atomic_json_file.replace_json_file(path, {"new": True})
    assert json.loads(path.read_text(encoding="utf-8")) == {"old": True}
    assert sorted(p.name for p in tmp_path.iterdir()) == ["countries.json"]
    fault = classify_storage_error(raised.value)
    assert fault.kind == STORAGE_IO_ERROR and fault.failed_operation == VERIFY


def test_directory_fsync_failure_after_rename_is_reported_as_verify_not_rollback(tmp_path, monkeypatch):
    from beta_engine.infrastructure import atomic_json_file

    path = tmp_path / "countries.json"
    path.write_text(json.dumps({"old": True}), encoding="utf-8")
    monkeypatch.setattr(atomic_json_file, "fsync_directory", _eio)
    with pytest.raises(OSError) as raised:
        atomic_json_file.replace_json_file(path, {"new": True})
    # The rename already happened: the new bytes are visible, durability unconfirmed.
    assert json.loads(path.read_text(encoding="utf-8")) == {"new": True}
    fault = classify_storage_error(raised.value)
    assert fault.kind == STORAGE_IO_ERROR and fault.failed_operation == VERIFY
    assert "rolled back" not in fault.message


def _database_with_pages(path):
    with closing(sqlite3.connect(path)) as connection:
        connection.execute("PRAGMA journal_mode=WAL")
        connection.execute("CREATE TABLE t (id INTEGER PRIMARY KEY, body BLOB)")
        connection.executemany("INSERT INTO t (body) VALUES (randomblob(4096))", [()] * 400)
        connection.commit()


def test_online_integrity_check_is_interrupted_at_its_budget_and_releases_the_snapshot(tmp_path):
    from beta_engine.infrastructure.db.storage_health import inspect_storage

    database = tmp_path / "engine.db"
    _database_with_pages(database)
    report = inspect_storage(database, integrity="full", budget_seconds=0)
    assert report["integrity"]["ok"] is None
    assert [r["code"] for r in report["reasons"] if r["code"].startswith("integrity")] == ["integrity_check_incomplete"]
    assert report["status"] in {"warning", "critical"}  # critical only from the host's free space
    with closing(sqlite3.connect(database)) as writer:
        writer.execute("UPDATE t SET body = randomblob(4096) WHERE id = 1")
        writer.commit()
        busy, _log, _checkpointed = writer.execute("PRAGMA wal_checkpoint(TRUNCATE)").fetchone()
    assert busy == 0  # no reader left holding an old snapshot

    unbounded = inspect_storage(database, integrity="full")
    assert unbounded["integrity"] == {"mode": "full", "ok": True, "messages": ["ok"]}
