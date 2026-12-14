"""Exact L5 payload grouping must preserve SQLite pages and unrelated bytes."""
from contextlib import closing
import hashlib
import random
import sqlite3

import pytest

from tools import phase8_bench as b
from tools import phase8_payload as p


pytestmark = pytest.mark.smoke


def _pair(base, page_size):
    rng = random.Random(2179)
    rows = [rng.randbytes(n) for n in (1, 200, 411, 1039, 32767, 270000)]
    rows.extend(rng.randbytes(320) for _ in range(160))
    paths = [base / "one", base / "two"]
    for i, path in enumerate(paths):
        with closing(sqlite3.connect(path)) as db:
            db.execute(f"PRAGMA page_size={page_size}")
            db.execute("CREATE TABLE l5_blobs(digest TEXT PRIMARY KEY, body BLOB NOT NULL)")
            db.execute("CREATE TABLE other(data)")
            db.execute("INSERT INTO other VALUES (?)", (rng.randbytes(8250),))
            values = rows if not i else [rng.randbytes(25817), *reversed(rows)]
            db.executemany("INSERT INTO l5_blobs VALUES (?,?)",
                           ((hashlib.sha256(raw).hexdigest(), raw) for raw in values))
            db.commit()
    return paths


@pytest.mark.parametrize("page_size", [512, 4096, 65536])
def test_exact_recovery_including_overflow_changed_rowids_and_non_blob_pages(tmp_path, page_size):
    paths = _pair(tmp_path, page_size)
    hashes = [hashlib.sha256(path.read_bytes()).digest() for path in paths]
    for width in (0, 64):
        base = tmp_path / str(width)
        base.mkdir()
        result = p.compare(paths, b.Case("zlib", 1, width, 1024), base)
        assert result["byte_equal"]
        assert result["peak_scratch"] > result["stored"] + 2 * max(f.stat().st_size for f in paths)
        assert all(step["map_raw"] > p.END.size for step in result["steps"])
        if width == 0:
            assert result["steps"][1]["new"] < result["steps"][0]["new"]
    assert hashes == [hashlib.sha256(path.read_bytes()).digest() for path in paths]


def test_refuse_damaged_inverse_map(tmp_path):
    with _pair(tmp_path, 4096)[0].open("rb") as stream:
        data = b"".join(p._split(stream, 0))
    broken = data[:-p.END.size] + bytes(p.END.size)
    with pytest.raises(ValueError):
        p._invert(broken, tmp_path / "out", hashlib.sha256(broken).hexdigest())
    assert not (tmp_path / "out").exists()


def test_refuse_interior_pointer_cycle():
    table = bytearray(1024)
    table[512] = 5
    table[523] = 2
    with pytest.raises(ValueError):
        list(p._cells(table, 2, 512))
