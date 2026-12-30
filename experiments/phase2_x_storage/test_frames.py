"""Focused codec, address and exact-byte tests for the X laboratory."""
from hashlib import sha256
import json
import lzma

import pytest

from experiments.phase2_x_storage.frames import MAX_FRAME, MAX_WHOLE, pack, split, unpack


def _slot(rows):
    return b'{"accepted":[' + b",".join(rows) + b'],"authorities":[],"extra":-0.00}'


def _records(frames):
    for body, entries in frames:
        last = 0
        for mid, start, size, digest in entries:
            assert last <= start < start + size <= len(body)
            last = start + size
            record = body[start:last]
            assert sha256(record).hexdigest() == digest
            assert json.loads(record)["match_id"] == mid
            yield record


@pytest.mark.parametrize("width", [0, 1, 2, 4, 8])
def test_original_slices_across_unicode_numbers_and_nested_decoys(width):
    rows = [
        ('{"result": {"notes":"č🎾],\\"authorities\\":[", "n":-1.20e-09},'
         '"extra":{"match_id":"decoy"},"match_id":"m' + str(i) + '\\u00e1"}').encode()
        for i in range(17)
    ]
    raw = _slot(rows)
    frames = split(raw, width)
    assert b"".join(body for body, _ in frames) == raw
    assert list(_records(frames)) == rows
    if width:
        assert all(len(entries) <= width for _, entries in frames)
        assert frames[-1][1] == []  # metadata only
    else:
        assert len(frames) == 1


@pytest.mark.parametrize("raw", [
    b"", b"\xff", _slot([]), _slot([b"null"]), b'{"accepted":[',
    _slot([b'{"match_id":"a"}', b'{"unknown":1}']),
    _slot([b'{"match_id":"a","match_id":"b"}']),
    b'{"accepted":[{"match_id":"a"}],"accepted":[]}',
    b'{"accepted":[{"match_id":"a"},]}',
    b'{"accepted":[{"match_id":"a"}],"truncated":',
])
def test_no_partial_directory_for_opaque_payload(raw):
    assert split(raw, 1) == [(raw, [])]


def test_duplicate_identity_rejected():
    with pytest.raises(ValueError, match="duplicate"):
        split(_slot([b'{"match_id":"x"}'] * 2), 1)


def test_overflow_preserves_opaque_bytes_and_complete_groups():
    big = b'{"match_id":"a","data":"' + b"x" * (MAX_FRAME // 2) + b'"}'
    rows = [big, big.replace(b'"a"', b'"b"')]
    frames = split(_slot(rows), 8)
    assert [len(e) for _, e in frames] == [1, 1, 0]
    assert list(_records(frames)) == rows
    raw = _slot([big[:-2] + b"x" * (MAX_FRAME // 2) + b'"}', rows[1]])
    opaque = split(raw, 1)
    assert all(len(body) <= MAX_FRAME and not entries for body, entries in opaque)
    assert b"".join(body for body, _ in opaque) == raw
    assert len(split(raw, 0)[0][1]) == 2


@pytest.mark.parametrize("codec", ["zlib", "xz", "bz2"])
def test_one_complete_authenticated_stream(codec):
    for raw in (b"", b"rally\x00" * 10000):
        body = pack(raw, codec)
        digest = sha256(raw).hexdigest()
        assert unpack(body, codec, len(raw), digest) == raw
        for bad in (body[:-1], body + b"x", body + body, b"wrong", b""):
            with pytest.raises(ValueError):
                unpack(bad, codec, len(raw), digest)
        with pytest.raises(ValueError):
            unpack(body, codec, len(raw), "0" * 64)
        for size in (-1, True, 1.0, MAX_FRAME + 1, 10**80, len(raw) + 1):
            with pytest.raises(ValueError):
                unpack(body, codec, size, digest)


@pytest.mark.parametrize("codec", ["zlib", "xz", "bz2"])
def test_expansion_beyond_claim_is_rejected(codec):
    body = pack(b"a" * (1 << 20), codec)
    with pytest.raises(ValueError):
        unpack(body, codec, 1, sha256(b"a").hexdigest())


def test_ceiling_is_explicit_and_xz_dictionary_is_bounded():
    raw = b"x" * (MAX_FRAME + 1)
    body = pack(raw, "zlib")
    digest = sha256(raw).hexdigest()
    with pytest.raises(ValueError):
        unpack(body, "zlib", len(raw), digest)
    assert unpack(body, "zlib", len(raw), digest, limit=MAX_WHOLE) == raw
    with pytest.raises(ValueError):
        unpack(body, "zlib", len(raw), digest, limit=MAX_WHOLE + 1)
    # A tiny stream with a 16 MiB dictionary also needs decoder bookkeeping.
    huge_dict = lzma.compress(b"a", filters=[{"id": lzma.FILTER_LZMA2, "dict_size": 16 << 20}])
    with pytest.raises(ValueError):
        unpack(huge_dict, "xz", 1, sha256(b"a").hexdigest())


def test_reject_unknown_parameters():
    for width in (-1, 3, 0.0, False):
        with pytest.raises(ValueError):
            split(b"a", width)
    with pytest.raises(ValueError):
        pack(b"a", "unknown")
    with pytest.raises(ValueError):
        unpack(b"a", "unknown", 1, sha256(b"a").hexdigest())
