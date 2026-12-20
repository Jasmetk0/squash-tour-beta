"""Archive batch is streaming, content-authenticated and independent of locators."""
import json
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from beta_engine.experiment_gen2 import history_lookup
from beta_engine.experiment_gen2.l5store import ClosedSeq, digest_text
from beta_engine.experiment_gen2.ledger import G2ConflictError, G2IntegrityError


class Sink:
    def __init__(self):
        self.pending = {}
        self.reads = []

    def put_blob(self, text):
        digest = digest_text(text)
        self.pending[digest] = text
        return digest

    def get_blob(self, digest):
        self.reads.append(digest)
        return self.pending[digest]


def authority(eid):
    return SimpleNamespace(edition=SimpleNamespace(edition_id=eid))


def fixture(*segments, active=()):
    sink = Sink()
    seq = ClosedSeq("tour.editions")
    elements = {}
    for entries in segments:
        digests = []
        for eid, key in entries:
            digest = sink.put_blob(json.dumps({"id": eid}))
            elements[eid] = digest
            digests.append(digest)
        seq.append(sink, digests, ["ed:" + key for _, key in entries], start=seq.base)
    rt = SimpleNamespace(
        state=SimpleNamespace(editions=tuple(authority(eid) for eid in active)),
        closed={"tour.editions": seq},
        sink=sink,
        _check_head=Mock(),
    )
    model = Mock()
    model.model_validate_json.side_effect = lambda text: authority(json.loads(text)["id"])
    return rt, model, elements


def test_stream_reads_each_intersecting_authority_once_and_skips_unrelated_bodies():
    rt, model, elements = fixture(
        (("a", "a"), ("b", "b"), ("c", "c")),
        (("old", "old"),),
        active=("live",),
    )
    rows = list(history_lookup.iter_editions(rt, ("c", "live", "a", "b"), model))
    assert [row.edition.edition_id for row in rows] == ["live", "a", "b", "c"]
    assert model.model_validate_json.call_count == 3
    assert all(rt.sink.reads.count(elements[eid]) == 1 for eid in ("a", "b", "c"))
    assert elements["old"] not in rt.sink.reads
    assert rt._check_head.call_count == 2


def test_missing_identity_is_not_manufactured():
    rt, model, _ = fixture((("a", "a"),))
    assert list(history_lookup.iter_editions(rt, ("missing",), model)) == []
    model.model_validate_json.assert_not_called()


@pytest.mark.parametrize("segments,match", [
    (((("a", "wrong"),),), "key differs"),
    (((("a", "a"),), (("a", "a"),)), "Invalid closed Edition directory"),
])
def test_authenticated_but_inconsistent_directory_rejected(segments, match):
    rt, model, _ = fixture(*segments)
    with pytest.raises(G2IntegrityError, match=match):
        list(history_lookup.iter_editions(rt, ("wrong", "a"), model))


def test_corrupt_requested_body_and_stale_head_fail_closed():
    rt, model, elements = fixture((("a", "a"),))
    rt.sink.pending[elements["a"]] = json.dumps({"id": "forged"})
    with pytest.raises(G2IntegrityError, match="digest"):
        list(history_lookup.iter_editions(rt, ("a",), model))
    rt, model, _ = fixture((("a", "a"),))
    rt._check_head.side_effect = [None, G2ConflictError("changed")]
    with pytest.raises(G2ConflictError, match="changed"):
        list(history_lookup.iter_editions(rt, ("a",), model))


def test_duplicate_requested_and_active_closed_identities_fail_closed():
    rt, model, _ = fixture((("a", "a"),), active=("a",))
    with pytest.raises(ValueError, match="distinct"):
        list(history_lookup.iter_editions(rt, ("a", "a"), model))
    with pytest.raises(G2IntegrityError, match="Duplicate historical"):
        list(history_lookup.iter_editions(rt, ("a", "other"), model))
