"""Integrity, ownership and bounded-memory behavior of the opt-in cold probe."""

from contextlib import closing

import pytest

from beta_engine.experiment_gen2.fax_replay_blob_memo import memoized_replay_blobs
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError


def _reader(path):
    stat = path.stat()
    store = L5Store.inspection_reader(str(path), "run", (stat.st_dev, stat.st_ino))
    store.db.execute("PRAGMA query_only=ON")
    return store


def test_identical_compressed_values_share_only_inside_one_query_only_snapshot(
    tmp_path,
):
    path = tmp_path / "generated.sqlite"
    with closing(L5Store(path, create=True)) as writer:
        digest = writer.put_blob("generated č")
        with (
            pytest.raises(ValueError, match="fresh query-only"),
            memoized_replay_blobs(writer),
        ):
            pytest.fail("A writer must not enable the memo")

    with closing(_reader(path)) as read:
        with memoized_replay_blobs(read, max_entries=1) as stats:
            read.db.execute("BEGIN")
            assert read.get_blob(digest) == "generated č"
            assert read.get_blob(digest) == "generated č"
            assert stats["hits"] == 1 and stats["misses"] == 1
            assert (
                read.counters.blobs_read == 2
                and read.counters.bytes_read == 2 * len("generated č".encode())
            )
            with pytest.raises(G2IntegrityError):
                read._inflate(digest, b"not compressed data")
            read.db.execute("ROLLBACK")
            read.db.execute("BEGIN")
            assert read.get_blob(digest) == "generated č"
            assert stats["hits"] == 1 and stats["misses"] == 3
            read.db.execute("ROLLBACK")
        assert "_inflate" not in vars(read)


@pytest.mark.parametrize("bound", ("bytes", "entries"))
def test_replay_memo_respects_bounds_and_never_uses_an_evicted_value(tmp_path, bound):
    path = tmp_path / "generated.sqlite"
    with closing(L5Store(path, create=True)) as writer:
        first = writer.put_blob("a" * 2048)
        second = writer.put_blob("b" * 2048)
    with closing(_reader(path)) as read:
        size = 1024 if bound == "bytes" else 16384
        with memoized_replay_blobs(read, max_bytes=size, max_entries=1) as stats:
            read.db.execute("BEGIN")
            for digest in (first, second, first):
                assert len(read.get_blob(digest)) == 2048
            read.db.execute("ROLLBACK")
        assert stats["hits"] == 0 and stats["misses"] == 3
        assert stats["peak_bytes"] <= size and stats["peak_entries"] <= 1
