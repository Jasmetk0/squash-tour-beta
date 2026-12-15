"""Small SQLite fault cases for the private W2 snapshot, independent of engine timing."""
from concurrent.futures import ThreadPoolExecutor
from contextlib import closing
from dataclasses import replace
from functools import partial
import os
from pathlib import Path
import sqlite3

import pytest

from tests.support.followup_week_two import WeekTwoReceipt, WeekTwoSeed

pytestmark = pytest.mark.pr_critical
RECEIPT = WeekTwoReceipt("opening", "w2", '{"evidence":[1]}', '{"week":2}')


def version(path):
    with closing(sqlite3.connect(path.resolve(strict=True).as_uri() + "?mode=ro", uri=True)) as db:
        return db.execute("PRAGMA user_version").fetchone()[0]


def capture(path):
    with closing(sqlite3.connect(path)) as db:
        db.execute("PRAGMA user_version=7")
    return WeekTwoSeed.capture(path, RECEIPT)


def test_open_writer_cannot_change_cached_wal_snapshot_or_another_consumer(tmp_path):
    source = tmp_path / "live.db"
    with closing(sqlite3.connect(source)) as writer:
        assert writer.execute("PRAGMA journal_mode=WAL").fetchone() == ("wal",)
        initial = source.read_bytes()
        writer.execute("PRAGMA user_version=7")
        seed = WeekTwoSeed.capture(source, RECEIPT)
        writer.execute("PRAGMA user_version=122")
        assert version(source) == 122 and source.read_bytes() == initial
        assert (tmp_path / "live.db-wal").stat().st_size > 0
        first, second = tmp_path / "first.db", tmp_path / "second.db"
        receipt = seed.clone(first)
        assert version(first) == 7
        with closing(sqlite3.connect(first)) as private:
            private.execute("PRAGMA user_version=121")
        receipt.opening_match["evidence"].clear()
        receipt.inspection.clear()
        later = seed.clone(second)
        assert version(first) == 121 and version(second) == 7
        assert later.opening_match == {"evidence": [1]} and later.inspection == {"week": 2}
        seed.verify()


def test_clone_refuses_existing_sources_sidecars_and_links(tmp_path):
    source = tmp_path / "input.db"
    seed = capture(source)
    original = source.read_bytes()
    with pytest.raises(FileExistsError):
        seed.clone(source)
    target = tmp_path / "copy.db"
    for suffix in ("-journal", "-wal", "-shm"):
        sidecar = target.with_name(target.name + suffix)
        sidecar.write_bytes(b"foreign")
        with pytest.raises(FileExistsError, match="sidecar"):
            seed.clone(target)
        assert sidecar.read_bytes() == b"foreign" and not target.exists()
        sidecar.unlink()
    if os.name == "posix":
        target.symlink_to(source)
        with pytest.raises(FileExistsError):
            seed.clone(target)
        target.unlink()
        (tmp_path / "copy.db-wal").symlink_to(tmp_path / "absent")
        with pytest.raises(FileExistsError, match="sidecar"):
            seed.clone(target)
        assert not target.exists()
    assert source.read_bytes() == original


def test_capture_rejects_bad_readback_even_when_the_image_is_valid_sqlite(tmp_path, monkeypatch):
    source, other = tmp_path / "source.db", tmp_path / "other.db"
    seed = capture(source)
    seed.clone(other)
    with closing(sqlite3.connect(other)) as db:
        db.execute("PRAGMA user_version=122")
        assert db.execute("PRAGMA quick_check").fetchall() == [("ok",)]
    assert version(other) == 122 and version(source) == 7
    original = Path.read_bytes
    damaged_images = (seed.image[:-1], b"X" + seed.image[1:], other.read_bytes(), bytearray(seed.image))
    for image in damaged_images:
        def bad_read(path, damaged=image):
            return damaged if path.name == "backup.db" else original(path)

        with monkeypatch.context() as patch:
            patch.setattr(Path, "read_bytes", bad_read)
            with pytest.raises(AssertionError, match="W2 seed"):
                WeekTwoSeed.capture(source, RECEIPT)
        assert WeekTwoSeed.capture(source, RECEIPT) == seed
    assert set(tmp_path.iterdir()) == {source, other}


def test_reject_damaged_seed_and_damaged_copy_before_use(tmp_path, monkeypatch):
    seed = capture(tmp_path / "input.db")
    target = tmp_path / "copy.db"
    with pytest.raises(AssertionError, match="seed changed"):
        replace(seed, image=seed.image[:-1]).clone(target)
    with pytest.raises(AssertionError, match="immutable bytes"):
        replace(seed, digest=bytearray(seed.digest)).clone(target)
    assert not target.exists()
    original = Path.open

    def corrupt_before_readback(path, mode="r", *args, **kwargs):
        if path == target and mode == "rb":
            with original(path, "wb") as stream:
                stream.write(b"damaged")
        return original(path, mode, *args, **kwargs)

    monkeypatch.setattr(Path, "open", corrupt_before_readback)
    with pytest.raises(AssertionError, match="clone differs"):
        seed.clone(target)
    seed.verify()


def test_interrupted_sqlite_backup_is_discarded_and_retry_succeeds(tmp_path, monkeypatch):
    source = tmp_path / "source.db"
    with closing(sqlite3.connect(source)) as db:
        db.execute("CREATE TABLE sample AS SELECT zeroblob(100000) AS data")
        db.execute("PRAGMA user_version=7")
        db.commit()
    before = source.read_bytes()

    class Interrupted(sqlite3.Connection):
        def backup(self, target):
            def stop(status, remaining, total):
                assert 0 < remaining < total
                raise KeyboardInterrupt

            super().backup(target, pages=1, progress=stop)

    with monkeypatch.context() as patch:
        patch.setattr(sqlite3, "connect", partial(sqlite3.connect, factory=Interrupted))
        with pytest.raises(KeyboardInterrupt):
            WeekTwoSeed.capture(source, RECEIPT)
    assert list(tmp_path.iterdir()) == [source] and source.read_bytes() == before
    seed = WeekTwoSeed.capture(source, RECEIPT)
    seed.clone(tmp_path / "retry.db")
    assert version(tmp_path / "retry.db") == 7


def test_parallel_consumers_and_failed_consumer_leave_private_copies(tmp_path):
    seed = capture(tmp_path / "input.db")

    def consume(index):
        path = tmp_path / f"{index}.db"
        seed.clone(path)
        assert version(path) == 7
        with closing(sqlite3.connect(path)) as db:
            db.execute(f"PRAGMA user_version={index}")
        if index == 1:
            raise RuntimeError("consumer stopped")
        return version(path)

    with ThreadPoolExecutor(max_workers=3) as pool:
        failed, *others = [pool.submit(consume, index) for index in (1, 2, 3)]
        with pytest.raises(RuntimeError, match="consumer stopped"):
            failed.result()
        assert [f.result() for f in others] == [2, 3]
        race = [pool.submit(seed.clone, tmp_path / "same.db") for _ in range(2)]
        assert sum(f.exception() is None for f in race) == 1
        assert sum(isinstance(f.exception(), FileExistsError) for f in race) == 1
    assert consume(4) == 4 and version(tmp_path / "1.db") == 1
    seed.verify()
