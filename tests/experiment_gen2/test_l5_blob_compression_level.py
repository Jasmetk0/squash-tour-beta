"""Physical zlib level is independent of Saved content identity."""
from contextlib import closing
import hashlib
import zlib

import pytest

from beta_engine.experiment_gen2.l5store import G2IntegrityError, L5Store

pytestmark = [pytest.mark.smoke, pytest.mark.pr_critical]


def body(store, digest):
    return store.db.execute("SELECT body FROM l5_blobs WHERE digest=?", (digest,)).fetchone()[0]


@pytest.mark.parametrize("level", [1, 3, 4, 5, 6, 9])
def test_level_preserves_digest_and_uses_existing_strict_reader(tmp_path, level):
    path = tmp_path / "career.sqlite"
    raw = ('{"message":"Příliš žluťoučký kůň","points":[1,2,3]}\n' * 100).encode()
    with closing(L5Store(path, create=True, compression_level=level)) as store:
        digest = store.put_blob(raw.decode())
        assert digest == hashlib.sha256(raw).hexdigest()
        assert body(store, digest) == zlib.compress(raw, level)
        with closing(store.fresh_reader()) as reader:
            assert reader.get_utf8_bytes(digest) == raw
    with closing(L5Store(path)) as reopened:
        assert reopened.get_blob(digest) == raw.decode()


def test_default_and_mixed_level_append_preserve_old_body_and_authentication(tmp_path):
    path = tmp_path / "career.sqlite"
    text = "old content" * 1000
    new = "new content" * 1000
    with closing(L5Store(path, create=True)) as store:
        old_digest = store.put_blob(text)
        old_packed = body(store, old_digest)
        assert old_packed == zlib.compress(text.encode(), 6)
    with closing(L5Store(path, compression_level=1)) as store:
        assert store.put_blob(text) == old_digest
        assert body(store, old_digest) == old_packed
        new_digest = store.put_blob(new)
        assert body(store, new_digest) == zlib.compress(new.encode(), 1)
        assert store.get_blob(old_digest) == text
        assert store.get_blob(new_digest) == new
        # The existing cold codec remains root-neutral and readable alongside zlib.
        store.compact_cold((new_digest,), preset=1)
        assert store.get_blob(new_digest) == new
    with closing(L5Store(path)) as store:
        assert store.get_blob(old_digest) == text
        assert store.get_blob(new_digest) == new
        store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?",
                         (zlib.compress(b"foreign bytes", 1), new_digest))
        with pytest.raises(G2IntegrityError, match="does not match its digest"):
            store.get_blob(new_digest)
        store.db.execute("UPDATE l5_blobs SET body=? WHERE digest=?",
                         (old_packed + b"trailing", old_digest))
        with pytest.raises(G2IntegrityError, match="truncated or has trailing"):
            store.get_blob(old_digest)


@pytest.mark.parametrize("level", [True, 0, 10, -1, "3", 3.0, None])
def test_invalid_level_does_not_create_store(tmp_path, level):
    path = tmp_path / "not-created.sqlite"
    with pytest.raises(ValueError, match="compression level"):
        L5Store(path, create=True, compression_level=level)
    assert not path.exists()


def test_screen_rejects_fast_but_large_and_slow_to_read_candidates():
    from tools.measure_gen2_blob_compression_20261222 import select_level

    def row(size, cpu, read):
        return dict(body_bytes=size, compress_cpu_s=cpu, inflate_verify_cpu_s=read)

    corpus = {"levels": {
        "6": row(1000, 10.0, 5.0),
        "1": row(1040, 2.0, 5.0),  # too large
        "3": row(1010, 3.0, 5.6),  # slower authenticated reads
        "4": row(1020, 6.0, 5.0),
        "5": row(1000, 9.5, 5.0),  # too little compression gain
    }}
    assert select_level(corpus) == 4
    corpus["levels"]["4"]["body_bytes"] = 1021
    assert select_level(corpus) is None

