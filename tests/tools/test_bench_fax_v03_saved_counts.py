"""Benchmark counts must survive native L5 prefix closing and session resumes."""
from types import SimpleNamespace as NS

import pytest

from tools import bench_fax_v03_full_season as bench

pytestmark = pytest.mark.pr_critical


def runtime(closed_editions, closed_matches, editions=(), open_matches=0, pending=()):
    return NS(
        closed={"tour.editions": NS(base=closed_editions)},
        summary={"closed_played": closed_matches},
        state=NS(editions=editions),
        cp=NS(played_continuations=tuple(range(open_matches))),
        pending=pending,
    )


def edition(drawn=True, confirmed=True):
    return NS(draw=object() if drawn else None, result_confirmed=confirmed)


def report(rt, *, drawn=0, confirmed=0, matches=0, finals=None):
    return bench._sporting_counts(
        rt, session_drawn=drawn, session_confirmed=confirmed,
        session_matches=matches, insufficient=[], finals_summary=finals,
    )


def test_whole_closed_prefix_survives_resume_without_new_matches():
    rt = runtime(3, 92)
    result = report(rt)
    assert result["ordinary_editions_drawn"] == result["ordinary_editions_confirmed"] == 3
    assert result["ordinary_matches_played"] == result["persisted_matches_played"] == 92
    assert result["session_ordinary_matches_played"] == 0


def test_open_and_closed_are_counted_exactly_once():
    rt = runtime(3, 92, (edition(), edition(confirmed=False), edition(False, False)), 17)
    assert bench._saved_ordinary_counts(rt) == (5, 4, 109)
    result = report(rt, drawn=2, confirmed=1, matches=17)
    assert result["ordinary_editions_drawn"] == 5
    assert result["ordinary_editions_confirmed"] == 4
    assert result["ordinary_matches_played"] == 109
    assert result["session_ordinary_matches_played"] == 17


def test_prefix_closing_preserves_totals():
    before = runtime(1, 25, (edition(), edition(), edition(confirmed=False)), 44)
    after = runtime(3, 69, (edition(confirmed=False),), 0)
    assert bench._saved_ordinary_counts(before) == bench._saved_ordinary_counts(after) == (4, 3, 69)


def test_diagnostic_finals_not_claimed_as_saved():
    result = report(runtime(3, 92), finals={"group_match_count": 12, "knockout_match_count": 3})
    assert result["persisted_matches_played"] == 92
    assert result["diagnostic_finals_matches_played_this_session"] == 15
    assert result["total_matches_played"] == 107


def test_clean_initial_run_has_no_closed_played_key():
    rt = runtime(0, 0)
    rt.summary.clear()
    assert bench._saved_ordinary_counts(rt) == (0, 0, 0)


@pytest.mark.parametrize("drawn,confirmed,matches", [(4, 0, 0), (0, 4, 0), (0, 0, 93), (0, 0, -1)])
def test_session_telemetry_cannot_override_actual_saved_counts(drawn, confirmed, matches):
    with pytest.raises(ValueError, match="exceeds the Saved"):
        report(runtime(3, 92), drawn=drawn, confirmed=confirmed, matches=matches)


def test_unsaved_work_cannot_be_reported_as_saved():
    with pytest.raises(ValueError, match="fully Saved"):
        report(runtime(0, 0, pending=(object(),)))
