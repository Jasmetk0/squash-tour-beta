"""Tiny byte fixtures only. No career generation or long scale timing in pytest."""
from types import SimpleNamespace

import pytest

from experiments.phase2_x_storage.scale import (
    DISK_FLOOR, RAM_FLOOR, Pressure, _batches, _budget, _sources, _verify_ids, _year,
)
from experiments.phase2_x_storage.store import EMPTY, Store, sha


def _case():
    records = [b'{"match_id":"one","extra": -0.10e+2}',
               '{"match_id":"two","extra":"č"}'.encode(), b'{"match_id":"three"}']
    slot = b'{"accepted":[' + b",".join(records) + b'],"scheduled":[]}'
    key = sha(slot)
    view = {"matches": [dict(mid=mid, digest=key) for mid in ("one", "two", "three")]}
    return SimpleNamespace(views=[view, view]), {key: slot}, records


def test_two_years_use_distinct_ids_and_keep_source_lexemes(tmp_path):
    corpus, blobs, records = _case()
    inputs = _sources(corpus, blobs, lambda: None)
    batches = list(_batches(1, 2, inputs, lambda: None))
    (end, years, size), = batches
    assert end == 2 and len(years) == 2
    assert years[0] == _year(1, inputs)
    batch = {sha(raw): raw for year, _, _ in years for raw in year.values()}
    assert len(batch) == 156 and size == sum(map(len, batch.values()))
    envelopes = [sample for _, _, samples in years for sample in samples.values()]
    assert all(sum(raw in envelope for envelope in envelopes) == 1 for raw in records)
    ids = set()
    with Store(tmp_path) as store:
        pin = store.put("small", EMPTY, batch)
    with Store(tmp_path) as reader:
        assert reader.verify(pin) == 156
        for year in years:
            _verify_ids(reader, *year, ids)
        assert len(ids) == 159
        with pytest.raises(ValueError, match="repeated synthetic ID"):
            _verify_ids(reader, *years[0], ids)


def test_sampling_rejects_bad_source_digest_or_incomplete_match_set():
    corpus, blobs, _ = _case()
    key, = blobs
    with pytest.raises(ValueError, match="source slot"):
        _sources(corpus, {key: blobs[key] + b" "}, lambda: None)
    corpus.views[0]["matches"].pop()
    with pytest.raises(ValueError, match="coverage"):
        _sources(corpus, blobs, lambda: None)


def test_low_or_unavailable_resources_stop_before_writing():
    _budget(RAM_FLOOR, DISK_FLOOR)
    for memory, disk in ((None, DISK_FLOOR), (RAM_FLOOR - 1, DISK_FLOOR),
                         (RAM_FLOOR, DISK_FLOOR - 1)):
        with pytest.raises(Pressure):
            _budget(memory, disk)
    with pytest.raises(Pressure):
        list(_batches(1, 1, [], lambda: _budget(None, DISK_FLOOR)))
