"""Exercise the existing native Best N cutoff with real template tournament results."""
from collections import defaultdict
import json
import subprocess
import sys

import pytest

from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, SMALL, _create, _request, _selection, _source,
)
from tests.support.gen2_http import invoke

pytestmark = pytest.mark.smoke
PLAY_WEEKS = tuple(range(9, 42, 2))  # seventeen real tournaments inside one 52-week points window


def _entry_for_week(clock, i, season, week, **changes):
    source = _source(clock, SMALL, event=f"synthetic-best-n-{i:02}", season=season, week=week)
    schedule = KnockoutRunSchedule.on_one_week(
        week=source.schedule.qualification[0].week, qualification=(1, 2), main=(3, 4, 5),
    )
    return _selection(source.model_copy(update={"schedule": schedule}), **changes)


def _season_selection():
    return _request(*(_entry_for_week(CLOCK, i, 0, week) for i, week in enumerate(PLAY_WEEKS, 1)))


def _play_segment(career, selection, start, end, expected_head, *, branch=None):
    child = subprocess.run(
        [sys.executable, "-m", "tests.support.ordinary_template_season_runner",
         str(career.database), career.run, career.source, branch or career.source,
         str(start), str(end), expected_head],
        input=selection.model_dump_json(), check=True, stdout=subprocess.PIPE, text=True, timeout=1_200,
    )
    return json.loads(child.stdout)


def _assert_best_fifteen(view, schedule, matches, clock=CLOCK, target=41):
    ranking = view["state"]["rankings"][-1]
    position = clock.position_at_ordinal(target)
    assert ranking["week"] == {"season_index": position.season_index, "week": position.season_week}
    assert (ranking["policy"]["policy_id"], ranking["policy"]["best_n"]) == ("native-tour.initial.v1", 15)
    all_awards, read_ids = defaultdict(list), set()
    for serial_week, edition in schedule.items():
        eid = edition.source.edition_id
        if serial_week > target:
            continue
        evidence = view["edition_evidence"][eid]
        assert len(evidence["matches"]) == 11
        assert all(m["rally_count"] > 0 for m in evidence["matches"])
        read_ids.update(m["match_id"] for m in evidence["matches"])
        champion = next(row.points for row in edition.components.award_template.main_awards
                        if row.stage == "champion")
        assert max(row["main_points"] for row in evidence["results"]) == champion
        assert len(evidence["results"]) == 12
        if target - serial_week >= clock.weeks_per_year:
            # Keep the older match and result evidence, but exclude its points.
            continue
        for row in evidence["results"]:
            score = row["main_points"] + row["qualification_points"]
            assert score > 0
            all_awards[row["player_id"]].append((score, serial_week, eid))
    assert matches == read_ids
    retired = {row["player_id"] for row in view["players"] if row["status"] == "retired"}
    positive = {row["player_id"] for row in ranking["rows"] if row["points"] > 0}
    assert positive == all_awards.keys() - retired
    cut = 0
    counted = set()
    for row in ranking["rows"]:
        points = all_awards.get(row["player_id"], [])
        expected = sorted(points, key=lambda x: (-x[0], -x[1], x[2]))[:15]
        actual = []
        for result in row["counted_results"]:
            completed = result["completed_week"]
            end = clock.ordinal(completed["season_index"], completed["week"])
            published = result["first_publication_week"]
            first = clock.ordinal(published["season_index"], published["week"])
            assert first == end + 1 and result["validity_weeks"] == clock.weeks_per_year
            eid = result["edition_id"]
            counted.add(eid)
            actual.append((result["main_points"] + result["qualification_points"], end + 1, eid))
        assert actual == expected
        assert row["points"] == sum(x[0] for x in expected)
        cut += len(points) > 15
    counts = sorted((len(awards) for p, awards in all_awards.items() if p not in retired), reverse=True)
    print(f"W52 official ranking S{position.season_index+1}W{position.season_week} "
          f"eligible result totals, highest five={counts[:5]}", flush=True)
    return cut, counted


def _replay_from_root(career, view, *, branch=None):
    # Use the long native acceptance budget already used by the full-season
    # Finals test. Keep the same anchor-free Replay proof.
    result = subprocess.run(
        invoke("audit", career.database, *career.owner(branch)), check=True, capture_output=True, text=True, timeout=600,
    )
    audit = json.loads(result.stdout)
    assert audit["anchor"] == "not-used" and audit["started_at"] == career.root
    assert audit["head"] == view["saved_head_revision_id"]


def test_native_w52_template_season_crosses_official_best_fifteen(tmp_path):
    request = _season_selection()
    calendar = dict(zip(PLAY_WEEKS, request.editions, strict=True))
    career = _create(tmp_path, request)
    middle = _play_segment(career, request, 1, 25, career.root)
    end = _play_segment(career, request, 25, 42, middle["saved_head_revision_id"])
    matches = set(middle["matches"]) | set(end["matches"])
    assert len(matches) == len(middle["matches"]) + len(end["matches"])
    assert len(matches) == 187
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == end["saved_head_revision_id"]
        assert cold["tour_fingerprint"] == end["tour_fingerprint"]
        cut, _ = _assert_best_fifteen(cold, calendar, matches)
        assert cut > 0, "No actual player crossed the Best N limit in this generated season"
    _replay_from_root(career, end)
    print(f"W52 ordinary season editions={len(calendar)} matches={len(matches)} "
          f"players_over_Best15={cut} replay=1")
