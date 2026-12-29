"""Portable Full Archive graph validation and retry after read cancellation."""

from __future__ import annotations

import json
from contextlib import closing

import pytest

from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.portable_archive import (
    PortableArchiveError,
)


def _packed_document(store, document):
    return store.put_blob(json.dumps(document, sort_keys=True, separators=(",", ":")))


@pytest.mark.parametrize("kind, field, location", [
    ("g2.l5.page.v1", "segments", "pages"),
    ("g2.l5.segment.v1", "elements", "tail"),
])
def test_closed_history_requires_explicit_child_lists(tmp_path, kind, field, location):
    from beta_engine.experiment_gen2.portable.blobs import collect_reachable_blobs

    with closing(L5Store(tmp_path / "incomplete.sqlite", create=True)) as store:
        node = _packed_document(store, {"kind": kind, "seq": "tour.matches", "start": 0})
        closed = {"tour.matches": {location: [node], "base": 1}}
        summary = _packed_document(store, {"closed": closed})
        with pytest.raises(PortableArchiveError, match=field) as error:
            collect_reachable_blobs(store, [{"summary": summary}])
        assert error.value.code == "invalid_closed_sequence"


@pytest.mark.parametrize("source, code", [
    ("summary", "corrupt_source_blob"),
    ("manifest", "corrupt_source_blob"),
    ("manual", "corrupt_source_blob"),
    ("closed", "invalid_closed_sequence"),
])
def test_graph_rejects_non_object_metadata_with_a_structured_error(tmp_path, source, code):
    from beta_engine.experiment_gen2.l5_storage_health_types import MANIFEST_KEYS
    from beta_engine.experiment_gen2.portable.blobs import collect_reachable_blobs

    with closing(L5Store(tmp_path / "wrong-shape.sqlite", create=True)) as store:
        digest = _packed_document(store, {"closed": []} if source == "closed" else [])
        header = {
            "closed": {"summary": digest},
            "summary": {"summary": digest},
            "manifest": {"components": {MANIFEST_KEYS[0]: digest}},
            "manual": {"components": {"manual_standalone": digest}},
        }[source]
        with pytest.raises(PortableArchiveError) as error:
            collect_reachable_blobs(store, [header])
        assert error.value.code == code


@pytest.mark.parametrize("source", ["manifest", "manual"])
def test_archive_cancel_between_component_reads_preserves_retry(tmp_path, source):
    from beta_engine.experiment_gen2.l5_storage_health_types import MANIFEST_KEYS
    from beta_engine.experiment_gen2.portable.blobs import collect_reachable_blobs

    with closing(L5Store(tmp_path / "components.sqlite", create=True)) as store:
        members = [_packed_document(store, {"match": index}) for index in range(2)]
        if source == "manual":
            key = "manual_standalone"
            documents = [{"match_refs": [{"digest": member}]} for member in members]
        else:
            key = MANIFEST_KEYS[0]
            documents = [{"seqs": {"tour.matches": {"window": [member]}}} for member in members]
        metadata = [_packed_document(store, document) for document in documents]
        headers = [{"components": {key: digest}} for digest in metadata]
        with pytest.raises(PortableArchiveError) as error:
            collect_reachable_blobs(store, headers, cancel_check=lambda: store.counters.blobs_read >= 1)
        assert error.value.code == "operation_cancelled"
        assert store.counters.blobs_read == 1
        reachable, authenticated = collect_reachable_blobs(store, reversed(headers))
        assert reachable == tuple(sorted(members + metadata))
        assert authenticated == set(metadata)


@pytest.mark.parametrize("page_size, reads", [(64, 2), (2, 3)])
def test_archive_cancel_before_next_closed_segment_and_retry(tmp_path, monkeypatch, page_size, reads):
    from beta_engine.experiment_gen2 import l5store
    from beta_engine.experiment_gen2.portable.blobs import collect_reachable_blobs

    monkeypatch.setattr(l5store, "PAGE", page_size)
    with closing(L5Store(tmp_path / "closed.sqlite", create=True)) as store:
        sequence = l5store.ClosedSeq("tour.matches")
        members = [_packed_document(store, {"match": index}) for index in range(2)]
        segments = [sequence.append(store, [digest], [], start=i) for i, digest in enumerate(members)]
        summary = _packed_document(store, {"closed": {sequence.name: sequence.to_json()}})
        headers = [{"summary": summary}]
        with pytest.raises(PortableArchiveError) as error:
            collect_reachable_blobs(store, headers, cancel_check=lambda: store.counters.blobs_read >= reads)
        assert error.value.code == "operation_cancelled"
        assert store.counters.blobs_read == reads  # summary, optional page, first segment
        reachable, authenticated = collect_reachable_blobs(store, headers)
        assert reachable == tuple(sorted([summary, *sequence.pages, *segments, *members]))
        assert authenticated == {summary, *sequence.pages, *segments}
