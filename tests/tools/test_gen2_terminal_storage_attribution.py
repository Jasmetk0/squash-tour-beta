"""Accounting is over distinct stored bodies, never a count of filesystem writes."""

import sqlite3
from contextlib import closing

import pytest

from tools.gen2_controlled_bench.terminal_storage_attribution import (
    compressed_bytes,
)


def test_compressed_objects_are_distinct_and_all_must_exist():
    with closing(sqlite3.connect(":memory:")) as db:
        db.execute("CREATE TABLE l5_blobs (digest TEXT PRIMARY KEY, body BLOB NOT NULL)")
        db.executemany("INSERT INTO l5_blobs VALUES (?,?)", (("a", b"one"), ("b", b"two!")))
        assert compressed_bytes(db, ("b", "a", "b")) == 7
        assert compressed_bytes(db, ()) == 0
        with pytest.raises(ValueError, match="missing"):
            compressed_bytes(db, ("a", "not present"))
