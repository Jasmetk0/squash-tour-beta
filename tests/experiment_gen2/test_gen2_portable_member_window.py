"""Compatibility of immutable ZIP payloads with seekable member writes."""
import hashlib
import io
import random
import zipfile
from threading import Event

import pytest

from beta_engine.experiment_gen2.portable import container
from beta_engine.experiment_gen2.portable.models import PortableArchiveError
from beta_engine.experiment_gen2.portable.snapshots import collect_full_snapshot
from beta_engine.experiment_gen2.portable.standalone import (
    export_full_archive,
    preview_full_export,
)
from tests.support.gen2_portable_support import file_sha256, make_managed_registry


def _result(data):
    return len(data), hashlib.sha256(data).hexdigest()


@pytest.mark.parametrize("zip64", [False, True])
def test_stored_body_matches_direct_zip_even_after_header_patch(monkeypatch, zip64):
    payload = b"x" * (512 * 1024)
    if zip64:
        monkeypatch.setattr(zipfile, "ZIP64_LIMIT", 1024)

    def write_members(sink, window):
        with zipfile.ZipFile(sink, mode="w", allowZip64=True) as archive:
            container.write_zip_member(archive, "blobs/" + "a" * 64, payload, window=window)
            container.write_zip_member(archive, "manifest.json", b"{}", window=window)

    plain = io.BytesIO()
    write_members(plain, None)
    expected = plain.getvalue()
    for sink in (None, io.BytesIO()):
        stream = container._MemberWindowHashStream(sink)
        write_members(stream, stream)
        assert stream.finalize() == _result(expected)
        if sink is not None:
            assert sink.getvalue() == expected


@pytest.mark.parametrize("kind", ["mutable", "view", "readonly"])
def test_mutable_payload_is_a_snapshot_even_through_readonly_view(kind):
    data = bytearray(b"u" * (512 * 1024))
    expected = b"head" + bytes(data)
    payload = data if kind == "mutable" else memoryview(data)
    if kind == "readonly":
        payload = payload.toreadonly()
    stream = container._MemberWindowHashStream(None)
    stream.write(b"head")
    stream.write(payload)
    data[10] = 0
    assert stream.finalize() == _result(expected)


@pytest.mark.parametrize("extra", [b"", b"append", b"a" * (512 * 1024)])
def test_stored_body_without_prefix_and_optional_append(extra):
    body = b"d" * (512 * 1024)
    stream = container._MemberWindowHashStream(None)
    assert stream.write(body) == len(body)
    assert stream.seek(-5, io.SEEK_END) == len(body) - 5
    assert stream.seek(5, io.SEEK_CUR) == len(body)
    if extra:
        assert stream.write(extra) == len(extra)
    assert stream.finalize() == stream.finalize() == _result(body + extra)


def test_seeks_across_large_body_match_random_access_file():
    rng = random.Random(231)
    expected, sink = io.BytesIO(), io.BytesIO()
    stream = container._MemberWindowHashStream(sink)
    for i in range(12):
        base = expected.tell()
        size = 8 * 1024**2 if i == 0 else 300 * 1024
        prefix = rng.randbytes(63)
        body = rng.randbytes(size)
        for data in (prefix, body):
            assert stream.write(data) == expected.write(data)
        if i == 0:
            # Patch across the header boundary and beyond the original body.
            assert stream.seek(base + 61) == expected.seek(base + 61)
            span = rng.randbytes(size + 10)
            assert stream.write(span) == expected.write(span)
        for _ in range(24):
            target = base + rng.randrange(size + 1024)
            whence = rng.choice((io.SEEK_SET, io.SEEK_CUR, io.SEEK_END))
            offset = target - (0, expected.tell(), len(expected.getbuffer()))[whence]
            assert stream.seek(offset, whence) == expected.seek(offset, whence)
            patch = rng.randbytes(rng.randrange(1, 200))
            assert stream.write(patch) == expected.write(patch)
        assert stream.seek(0, io.SEEK_END) == expected.seek(0, io.SEEK_END)
        stream.commit_window()
        stream.commit_window()
        with pytest.raises(io.UnsupportedOperation):
            stream.seek(base)
        assert stream.tell() == expected.tell()
    assert stream.finalize() == _result(expected.getvalue())
    assert sink.getvalue() == expected.getvalue()


@pytest.mark.parametrize("failure", ["short", "none", "exception"])
@pytest.mark.parametrize("after_header", [False, True])
def test_incomplete_sink_write_is_not_retried(failure, after_header):
    body = b"d" * (512 * 1024)

    class Sink(io.BytesIO):
        def write(self, data):
            if after_header and self.tell() == 0:
                return super().write(data)
            if after_header:
                # The fast path must retain the exact immutable input.
                assert data is body
            partial = super().write(data[:3])
            if failure == "short":
                return partial
            if failure == "none":
                return None
            raise OSError("disk full")

    sink = Sink()
    stream = container._MemberWindowHashStream(sink)
    stream.write(b"head")
    stream.write(body)
    stream.seek(0)
    stream.write(b"HEAD")
    stream.seek(0, io.SEEK_END)
    with pytest.raises(OSError if failure == "exception" else PortableArchiveError) as error:
        stream.commit_window()
    if failure != "exception":
        assert error.value.code == "storage_unavailable"
    for operation in (stream.commit_window, stream.finalize):
        with pytest.raises(PortableArchiveError, match="Cannot resume"):
            operation()
    assert sink.getvalue() == (b"HEAD" + body[:3] if after_header else b"HEA")


def test_retry_after_flush_failure_only_flushes_committed_bytes():
    class Sink(io.BytesIO):
        attempts = 0

        def flush(self):
            self.attempts += 1
            if self.attempts == 1:
                raise OSError("flush failed")
            return super().flush()

    sink = Sink()
    stream = container._MemberWindowHashStream(sink)
    body = b"x" * (512 * 1024)
    stream.write(b"head")
    stream.write(body)
    with pytest.raises(OSError, match="flush failed"):
        stream.finalize()
    assert sink.getvalue() == b"head" + body
    assert stream.finalize() == _result(b"head" + body)
    assert sink.attempts == 2
    assert sink.getvalue() == b"head" + body


@pytest.mark.parametrize("budget", ["DEFAULT_MAX_ARCHIVE_BYTES", "MAX_ZIP_DIRECTORY_BYTES"])
def test_limit_includes_large_payload_before_any_sink_io(monkeypatch, budget):
    sink = io.BytesIO()
    stream = container._MemberWindowHashStream(sink)
    data = b"x" * (512 * 1024)
    monkeypatch.setattr(container, budget, len(data))
    stream.write(b"h")
    stream.write(data)
    with pytest.raises(PortableArchiveError) as error:
        stream.finalize()
    assert error.value.code == "archive_too_large"
    assert sink.getvalue() == b""


@pytest.mark.parametrize("operation", ["write", "seek", "commit_window", "finalize"])
@pytest.mark.parametrize("during", ["header", "body", "flush"])
def test_sink_cannot_reenter_member_window(operation, during):
    """The two sink writes must cover precisely the bytes hashed."""
    body = b"b" * (512 * 1024)
    attempts = []

    class Sink(io.BytesIO):
        def attempt(self):
            attempts.append(operation)
            args = {"write": (b"x",), "seek": (0,)}.get(operation, ())
            with pytest.raises(io.UnsupportedOperation, match="ZIP"):
                getattr(stream, operation)(*args)

        def write(self, data):
            size = super().write(data)
            if during == ("body" if data is body else "header"):
                self.attempt()
            return size

        def flush(self):
            if during == "flush":
                self.attempt()
            super().flush()

    sink = Sink()
    stream = container._MemberWindowHashStream(sink)
    stream.write(b"H")
    stream.write(body)
    stream.commit_window()
    assert stream.finalize() == _result(b"H" + body)
    assert attempts == [operation]
    assert stream.tell() == sink.tell()
    assert sink.getvalue() == b"H" + body


def test_sink_cannot_patch_the_header_before_the_hash():
    body = b"x" * (512 * 1024)

    class Sink(io.BytesIO):
        def write(self, data):
            size = super().write(data)
            if data is not body:
                with pytest.raises(TypeError):
                    data[0] = 0
            return size

    sink = Sink()
    stream = container._MemberWindowHashStream(sink)
    stream.write(b"H")
    stream.write(body)
    stream.commit_window()
    assert stream.finalize() == _result(sink.getvalue())


def test_stored_zip_digest_matches_accepted_bytes_even_if_sink_mutates_header_backing():
    body = b"x" * (512 * 1024)
    name = "blobs/" + "a" * 64

    class Sink(io.BytesIO):
        header_owner = None
        received_body = False

        def write(self, data):
            size = super().write(data)
            if self.header_owner is None:
                view = memoryview(data)
                assert view.readonly
                self.header_owner = view.obj
            elif data is body:
                self.received_body = True
                # The earlier read-only view can still expose a mutable owner.
                if isinstance(self.header_owner, bytearray):
                    self.header_owner[0] ^= 1
            return size

    sink = Sink()
    stream = container._MemberWindowHashStream(sink)
    with zipfile.ZipFile(stream, mode="w") as archive:
        container.write_zip_member(archive, name, body, window=stream)
    result = stream.finalize()
    assert sink.received_body
    with zipfile.ZipFile(sink) as archive:
        assert archive.read(name) == body
    assert result == _result(sink.getvalue())


@pytest.mark.parametrize("failure", [None, "short", "error"])
def test_mutable_prefix_is_written_in_bounded_immutable_parts(failure):
    chunk = container.STREAM_CHUNK_BYTES
    prefix = bytearray(b"p" * (2 * chunk + 5))
    body = b"b" * (512 * 1024)

    class Sink(io.BytesIO):
        def write(self, data):
            if data is not body:
                assert type(data) is bytes and len(data) <= chunk
            if failure and self.tell() == chunk:
                size = super().write(data[:3])
                if failure == "error":
                    raise OSError("no space left")
                return size
            return super().write(data)

    sink = Sink()
    stream = container._MemberWindowHashStream(sink)
    stream.write(prefix)
    stream.write(body)
    if failure:
        with pytest.raises(OSError if failure == "error" else PortableArchiveError):
            stream.finalize()
        with pytest.raises(PortableArchiveError, match="Cannot resume"):
            stream.finalize()
        assert sink.getvalue() == prefix[:chunk + 3]
    else:
        assert stream.finalize() == _result(prefix + body)
        assert sink.getvalue() == prefix + body


@pytest.mark.parametrize("fail_body", [False, True])
def test_zipfile_close_after_a_sink_error_does_not_copy_the_payload(fail_body):
    body = b"d" * (1024 * 1024)
    disk_full = OSError("no space left")
    sizes = []

    class Sink(io.BytesIO):
        def write(self, data):
            if (data is body) == fail_body:
                raise disk_full
            return super().write(data)

    class Window(container._MemberWindowHashStream):
        def write(self, data):
            result = super().write(data)
            sizes.append(len(self._buf))
            return result

    sink = Sink()
    stream = Window(sink)
    with pytest.raises(OSError) as exc, zipfile.ZipFile(stream, mode="w") as archive:
        container.write_zip_member(archive, "blobs/" + "a" * 64, body, window=stream)
    assert exc.value is disk_full
    assert max(sizes) < 4096
    assert not stream._tail
    with pytest.raises(PortableArchiveError, match="Cannot resume"):
        stream.finalize()
    assert len(sink.getvalue()) < 512


@pytest.mark.parametrize("preview", [False, True])
def test_zipfile_close_after_archive_overflow_does_not_copy_the_payload(monkeypatch, preview):
    body = b"d" * (1024 * 1024)
    monkeypatch.setattr(container, "DEFAULT_MAX_ARCHIVE_BYTES", len(body))
    sizes = []

    class Window(container._MemberWindowHashStream):
        def write(self, data):
            result = super().write(data)
            sizes.append(len(self._buf))
            return result

    sink = io.BytesIO()
    stream = Window(None if preview else sink)
    with pytest.raises(PortableArchiveError) as exc, zipfile.ZipFile(stream, mode="w") as archive:
        container.write_zip_member(archive, "blobs/" + "a" * 64, body, window=stream)
    assert exc.value.code == "archive_too_large"
    assert max(sizes) < 4096
    assert not stream._tail
    with pytest.raises(PortableArchiveError, match="Cannot resume"):
        stream.finalize()
    assert sink.getvalue() == b""


@pytest.fixture
def manual_source(tmp_path):
    registry = make_managed_registry(tmp_path / "source")
    created = registry.create(command_id="cancel-export", name="Manual", package_key=None)
    source = registry.open(created.run_id, created.branch_id).path
    identity, digest = source.stat(), file_sha256(source)
    yield source
    assert (source.stat().st_dev, source.stat().st_ino) == (identity.st_dev, identity.st_ino)
    assert file_sha256(source) == digest


@pytest.mark.parametrize("operation", ["preview", "memory", "file"])
def test_cancel_on_final_packaging_progress(manual_source, tmp_path, operation):
    preview = preview_full_export(manual_source)
    cancelled = Event()

    def progress(stage, current, total):
        if stage == "packaging" and current == total:
            cancelled.set()

    target = tmp_path / "export.sqg2"
    with pytest.raises(PortableArchiveError) as exc:
        if operation == "preview":
            preview_full_export(manual_source, progress=progress, cancel_check=cancelled.is_set)
        else:
            export_full_archive(
                manual_source, target if operation == "file" else None,
                expected_branch_heads=preview["expected_branch_heads"],
                expected_archive_digest=preview["archive_digest"],
                progress=progress, cancel_check=cancelled.is_set,
            )
    assert cancelled.is_set()
    assert exc.value.code == "operation_cancelled"
    assert not target.exists()
    assert not list(tmp_path.glob(".gen2-export-*"))
    assert preview_full_export(manual_source) == preview


@pytest.mark.parametrize("when", ["manifest", "flush"])
def test_cancel_at_zip_finalization(manual_source, when):
    cancelled = Event()

    class Sink(io.BytesIO):
        flushed = False

        def write(self, data):
            size = super().write(data)
            if when == "manifest" and b"manifest.json" in data:
                cancelled.set()
            return size

        def flush(self):
            self.flushed = True
            super().flush()
            if when == "flush":
                cancelled.set()

    sink = Sink()
    snapshot = collect_full_snapshot(manual_source)
    with pytest.raises(PortableArchiveError) as exc:
        container.stream_archive_with_digest(manual_source, snapshot, sink, cancel_check=cancelled.is_set)
    assert exc.value.code == "operation_cancelled"
    assert sink.flushed == (when == "flush")
    if sink.flushed:
        with zipfile.ZipFile(sink) as archive:
            assert archive.testzip() is None
