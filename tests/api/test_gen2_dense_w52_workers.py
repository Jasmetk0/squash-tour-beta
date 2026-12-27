"""Keep dense ATP evidence intact when one subprocess handles two segments."""
from itertools import combinations
from types import SimpleNamespace
from unittest.mock import Mock

import pytest

from tests.api.test_gen2_ordinary_template_best_n import _entry_for_week, _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_package import CLOCK, _create, _request
from tests.support import dense_w52_play as play
from tests.support import ordinary_template_season_runner as runner
from tests.support.ordinary_campaign_stage import _backup

pytestmark = pytest.mark.smoke


@pytest.mark.parametrize("stops", [play.STOPS, play.TWO_SEASON_STOPS])
def test_every_slice_keeps_all_stops_and_both_season_boundaries(stops):
    for i, j in combinations(range(len(stops)), 2):
        bounds = stops[i:j+1]
        edges = list(zip(bounds, bounds[1:]))
        assert list(play._worker_ranges(bounds, False)) == edges
        grouped = list(play._worker_ranges(bounds, True))
        assert [edge for group in grouped for edge in zip(group, group[1:])] == edges
        for group in grouped:
            assert len(group) in (2, 3)
            if len(group) == 3:
                start, middle, end = group
                assert middle - start == end - middle == 4
                assert middle not in (11, 53, 58)
                assert (start - 1) // 52 == (end - 1) // 52
    for start in (15, 39):
        index = stops.index(start)
        assert list(play._worker_ranges(stops[index:index+3], True)) == [(start, start+4, start+8)]


@pytest.mark.parametrize("start,end", [(0, 8), (15, 19), (47, 55), (45, 53)])
def test_bad_pair_cannot_advance(start, end):
    with pytest.raises(ValueError, match="within one season"):
        runner._play_pair(None, start, end, None)


@pytest.mark.parametrize("changed", ["saved_head_revision_id", "tour_fingerprint", "checkpoint_fingerprint"])
def test_midpoint_drift_stops_before_second_segment(monkeypatch, changed):
    runtime = SimpleNamespace(head_id="h", tour_fingerprint="t", cp_fp="c", _check_head=Mock())
    check = Mock()
    first = dict(saved_head_revision_id="h", tour_fingerprint="t", checkpoint_fingerprint="c")
    first[changed] = "wrong"
    advance = Mock(return_value=first)
    monkeypatch.setattr(runner, "_advance", advance)
    with pytest.raises(AssertionError):
        runner._play_pair(runtime, 39, 47, check)
    advance.assert_called_once_with(runtime, 39, 43, capture_draws=True)
    check.assert_called_once_with(runtime)
    runtime._check_head.assert_called_once_with()


def test_pair_passes_its_second_head_to_next_worker(monkeypatch):
    def report(end):
        return {"saved_head_revision_id": str(end)}

    calls = []

    def segment(career, request, first, last, head, *, capture_draws, pair):
        calls.append((first, last, head, capture_draws, pair))
        return [report(first+4), report(last)] if pair else report(last)

    monkeypatch.setattr(play, "_play_segment", segment)
    bounds = (39, 43, 47, 51, 53, 58)
    actual = list(play._reports(None, None, bounds, "39", True))
    assert actual == [(a, b, report(b)) for a, b in zip(bounds, bounds[1:])]
    assert calls == [(39, 47, "39", True, True), (47, 51, "47", True, False),
                     (51, 53, "51", True, False), (53, 58, "53", True, False)]


def _cold_results(career, last):
    with career.serve() as tour:
        view = tour.view()
    assert view["saved_head_revision_id"] == last["saved_head_revision_id"]
    assert view["tour_fingerprint"] == last["tour_fingerprint"]
    assert sum(len(row["matches"]) for row in view["edition_evidence"].values()) == 22
    return view["edition_evidence"], view["state"]["rankings"][-1]


def test_two_workers_and_retained_runtime_agree_from_same_backup(tmp_path, monkeypatch):
    monkeypatch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", "0")
    selection = _request(_entry_for_week(CLOCK, 1, 0, 9), _entry_for_week(CLOCK, 2, 0, 11))
    original = _create(tmp_path, selection)
    head = _play_segment(original, selection, 1, 5, original.root)["saved_head_revision_id"]
    dest = tmp_path / "retained"
    dest.mkdir()
    retained = _backup(original, dest)
    bounds = (5, 9, 13)
    separate = list(play._reports(original, selection, bounds, head, False))
    paired = list(play._reports(retained, selection, bounds, head, True))
    assert sum(len(row["draw_receipts"]) for _, _, row in paired) == 2
    for (a, b, left), (c, d, right) in zip(separate, paired, strict=True):
        assert (a, b) == (c, d)
        for key in ("matches", "draw_rankings", "draw_receipts", "joint_decisions"):
            assert left[key] == right[key]
    last = paired[-1][2]
    assert _cold_results(original, separate[-1][2]) == _cold_results(retained, last)
    _replay_from_root(retained, last)
