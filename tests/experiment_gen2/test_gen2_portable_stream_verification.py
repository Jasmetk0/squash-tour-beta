"""Verify resource boundaries in the v1 readers without large fixtures."""

import hashlib
import lzma
import zlib

import pytest

from beta_engine.experiment_gen2.portable import packed_blob
from beta_engine.experiment_gen2.portable.blobs import BlobReferences
from beta_engine.experiment_gen2.portable.models import PortableArchiveError


@pytest.mark.parametrize("codec,pack", [("zlib", zlib.compress), ("xz", lzma.compress)])
def test_packed_blob_stream_preserves_codec_and_exact_decoded_limit(monkeypatch, codec, pack):
    # Put a UTF-8 character across the output block boundary.
    data = b"x" * (packed_blob._BLOCK - 1) + "č".encode() + b"\n"
    digest = hashlib.sha256(data).hexdigest()
    body = pack(data)
    monkeypatch.setattr(packed_blob, "MAX_BODY_BYTES", len(data))
    assert packed_blob.verify_packed_blob(digest, body) == codec
    monkeypatch.setattr(packed_blob, "MAX_BODY_BYTES", len(data) - 1)
    with pytest.raises(PortableArchiveError) as error:
        packed_blob.verify_packed_blob(digest, body)
    assert error.value.code == "archive_too_large"


@pytest.mark.parametrize("pack", [zlib.compress, lzma.compress])
def test_packed_blob_stream_checks_complete_input_and_utf8(pack):
    data = b"x" * (packed_blob._BLOCK * 2)
    digest = hashlib.sha256(data).hexdigest()
    body = pack(data)
    assert packed_blob.verify_packed_blob(digest, body)
    for incomplete in (body[:-1], body + b"suffix"):
        with pytest.raises(PortableArchiveError, match="truncated|trailing"):
            packed_blob.verify_packed_blob(digest, incomplete)

    non_utf8 = data + b"\xc3"
    with pytest.raises(PortableArchiveError, match="integrity verification"):
        packed_blob.verify_packed_blob(hashlib.sha256(non_utf8).hexdigest(), pack(non_utf8))


def test_common_closed_page_is_read_once_and_keeps_sequence_ownership():
    class Store:
        blobs = {
            "first": {"closed": {"tour.matches": {"pages": ["page"]}}},
            "second": {"closed": {"tour.matches": {"pages": ["page"]}}},
            "foreign": {"closed": {"tour.rankings": {"pages": ["page"]}}},
            "page": {"kind": "g2.l5.page.v1", "seq": "tour.matches", "segments": ["segment"]},
            "segment": {"kind": "g2.l5.segment.v1", "seq": "tour.matches", "elements": ["result"]},
        }

        def __init__(self):
            self.reads = []

        def get_json(self, digest):
            self.reads.append(digest)
            return self.blobs[digest]

    store = Store()
    references = BlobReferences()
    references.add_header({"summary": "first"})
    references.add_header({"summary": "second"})
    reachable, _ = references.walk(store)
    assert reachable == {"first", "second", "page", "segment", "result"}
    assert store.reads.count("page") == store.reads.count("segment") == 1

    references.add_header({"summary": "foreign"})
    with pytest.raises(PortableArchiveError, match="foreign kind/seq"):
        references.walk(store)
