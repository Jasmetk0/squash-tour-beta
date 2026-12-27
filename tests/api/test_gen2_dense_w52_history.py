"""Publication checks for the dense ATP driver with full and on-demand HTTP responses."""
from copy import deepcopy

import pytest

from tests.api.test_gen2_native_qmain_season_campaign import (
    GROUPS, _advance_to, _approve_pair, _campaign_root, _play_and_confirm_pair,
)
from tests.support import dense_w52_history as history

pytestmark = pytest.mark.smoke


def _example():
    position = dict(run_id="r", branch_id="b", saved_head_revision_id="h", draft_version=2,
                    checkpoint_fingerprint="c", tour_fingerprint="t")
    row = dict(edition_id="old", week=dict(season_index=0, week=3))
    season = dict(season_index=0, editions=[row])
    view = dict(position, edition_evidence={"live": {"results": [2]}}, deferred_history=dict(
        schema_version="gen2_deferred_history.v2", complete=False, seasons=[season],
    ))
    detail = dict(position, schema_version="gen2_closed_history.v1", editions=[deepcopy(row)],
                  edition_evidence={"old": {"results": [1]}})
    return view, detail


def test_overview_and_deferred_rows_are_consumed_once(monkeypatch):
    view, detail = _example()
    calls = []

    def read(tour, eid):
        calls.append(eid)
        return detail

    monkeypatch.setattr(history, "_read_edition", read)
    expected = {"old": 0, "live": 1}
    full = {"edition_evidence": {**view["edition_evidence"], **detail["edition_evidence"]}}
    assert dict(history.completed_evidence(None, full, expected)) == full["edition_evidence"]
    assert calls == []
    assert dict(history.completed_evidence(None, view, expected)) == full["edition_evidence"]
    assert calls == ["old"]


@pytest.mark.parametrize("key", [
    "run_id", "branch_id", "saved_head_revision_id", "draft_version",
    "checkpoint_fingerprint", "tour_fingerprint", "editions", "edition_evidence",
])
def test_deferred_page_must_match_exact_position_and_membership(monkeypatch, key):
    view, detail = _example()
    detail[key] = {"edition_evidence": {"other": {}}, "editions": [], "draft_version": 3}.get(key, "other")
    monkeypatch.setattr(history, "_read_edition", lambda *_: detail)
    with pytest.raises(AssertionError):
        list(history.completed_evidence(None, view, {"old": 0, "live": 1}))


def test_incomplete_or_duplicate_catalogue_rejected_before_fetch(monkeypatch):
    monkeypatch.setattr(history, "_read_edition", lambda *_: pytest.fail("unexpected fetch"))
    view, _ = _example()
    for expected in ({"old": 1}, {"old": 0, "missing": 0}, {}):
        with pytest.raises(AssertionError):
            list(history.completed_evidence(None, view, expected))
    view["edition_evidence"]["old"] = {}
    with pytest.raises(AssertionError, match="duplicate edition"):
        list(history.completed_evidence(None, view, {"old": 0}))


def test_fast_profile_preserves_every_result_on_cold_http_restart(tmp_path, monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_PROFILE", "off")
    monkeypatch.delenv("SQUASH_GEN2_HISTORY_ON_DEMAND", raising=False)
    career = _campaign_root(tmp_path)
    with career.serve() as tour:
        fields = _approve_pair(tour, 0, _advance_to(tour, 0, 2))
        _advance_to(tour, 0, 4)
        _play_and_confirm_pair(tour, fields)
        full = _advance_to(tour, 0, 5)
    assert "deferred_history" not in full
    expected = {eid: 0 for eid in GROUPS[0]}
    assert full["edition_evidence"].keys() == expected.keys()
    monkeypatch.setenv("SQUASH_GEN2_PROFILE", "fast")
    with career.serve() as tour:
        view = tour.view()
        assert view["deferred_history"]["seasons"]
        assert view["saved"] and view["saved_head_revision_id"] == full["saved_head_revision_id"]
        assert view["tour_fingerprint"] == full["tour_fingerprint"]
        assert view["state"]["rankings"][-1] == full["state"]["rankings"][-1]
        assert dict(history.completed_evidence(tour, view, expected)) == full["edition_evidence"]
        assert tour.view()["saved_head_revision_id"] == full["saved_head_revision_id"]


@pytest.mark.parametrize("difference", ["none", "manifest", "checkpoint", "ranking", "editions"])
def test_profile_comparison_detects_mixed_copies_and_changed_evidence(monkeypatch, tmp_path, difference):
    from types import SimpleNamespace
    from tests.support import dense_w52_compare as probe

    request = SimpleNamespace(model_dump=lambda **_: {})
    monkeypatch.setattr(probe, "campaign", lambda **_: (None, request, 0))
    monkeypatch.setattr(probe, "preflight", lambda _: {})
    seen = []

    def read(path, request, planned, source, stops, profile):
        seen.append(profile)
        result = dict(checkpoint="cp", ranking="ranking", editions={"edition": "evidence"})
        manifest = "manifest"
        if profile == "off":
            if difference == "manifest":
                manifest = "other"
            elif difference != "none":
                result[difference] = "changed"
        return manifest, result

    monkeypatch.setattr(probe, "_read_copy", read)
    if difference == "none":
        probe.compare_reads(tmp_path, fast_first=True)
    else:
        with pytest.raises(AssertionError):
            probe.compare_reads(tmp_path, fast_first=True)
    assert seen == ["fast", "off"]
