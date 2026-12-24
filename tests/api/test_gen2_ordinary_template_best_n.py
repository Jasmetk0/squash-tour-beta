"""Exercise the existing native Best N cutoff with real template tournament results."""
from collections import defaultdict
import json
import subprocess

import pytest

from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, SMALL, _create, _play, _request, _selection, _source,
)
from tests.support.gen2_http import invoke

pytestmark = pytest.mark.smoke
PLAY_WEEKS = tuple(range(9, 42, 2))  # seventeen real tournaments inside one 52-week points window


def _season_selection():
    editions = []
    for i, week in enumerate(PLAY_WEEKS, 1):
        source = _source(CLOCK, SMALL, event=f"synthetic-best-n-{i:02}", week=week)
        schedule = KnockoutRunSchedule.on_one_week(
            week=source.schedule.qualification[0].week, qualification=(1, 2), main=(3, 4, 5),
        )
        editions.append(_selection(source.model_copy(update={"schedule": schedule})))
    return _request(*editions)


def _play_edition(tour, edition):
    source = edition.source
    schedule = source.schedule
    rounds = _play(tour, (*schedule.qualification, *schedule.main))
    assert [len(r) for r in rounds] == [4, 2, 2, 2, 1]
    result = tour.step("confirm-result", f"confirm-{source.edition_id}", edition_id=source.edition_id)
    assert len(result["results"]) == 12
    tour.save()
    return {match for matches in rounds for match in matches}


def _run_through(tour, schedule, start, end, matches):
    for week in range(start, end):
        finish_due(tour, week)
        if week in schedule:
            played = _play_edition(tour, schedule[week])
            assert len(played) == 11 and not (matches & played)
            matches.update(played)
        tour.step("transition", f"open-w{week+1}")
        saved = tour.save()
    return saved


def _assert_best_fifteen(view, schedule, matches):
    ranking = view["state"]["rankings"][-1]
    assert ranking["week"] == {"season_index": 0, "week": 42}
    assert (ranking["policy"]["policy_id"], ranking["policy"]["best_n"]) == ("native-tour.initial.v1", 15)
    all_awards, read_ids = defaultdict(list), set()
    for week, edition in schedule.items():
        eid = edition.source.edition_id
        evidence = view["edition_evidence"][eid]
        assert len(evidence["matches"]) == 11
        assert all(m["rally_count"] > 0 for m in evidence["matches"])
        read_ids.update(m["match_id"] for m in evidence["matches"])
        for row in evidence["results"]:
            score = row["main_points"] + row["qualification_points"]
            assert score > 0
            all_awards[row["player_id"]].append((score, week, eid))
    assert matches == read_ids and len(matches) == len(schedule) * 11
    retired = {row["player_id"] for row in view["players"] if row["status"] == "retired"}
    positive = {row["player_id"] for row in ranking["rows"] if row["points"] > 0}
    assert positive == all_awards.keys() - retired
    cut = 0
    for row in ranking["rows"]:
        points = all_awards.get(row["player_id"], [])
        expected = sorted(points, key=lambda x: (-x[0], -x[1], x[2]))[:15]
        actual = [(r["main_points"] + r["qualification_points"], r["completed_week"]["week"], r["edition_id"])
                  for r in row["counted_results"]]
        assert actual == expected
        assert row["points"] == sum(x[0] for x in expected)
        cut += len(points) > 15
    counts = sorted((len(awards) for p, awards in all_awards.items() if p not in retired), reverse=True)
    print(f"W52 ordinary season eligible result totals, highest five={counts[:5]}", flush=True)
    assert cut > 0, "No actual player crossed the Best N limit in this generated season"
    return cut


def test_native_w52_template_season_crosses_official_best_fifteen(tmp_path):
    request = _season_selection()
    calendar = dict(zip(PLAY_WEEKS, request.editions, strict=True))
    career = _create(tmp_path, request)
    matches = set()
    with career.serve() as tour:
        middle = _run_through(tour, calendar, 1, 25, matches)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        end = _run_through(tour, calendar, 25, 42, matches)
    with career.serve() as tour:
        cold = tour.view()
        assert cold["tour_fingerprint"] == end["tour_fingerprint"]
        cut = _assert_best_fifteen(cold, calendar, matches)
    # Use the long native acceptance budget already used by the full-season
    # Finals test. Keep the same anchor-free Replay proof.
    result = subprocess.run(
        invoke("audit", career.database, *career.owner()), check=True, capture_output=True, text=True, timeout=600,
    )
    audit = json.loads(result.stdout)
    assert audit["anchor"] == "not-used" and audit["started_at"] == career.root
    assert audit["head"] == end["saved_head_revision_id"]
    print(f"W52 ordinary season editions={len(calendar)} matches={len(matches)} "
          f"players_over_Best15={cut} replay=1")
