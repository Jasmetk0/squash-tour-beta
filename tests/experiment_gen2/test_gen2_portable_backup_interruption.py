"""Verify that backup interruption unwinds without publishing staged files."""

import sqlite3
from contextlib import closing

import pytest

from beta_engine.experiment_gen2.portable import backups

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize("interrupt", [KeyboardInterrupt, SystemExit])
def test_backup_and_restore_propagate_process_interruption(tmp_path, monkeypatch, interrupt):
    source = tmp_path / "career.sqlite"
    backup_root = tmp_path / "backups"
    connect = sqlite3.connect
    with closing(connect(source)) as db, db:
        db.execute("CREATE TABLE career (name TEXT)")
        db.execute("INSERT INTO career VALUES ('original')")
    original = source.read_bytes()

    def create_backup():
        return backups.create_verified_safety_backup(
            backup_root, source, run_id="run", display_name="Original",
            branch_heads={}, command_id="replace",
        )

    class InterruptedCopy(sqlite3.Connection):
        def backup(self, target, **kwargs):
            super().backup(target, **kwargs)
            raise interrupt("stop before publication")

    def interrupt_copy(*args, **kwargs):
        return connect(*args, factory=InterruptedCopy, **kwargs)

    with monkeypatch.context() as fault:
        fault.setattr(backups.sqlite3, "connect", interrupt_copy)
        with pytest.raises(interrupt, match="stop before publication"):
            create_backup()
    assert list(backup_root.iterdir()) == []
    assert source.read_bytes() == original

    manifest = create_backup()
    parked_backup = backup_root / manifest["backup_id"] / "career.sqlite"
    backup_bytes = parked_backup.read_bytes()
    with closing(connect(source)) as db, db:
        db.execute("UPDATE career SET name = 'current'")
    current = source.read_bytes()
    with monkeypatch.context() as fault:
        fault.setattr(backups.sqlite3, "connect", interrupt_copy)
        with pytest.raises(interrupt, match="stop before publication"):
            backups.restore_verified_safety_backup(backup_root, manifest, source)
    assert source.read_bytes() == current
    assert parked_backup.read_bytes() == backup_bytes
    assert list(tmp_path.glob(".restore-*")) == []
