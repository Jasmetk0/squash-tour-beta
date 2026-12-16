"""Storage-fault evidence must read the actual database on disk."""

import os
import sqlite3
from contextlib import closing

import pytest

from tests.support.sqlite_reader import read_only_database
from tests.support.storage_faults import integrity, logical_dump

pytestmark = pytest.mark.pr_critical


def _populate(path, value):
    with closing(sqlite3.connect(path)) as db:
        db.execute("CREATE TABLE evidence(value)")
        db.execute("INSERT INTO evidence VALUES (?)", (value,))
        db.commit()


@pytest.mark.parametrize("name", ["Saved#2.db", "Run%20copy.db", "Příliš #50%25.db"])
def test_reader_does_not_truncate_or_decode_the_filename(tmp_path, name):
    path = tmp_path / name
    _populate(path, 1)
    contents = set(tmp_path.iterdir())
    assert logical_dump(path) == {"evidence": ["(1,)"]}
    assert integrity(path) == [("ok",)]
    with read_only_database(path) as db, pytest.raises(sqlite3.OperationalError) as exc:
        db.execute("INSERT INTO evidence VALUES (2)")
    assert exc.value.sqlite_errorcode == sqlite3.SQLITE_READONLY
    assert set(tmp_path.iterdir()) == contents


@pytest.mark.parametrize("read", [integrity, logical_dump])
def test_missing_and_corrupt_inputs_cannot_pass_as_empty_or_healthy_siblings(tmp_path, read):
    parent = tmp_path / "archive#1"
    parent.mkdir()
    sibling = tmp_path / "archive"
    _populate(sibling, 0)
    before = sibling.read_bytes()
    for name in (["bad.db", "bad?2.db"] if os.name == "posix" else ["bad.db"]):
        path = parent / name
        with pytest.raises(sqlite3.OperationalError):
            read(path)
        assert not path.exists()
        path.write_bytes(b"this is not a valid SQLite database")
        with pytest.raises(sqlite3.DatabaseError):
            read(path)
        assert not (parent / "bad").exists()
    assert sibling.read_bytes() == before
