"""Portable Full Archive publication and serialized byte budgets."""

from __future__ import annotations

import io
import zipfile

import pytest

from beta_engine.experiment_gen2.portable_archive import (
    PortableArchiveError,
    export_full_archive,
    preview_full_export,
)
from tests.support.gen2_portable_support import (
    file_sha256 as _file_sha,
)
from tests.support.gen2_portable_support import (
    make_managed_registry as _make_registry,
)


@pytest.mark.parametrize("name", ["meta.json", "branches.json", "revisions.jsonl", "manifest.json", "blobs/" + "a" * 64])
def test_export_enforces_reader_member_limits_before_compression(monkeypatch, name):
    from beta_engine.experiment_gen2.portable import container

    monkeypatch.setattr(container, "MAX_METADATA_MEMBER_BYTES", 128)
    monkeypatch.setattr(container, "MAX_SINGLE_BLOB_BYTES", 256)
    limit = 256 if name.startswith("blobs/") else 128
    with zipfile.ZipFile(io.BytesIO(), "w") as archive:
        with pytest.raises(PortableArchiveError) as error:
            container.write_zip_member(archive, name, b"a" * (limit + 1))
        assert error.value.code == "archive_too_large"
        assert not archive.infolist()
        container.write_zip_member(archive, name, b"a" * limit)
        assert archive.getinfo(name).file_size == limit
        expected = zipfile.ZIP_STORED if name.startswith("blobs/") else zipfile.ZIP_DEFLATED
        assert archive.getinfo(name).compress_type == expected


@pytest.mark.parametrize("directory", [False, True])
def test_export_never_finalizes_after_a_short_write(directory):
    from beta_engine.experiment_gen2.portable.container import _MemberWindowHashStream

    class ShortSink(io.BytesIO):
        def write(self, data):
            return super().write(data[:-1])

    sink = ShortSink()
    stream = _MemberWindowHashStream(sink)
    stream.write(b"payload")
    with pytest.raises(PortableArchiveError) as error:
        if directory:
            stream.finalize()
        else:
            stream.commit_window()
    assert error.value.code == "storage_unavailable"
    with pytest.raises(PortableArchiveError, match="Cannot resume"):
        stream.finalize()
    assert sink.getvalue() == b"payloa"


def test_stream_export_never_truncates_its_source(tmp_path):
    from beta_engine.experiment_gen2.portable.container import write_archive_stream

    source = tmp_path / "career.sqlite"
    source.write_bytes(b"untouched")
    with pytest.raises(FileExistsError):
        write_archive_stream(source, None, source)
    assert source.read_bytes() == b"untouched"


def test_full_export_budget_includes_directory_and_leaves_no_published_file(tmp_path, monkeypatch):
    from beta_engine.experiment_gen2.portable import container

    registry = _make_registry(tmp_path / "source")
    created = registry.create(command_id="create-budget-probe", name="Budget Probe", package_key=None)
    source = registry.open(created.run_id, created.branch_id).path
    before = _file_sha(source)
    preview = preview_full_export(source)
    budget = preview["archive_size_bytes"]
    destination = tmp_path / "bounded.sqg2"
    evidence = dict(expected_branch_heads=preview["expected_branch_heads"],
                    expected_archive_digest=preview["archive_digest"])
    monkeypatch.setattr(container, "DEFAULT_MAX_ARCHIVE_BYTES", budget - 1)
    with pytest.raises(PortableArchiveError) as error:
        preview_full_export(source)
    assert error.value.code == "archive_too_large"
    with pytest.raises(PortableArchiveError) as error:
        export_full_archive(source, destination, **evidence)
    assert error.value.code == "archive_too_large"
    assert not destination.exists()
    assert not list(tmp_path.glob(".gen2-export-*"))
    assert _file_sha(source) == before

    monkeypatch.setattr(container, "DEFAULT_MAX_ARCHIVE_BYTES", budget)
    assert preview_full_export(source) == preview
    receipt, raw = export_full_archive(source, destination, **evidence)
    assert raw is None and receipt == preview
    assert destination.stat().st_size == budget
    assert _file_sha(destination) == preview["archive_digest"]
    assert _file_sha(source) == before


def test_revision_budget_includes_the_last_newline(monkeypatch):
    from types import SimpleNamespace
    from beta_engine.experiment_gen2.portable import container

    snapshot = SimpleNamespace(revisions=[("one", "branch", 1, "a" * 64, "{}"),
                                         ("two", "branch", 2, "b" * 64, "{}")])
    data = container._serialize_revisions(snapshot)
    assert data.endswith(b"\n") and data.count(b"\n") == 2
    monkeypatch.setattr(container, "MAX_METADATA_MEMBER_BYTES", len(data))
    assert container._serialize_revisions(snapshot) == data
    monkeypatch.setattr(container, "MAX_METADATA_MEMBER_BYTES", len(data) - 1)
    with pytest.raises(PortableArchiveError) as error:
        container._serialize_revisions(snapshot)
    assert error.value.code == "archive_too_large"
