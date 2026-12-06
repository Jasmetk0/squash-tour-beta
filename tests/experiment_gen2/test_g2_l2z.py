"""EXPERIMENT — DO NOT MERGE. Gen II-L2 opt-in compressed store (l2z): exact and fail-closed."""

import zlib

import pytest

from beta_engine.experiment_gen2 import l2
from beta_engine.experiment_gen2.ledger import GENESIS, G2IntegrityError, sha
from beta_engine.experiment_gen2.l2 import FORMAT_L2, FORMAT_L2Z, L2Store

TEXT = '{"rally":"Žluťoučký kůň","n":[1,2,3]}' * 200


@pytest.fixture
def stores(tmp_path):
    plain = L2Store(tmp_path / "plain.l2", create=True)
    packed = L2Store(tmp_path / "packed.l2", create=True, compress=True)
    yield plain, packed
    plain.close()
    packed.close()


def test_digests_and_links_are_identical_and_bytes_smaller(stores):
    plain, packed = stores
    results = []
    for store in stores:
        digest = store.put_blob("r", TEXT)
        link = store.put_entry("r", GENESIS, 1, TEXT)
        results.append((digest, link))
        assert store.fetch_blobs("r", [digest], {})[digest] == TEXT
        assert store.verify_entry("r", link, expected_seq=1)[2] == TEXT
    assert results[0] == results[1] and results[0][0] == sha(TEXT.encode())
    size = lambda s: s.db.execute("SELECT length(body) FROM g2_blobs").fetchone()[0]
    assert size(packed) * 10 < size(plain)
    fmt = lambda s: s.db.execute("SELECT value FROM g2_meta").fetchone()[0]
    assert (fmt(plain), fmt(packed)) == (FORMAT_L2, FORMAT_L2Z)
    # Reopening keeps the codec of the file, not of the caller's flag.
    again = L2Store(packed.path)
    assert again.compressed and again.fetch_blobs("r", [results[1][0]], {})[results[1][0]] == TEXT
    again.close()


@pytest.mark.parametrize("stored", [
    lambda raw: zlib.compress(raw.replace(b"rally", b"rallY", 1), 6),     # re-compressed different bytes
    lambda raw: zlib.compress(raw, 6)[:-3],                         # truncated stream
    lambda raw: zlib.compress(raw, 6) + b"extra",                   # trailing bytes
    lambda raw: b"not zlib at all",                                 # undecodable
    lambda raw: raw,                                                # plain bytes in a packed store
])
def test_every_packed_body_fails_closed(stores, stored):
    _, packed = stores
    digest = packed.put_blob("r", TEXT)
    link = packed.put_entry("r", GENESIS, 1, TEXT)
    raw = TEXT.encode()
    packed.db.execute("UPDATE g2_blobs SET body=?", (stored(raw),))
    packed.db.execute("UPDATE g2_entries SET body=?", (stored(raw),))
    with pytest.raises(G2IntegrityError):
        packed.fetch_blobs("r", [digest], {})
    with pytest.raises(G2IntegrityError):
        packed.verify_entry("r", link)


def test_decompression_is_bounded(stores, monkeypatch):
    _, packed = stores
    digest = packed.put_blob("r", TEXT)
    monkeypatch.setattr(l2, "MAX_BODY_BYTES", 1024)
    with pytest.raises(G2IntegrityError):
        packed.fetch_blobs("r", [digest], {})
