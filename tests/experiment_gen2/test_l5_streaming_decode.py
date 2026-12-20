"""Checked bounded reads for L5 open/replay reconstruction."""

from contextlib import closing
import zlib

import pytest

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.ledger import G2IntegrityError

pytestmark = pytest.mark.pr_critical


def test_iter_blobs_preserves_order_duplicates_and_bounded_batches(tmp_path, monkeypatch):
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        texts = [f"record-{i}" for i in range(19)]
        ids = [store.put_blob(text) for text in texts]
        requested = [ids[i] for i in (0, 5, 5, 3, 10, 4, 17, 18, 5, 1)]
        original = store.get_blobs
        batches = []

        def observed(values):
            batches.append(tuple(values))
            return original(values)

        monkeypatch.setattr(store, "get_blobs", observed)
        actual = list(store.iter_blobs(iter(requested), batch_size=3))
        assert [d for d, _ in actual] == requested
        assert [text for _, text in actual] == [texts[ids.index(d)] for d in requested]
        assert [len(batch) for batch in batches] == [3, 3, 3, 1]
        assert list(store.iter_blobs([])) == []
        for invalid in (0, -1, 501, True, 1.5):
            with pytest.raises(ValueError, match="batch size"):
                list(store.iter_blobs(requested, batch_size=invalid))


@pytest.mark.parametrize("damage", ["missing", "wrong_hash", "trailing_bytes"])
def test_iter_blobs_fails_closed_in_a_later_batch(tmp_path, damage):
    with closing(L5Store(tmp_path / "store.sqlite", create=True)) as store:
        first = store.put_blob("first")
        second = store.put_blob("second")
        bad = store.put_blob("third")
        if damage == "missing":
            store.db.execute("DELETE FROM l5_blobs WHERE digest=?", (bad,))
        else:
            body = (zlib.compress(b"not-third") if damage == "wrong_hash"
                    else zlib.compress(b"third") + b"trailing")
            store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?", (body, bad))
        stream = store.iter_blobs((first, second, bad), batch_size=2)
        assert next(stream) == (first, "first")
        assert next(stream) == (second, "second")
        with pytest.raises(G2IntegrityError):
            next(stream)
