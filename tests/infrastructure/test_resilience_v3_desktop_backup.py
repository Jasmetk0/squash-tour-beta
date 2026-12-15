"""V3: the desktop offline backup under a real full volume and a real kill (Linux).

The portable contract tests (``tools/tests/test_desktop_backup.py``) also run
on the Windows runner. These add what only a real volume or a real process
can show: the archive volume genuinely filling up (a RAM-bounded tmpfs, not
the host disk), and the backup process killed while it writes the ZIP.
"""

from __future__ import annotations

import importlib.util
import json
import sqlite3
from pathlib import Path

import pytest

from tests.support.fault_kit import KILLED, child_python, small_volume
from tests.support.sqlite_reader import read_only_database

pytestmark = [pytest.mark.pr_critical]

LAUNCHER = Path(__file__).resolve().parents[2] / "tools" / "desktop" / "launcher.py"
SPEC = importlib.util.spec_from_file_location("resilience_v3_launcher", LAUNCHER)
launcher = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(launcher)


@pytest.fixture
def stopped_engine_data(tmp_path):
    """A stopped preview data folder whose database is larger than its config."""
    program = tmp_path / "program"
    (program / "config").mkdir(parents=True)
    (program / "config" / "world.json").write_text('{"default":true}', encoding="utf-8")
    (program / "web" / "dist").mkdir(parents=True)
    (program / "web" / "dist" / "index.html").write_text("<html></html>", encoding="utf-8")
    build = {"format": "squash-desktop-preview.v1", "source_commit": "b" * 40}
    (program / "build-info.json").write_text(json.dumps(build), encoding="utf-8")
    data = tmp_path / "data"
    with launcher.DataLock(data):
        launcher.prepare_data(program, data, build)
    with sqlite3.connect(data / "beta_engine.db") as connection:
        connection.execute("CREATE TABLE saved_blob (id INTEGER PRIMARY KEY, body BLOB)")
        # Incompressible rows so the ZIP is as large as the database.
        connection.executemany("INSERT INTO saved_blob (body) VALUES (randomblob(65536))",
                               [()] * 64)
    return program, data


def _rows(data):
    with read_only_database(data / 'beta_engine.db') as connection:
        return connection.execute("SELECT count(*), sum(length(body)) FROM saved_blob").fetchone()


def test_backup_volume_filling_up_publishes_nothing_and_names_the_cause(stopped_engine_data, tmp_path):
    program, data = stopped_engine_data
    before = _rows(data)
    with small_volume(tmp_path / "usb", 2 * 1024 * 1024) as volume:  # smaller than the archive
        with pytest.raises(launcher.LaunchError, match="Not enough free space at the backup destination"):
            launcher.offline_backup(program, data, volume / "backup.zip")
        assert list(volume.iterdir()) == []  # no archive, no hidden part
    assert _rows(data) == before
    archive = launcher.offline_backup(program, data, tmp_path / "retry.zip")  # lock was released
    assert launcher.verify_offline_backup(Path(archive["archive"]))["verified"] is True


def test_backup_killed_while_writing_the_zip_publishes_nothing(stopped_engine_data, tmp_path):
    program, data = stopped_engine_data
    before = _rows(data)
    destination = tmp_path / "backups" / "killed.zip"
    temporary_root = tmp_path / "temp"
    temporary_root.mkdir()
    code = (
        "import importlib.util, tempfile\n"
        f"tempfile.tempdir = {str(temporary_root)!r}\n"
        f"spec = importlib.util.spec_from_file_location('l', {str(LAUNCHER)!r})\n"
        "l = importlib.util.module_from_spec(spec); spec.loader.exec_module(l)\n"
        "original = l._archive_one\n"
        "def archive_then_die(writer, source, name):\n"
        "    entry = original(writer, source, name)\n"
        f"    if name == 'data/beta_engine.db': os._exit({KILLED})\n"
        "    return entry\n"
        "l._archive_one = archive_then_die\n"
        "from pathlib import Path\n"
        f"l.offline_backup(Path({str(program)!r}), Path({str(data)!r}), Path({str(destination)!r}))\n"
    )
    result = child_python(code)
    assert result.returncode == KILLED, result.stderr[-2000:]
    assert not destination.exists()
    leftovers = [p.name for p in destination.parent.iterdir()]
    assert len(leftovers) == 1 and leftovers[0].endswith(".part") and leftovers[0].startswith(".")
    with pytest.raises(launcher.LaunchError):
        launcher.verify_offline_backup(destination.parent / leftovers[0])
    # Known limitation, measured: the killed process also leaves its private
    # temporary snapshot behind in the temp folder (never in the data folder).
    assert [p.name.startswith("squash-preview-offline-") for p in temporary_root.iterdir()] == [True]
    assert _rows(data) == before
    archive = launcher.offline_backup(program, data, destination)  # the OS released the lock
    assert launcher.verify_offline_backup(Path(archive["archive"]))["verified"] is True
