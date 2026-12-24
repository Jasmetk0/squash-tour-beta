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


@pytest.mark.parametrize("archived", [False, True])
def test_native_finals_are_saved_and_not_double_counted(archived):
    rt = runtime(4, 107) if archived else runtime(3, 92, (edition(),), 15)
    result = report(rt, finals={"drawn": True, "confirmed": True,
                                "group_match_count": 12, "knockout_match_count": 3})
    assert result["ordinary_editions_drawn"] == result["ordinary_editions_confirmed"] == 3
    assert result["ordinary_matches_played"] == 92
    assert result["finals_editions_drawn"] == result["finals_editions_confirmed"] == 1
    assert result["finals_matches_played"] == 15
    assert result["diagnostic_finals_matches_played_this_session"] == 0
    assert result["persisted_matches_played"] == result["total_matches_played"] == 107


def test_partial_finals_match_counts():
    result = report(runtime(3, 92, (edition(confirmed=False),), 4),
                    finals={"drawn": True, "confirmed": False,
                            "group_match_count": 4, "knockout_match_count": 0})
    assert result["ordinary_matches_played"] == 92
    assert result["finals_matches_played"] == 4
    assert result["finals_editions_confirmed"] == 0
    assert result["persisted_matches_played"] == 96


def test_slot_counts_exclude_already_played_and_walkovers():
    inspection = {"matches": [
        {"match_id": "old", "edition_id": "finals", "completed": True},
        {"match_id": "a", "edition_id": "ordinary", "completed": False},
        {"match_id": "b", "edition_id": "finals", "completed": False},
        {"match_id": "c", "edition_id": "finals", "completed": False},
    ]}
    result = {"match_ids": ["a", "b", "c"], "impact": {"walkover_match_ids": ["b"]}}
    assert bench._played_slot_counts(inspection, result, "finals") == (1, 1)
    with pytest.raises(ValueError, match="differs"):
        bench._played_slot_counts(inspection, {**result, "match_ids": ["old", "a", "b"]}, "finals")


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


def _multi_finals_row(eid, *, drawn=True, confirmed=True, played=15):
    return {"edition_id": eid, "drawn": drawn, "confirmed": confirmed,
            "group_match_count": min(played, 12), "knockout_match_count": max(0, played - 12),
            "played_match_ids": [f"{eid}-{i}" for i in range(played)]}


def test_multiple_archived_finals_are_subtracted_once_in_total_counts():
    first = _multi_finals_row("season-one")
    second = _multi_finals_row("season-two", confirmed=False, played=4)
    result = report(runtime(4, 107, (edition(confirmed=False),), 4), finals=(first, second))
    assert result["ordinary_editions_drawn"] == result["ordinary_editions_confirmed"] == 3
    assert result["ordinary_matches_played"] == 92
    assert result["finals_editions_drawn"] == 2 and result["finals_editions_confirmed"] == 1
    assert result["finals_matches_played"] == 19
    assert result["persisted_matches_played"] == 111


@pytest.mark.parametrize("collision", ["edition", "match", "count"])
def test_multi_finals_counts_reject_duplicate_or_inexact_evidence(collision):
    first = _multi_finals_row("season-one")
    second = _multi_finals_row("season-two")
    if collision == "edition":
        second["edition_id"] = first["edition_id"]
    elif collision == "match":
        second["played_match_ids"][0] = first["played_match_ids"][0]
    else:
        second["played_match_ids"].pop()
    with pytest.raises(ValueError, match="Duplicate Finals|exact played identities"):
        report(runtime(5, 122), finals=(first, second))


def test_slot_counts_group_multiple_finals_without_counting_walkovers():
    inspection = {"matches": [
        {"match_id": "a", "edition_id": "f1", "completed": False},
        {"match_id": "b", "edition_id": "f2", "completed": False},
        {"match_id": "c", "edition_id": "ordinary", "completed": False},
        {"match_id": "d", "edition_id": "f2", "completed": False},
    ]}
    result = {"match_ids": ["a", "b", "c", "d"], "impact": {"walkover_match_ids": ["d"]}}
    assert bench._played_slot_counts(inspection, result, frozenset({"f1", "f2"})) == (1, 2)


def test_season_telemetry_only_sums_current_session_weeks():
    def week(season, ordinal, played):
        return {"season": season, "ordinal": ordinal, "wall_s": 1.5, "entry_s": 0.1,
                "draw_s": 0.2, "slot_s": 0.3, "confirm_s": 0.1, "transition_s": 0.2,
                "entries": 1, "draws": 0, "slots": 1, "matches": played, "confirmed": 0,
                "finals_admissions": 0, "finals_draws": 0, "finals_matches": 0, "finals_confirmed": 0}
    summaries = bench._season_session_metrics([week(1, 121, 3), week(2, 122, 5), week(2, 123, 7)])
    assert [(r["season_index"], r["first_ordinal"], r["last_ordinal"], r["observed_weeks"],
             r["matches"], r["wall_s"]) for r in summaries] == [
        (1, 121, 121, 1, 3, 1.5), (2, 122, 123, 2, 12, 3.0)]
    assert bench._season_session_metrics([]) == []
