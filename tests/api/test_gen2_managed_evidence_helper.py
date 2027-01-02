"""Unit regressions for the managed test helper, not an HTTP acceptance test."""
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tests.support import gen2_managed


POSITION = {
    "saved_head_revision_id": "head-1",
    "draft_version": 3,
    "checkpoint_fingerprint": "checkpoint-1",
    "tour_fingerprint": "tour-1",
}
EDITION = "test-edition"
EVIDENCE = {"matches": [{"rally_count": 8}]}


def _deferred(monkeypatch, changes=None):
    view = {**POSITION, "edition_evidence": {}, "deferred_history": {}}
    response = {
        **POSITION,
        "editions": [{"edition_id": EDITION}],
        "edition_evidence": {EDITION: EVIDENCE},
    }
    response.update(changes or {})
    read = Mock(return_value=SimpleNamespace(json=lambda: response))
    monkeypatch.setattr(gen2_managed, "call", read)
    return view, read


def test_played_evidence_eager_does_not_read_again(monkeypatch):
    read = Mock(side_effect=AssertionError("unexpected deferred read"))
    monkeypatch.setattr(gen2_managed, "call", read)
    view = {**POSITION, "edition_evidence": {EDITION: EVIDENCE}}
    assert gen2_managed.played_evidence(None, "/tour", view, EDITION) == EVIDENCE
    read.assert_not_called()


def test_played_evidence_deferred_returns_selected_edition(monkeypatch):
    view, read = _deferred(monkeypatch)
    assert gen2_managed.played_evidence(None, "/tour", view, EDITION) == EVIDENCE
    read.assert_called_once_with(None, "GET", f"/tour/closed-history?edition_id={EDITION}", 200)


@pytest.mark.parametrize("key", tuple(POSITION))
def test_played_evidence_rejects_different_position(monkeypatch, key):
    value = 4 if key == "draft_version" else "different"
    view, _ = _deferred(monkeypatch, {key: value})
    with pytest.raises(AssertionError, match=key):
        gen2_managed.played_evidence(None, "/tour", view, EDITION)


@pytest.mark.parametrize("changes", [
    {"editions": [{"edition_id": "other"}]},
    {"edition_evidence": {EDITION: EVIDENCE, "other": EVIDENCE}},
    {"edition_evidence": {}},
])
def test_played_evidence_rejects_wrong_edition_inventory(monkeypatch, changes):
    view, _ = _deferred(monkeypatch, changes)
    with pytest.raises(AssertionError):
        gen2_managed.played_evidence(None, "/tour", view, EDITION)
