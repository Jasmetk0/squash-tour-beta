"""Contract faults on generated structural fixtures. No production writes."""

import hashlib
import sqlite3
import zlib
from contextlib import closing

import pytest

import capsule as c
import oracle
from test_account import synthetic


@pytest.fixture
def sample(tmp_path):
    stock = tmp_path / "stock.sqlite"
    synthetic(stock)
    with closing(sqlite3.connect(stock)) as db:
        for i in range(3):
            raw = (
                b'{"test_values":['
                + b",".join(str(j).encode() for j in range(5000 + i))
                + b"]}"
            )
            db.execute(
                "INSERT INTO l5_blobs VALUES(?,?)",
                (hashlib.sha256(raw).hexdigest(), zlib.compress(raw)),
            )
        db.commit()
    before = c.checksum(stock)
    yield stock, tmp_path / "lab.ulab", tmp_path / "restored.sqlite"
    assert c.checksum(stock) == before


@pytest.mark.parametrize("mode", c.MODES)
def test_exact_and_no_clobber(sample, mode):
    stock, archive, dest = sample
    meta = c.pack(stock, archive, mode)
    c.unpack(archive, dest, meta["sha256"])
    assert oracle.compare(stock, dest)["repacked"] == 0
    before = c.checksum(dest)
    with pytest.raises(ValueError):
        c.unpack(archive, dest, meta["sha256"])
    assert before == c.checksum(dest)
    with pytest.raises(ValueError):
        c.pack(stock, archive, mode)


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE l5_index",
        "DELETE FROM u_bodies WHERE rowid=1",
        "DELETE FROM l5_meta WHERE key='u.inventory'",
        "UPDATE l5_meta SET value='u.l5.2/base' WHERE key='u.version'",
        "UPDATE l5_revisions SET header=cast(header AS text)",
        "UPDATE l5_branches SET head_root='bad'",
        "UPDATE u_bodies SET body=x'55554231ffffffff' WHERE rowid=1",
        "UPDATE u_bodies SET body=zeroblob(4) WHERE rowid=1",
    ],
)
def test_bad_inner_with_updated_outer_hash(sample, sql):
    stock, archive, dest = sample
    c.pack(stock, archive, "base")
    with closing(sqlite3.connect(archive)) as db:
        db.execute(sql)
        db.commit()
    with pytest.raises((ValueError, zlib.error, c.account.stock.G2IntegrityError)):
        c.unpack(archive, dest, c.checksum(archive))
    assert not dest.exists()


def test_base_removed(sample):
    stock, archive, dest = sample
    c.pack(stock, archive, "base")
    with closing(sqlite3.connect(archive)) as db:
        (frame,) = db.execute(
            "SELECT body FROM u_bodies WHERE substr(body,1,4)=x'55554231' LIMIT 1"
        ).fetchone()
        db.execute("DELETE FROM u_bodies WHERE digest=?", (frame[8:40].hex(),))
        db.commit()
    with pytest.raises(ValueError, match="missing or invalid body"):
        c.unpack(archive, dest, c.checksum(archive))
    assert not dest.exists()


def test_interrupted_and_truncated(sample, monkeypatch):
    stock, archive, dest = sample
    with monkeypatch.context() as m:

        def fail(*args):
            raise OSError("interrupted")

        m.setattr(c.os, "link", fail)
        with pytest.raises(OSError):
            c.pack(stock, archive, "columns")
        assert not archive.exists()
    receipt = c.pack(stock, archive, "columns")
    archive.write_bytes(archive.read_bytes()[:-1])
    with pytest.raises(ValueError, match="identity"):
        c.unpack(archive, dest, receipt["sha256"])
    assert not dest.exists()
