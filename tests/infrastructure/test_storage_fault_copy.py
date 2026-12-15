"""SQLite controls for per-test fault inputs, including unsaved Working Drafts."""

import os
import sqlite3
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from pathlib import Path
from threading import Barrier

import pytest

from tests.support.sqlite_reader import read_only_database
from tests.support.storage_faults import compact_copy

pytestmark = pytest.mark.pr_critical


@pytest.fixture
def source(tmp_path):
    path = tmp_path / "Run#1%20.db"
    with closing(sqlite3.connect(path)) as db:
        db.executescript(
            "CREATE TABLE sample(id);"
            "INSERT INTO sample VALUES(1);"
            "CREATE TABLE ballast AS SELECT zeroblob(65536);"
            "DROP TABLE ballast;"
        )
        assert db.execute("PRAGMA freelist_count").fetchone()[0] > 0
    return path


def _read(path):
    with read_only_database(path) as db:
        assert db.execute("PRAGMA freelist_count").fetchone() == (0,)
        return db.execute("SELECT id FROM sample").fetchall()


def test_only_committed_wal_content_reaches_each_new_copy(source, tmp_path):
    with closing(sqlite3.connect(source)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        writer.execute("PRAGMA wal_autocheckpoint=0")
        main = source.read_bytes()
        writer.execute("INSERT INTO sample VALUES(2)")
        writer.commit()
        writer.execute("INSERT INTO sample VALUES(3)")
        early = tmp_path / "a#first.db"
        compact_copy(source, early)
        assert _read(early) == [(1,), (2,)] and writer.in_transaction
        assert source.read_bytes() == main and Path(str(source) + "-wal").stat().st_size
        writer.commit()
        late = tmp_path / "a%20second.db"
        compact_copy(source, late)
        assert _read(late) == [(1,), (2,), (3,)]
        assert _read(early) == [(1,), (2,)] and source.read_bytes() == main


@pytest.mark.parametrize("content", [None, b"", b"invalid SQLite source"])
def test_missing_empty_or_broken_origin_is_not_created_or_published(content, tmp_path):
    path = tmp_path / "source.db"
    target = tmp_path / "target.db"
    if content is not None:
        path.write_bytes(content)
    with pytest.raises((sqlite3.DatabaseError, ValueError)):
        compact_copy(path, target)
    assert not target.exists()
    assert (path.read_bytes() if path.exists() else None) == content


@pytest.mark.parametrize("suffix", ["", "-wal", "-shm", "-journal"])
def test_existing_evidence_is_never_replaced(source, tmp_path, suffix):
    target = tmp_path / "copy.db"
    existing = target.with_name(target.name + suffix)
    existing.write_bytes(b"reserved")
    with pytest.raises(FileExistsError):
        compact_copy(source, target)
    assert existing.read_bytes() == b"reserved"
    assert target.exists() == (not suffix)


def test_refuses_aliases_of_the_original_database(source, tmp_path):
    before = source.read_bytes()
    paths = [source]
    if os.name == "posix":
        alias = tmp_path / "alias.db"
        alias.symlink_to(source)
        paths.append(alias)
    for target in paths:
        with pytest.raises(FileExistsError):
            compact_copy(source, target)
    assert source.read_bytes() == before


def test_interrupted_reservation_is_preserved_and_fresh_retry_is_independent(source, tmp_path, monkeypatch):
    reserved = tmp_path / "partial.db"
    original = Path.open

    def interrupted(path, mode="r", *args, **kwargs):
        if path == reserved and mode == "xb":
            with original(path, mode) as stream:
                stream.write(b"partial")
            raise InterruptedError("interrupted")
        return original(path, mode, *args, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(Path, "open", interrupted)
        with pytest.raises(InterruptedError):
            compact_copy(source, reserved)
    with pytest.raises(FileExistsError):
        compact_copy(source, reserved)
    assert reserved.read_bytes() == b"partial"
    fresh = tmp_path / "retry.db"
    compact_copy(source, fresh)
    assert _read(fresh) == [(1,)]


def test_only_one_concurrent_copy_can_reserve_a_target(source, tmp_path):
    target = tmp_path / "race.db"
    barrier = Barrier(2)

    def attempt():
        barrier.wait(timeout=10)
        try:
            compact_copy(source, target)
            return True
        except FileExistsError:
            return False

    with ThreadPoolExecutor(max_workers=2) as executor:
        futures = [executor.submit(attempt) for _ in range(2)]
        assert sorted(f.result() for f in futures) == [False, True]
    assert _read(target) == [(1,)]
