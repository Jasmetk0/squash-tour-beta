"""Verify resource boundaries in the v1 readers without large fixtures."""

import hashlib
import lzma
import zlib
from concurrent.futures import ThreadPoolExecutor
from threading import Event

import pytest

from beta_engine.experiment_gen2.portable import packed_blob
from beta_engine.experiment_gen2.portable.blobs import BlobReferences
from beta_engine.experiment_gen2.portable.models import PortableArchiveError
from beta_engine.experiment_gen2.portable.staging import _runtime_validation_slot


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


@pytest.mark.parametrize("codec,pack", [("zlib", zlib.compress), ("xz", lzma.compress)])
def test_chunked_packed_blob_checks_complete_member(codec, pack):
    data = b"valid UTF-8\n" * 131_072
    body = pack(data)
    digest = hashlib.sha256(data).hexdigest()

    def chunks(raw):
        return (raw[i : i + 3] for i in range(0, len(raw), 3))

    assert packed_blob.verify_packed_blob_stream(digest, chunks(body)) == codec
    for incomplete in (body[:-1], body + b"suffix"):
        with pytest.raises(PortableArchiveError, match="truncated|trailing"):
            packed_blob.verify_packed_blob_stream(digest, chunks(incomplete))


def test_parallel_runtime_validation_wait_can_be_cancelled():
    waiting = Event()

    def cancel_after_wait():
        waiting.set()
        return True

    def validate_waiting():
        with _runtime_validation_slot(cancel_after_wait):
            pytest.fail("A cancelled validation obtained the occupied runtime slot")

    with ThreadPoolExecutor(max_workers=1) as pool, _runtime_validation_slot(None):
        future = pool.submit(validate_waiting)
        assert waiting.wait(timeout=5)
        with pytest.raises(PortableArchiveError) as error:
            future.result(timeout=5)
        assert error.value.code == "operation_cancelled"
    with _runtime_validation_slot(None):
        pass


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
