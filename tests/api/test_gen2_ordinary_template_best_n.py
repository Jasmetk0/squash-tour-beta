"""Exercise the existing native Best N cutoff with real template tournament results."""
from collections import defaultdict
import json
import subprocess
import sys

import pytest

from beta_engine.domain.calendar.run_week_position import RunWeekPosition
from beta_engine.domain.tournaments.award_template_period import AwardTemplatePeriod
from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRunSchedule
from beta_engine.domain.tournaments.ordinary_edition_template import ScheduledEditionInput
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, SMALL, _create, _request, _selection,
)
from tests.domain.test_ordinary_edition_template import award_template
from tests.support.gen2_http import invoke

pytestmark = pytest.mark.smoke
PLAY_WEEKS = tuple(range(9, 42, 2))  # seventeen real tournaments inside one 52-week points window


def _entry_for_week(clock, i, season, week, **changes):
    when = RunWeekPosition(calendar=clock, season_index=season, week=week)
    schedule = KnockoutRunSchedule.on_one_week(
        week=when, qualification=(1, 2), main=(3, 4, 5),
    )
    source = ScheduledEditionInput(edition_id=f"synthetic-best-n-{i:02}", schedule=schedule)
    return _selection(source, **changes)


def _season_selection():
    return _request(*(_entry_for_week(CLOCK, i, 0, week) for i, week in enumerate(PLAY_WEEKS, 1)))


def _play_segment(career, selection, start, end, expected_head, *, branch=None, capture_draws=False, pair=False):
    if pair and not capture_draws:
        raise ValueError("Worker reuse requires both Draw reports")
    options = ["--draw-receipt-pair" if pair else "--draw-receipts"] if capture_draws else []
    # Keep the existing aggregate timeout for the two original worker invocations.
    child = subprocess.run(
        [sys.executable, "-m", "tests.support.ordinary_template_season_runner",
         str(career.database), career.run, career.source, branch or career.source,
         str(start), str(end), expected_head, *options],
        input=selection.model_dump_json(), check=True, stdout=subprocess.PIPE, text=True,
        timeout=2_400 if pair else 1_200,
    )
    return json.loads(child.stdout)


def _assert_best_fifteen(view, schedule, matches, clock=CLOCK, target=41):
    return _assert_best_fifteen_by_edition(view, schedule.items(), matches, clock, target)


def _edition_results(view, edition, read_ids):
    eid = edition.source.edition_id
    evidence = view["edition_evidence"][eid]
    fmt = edition.components.format_template
    entrants = fmt.main_entrants + sum(fmt.qualification_sections) - len(fmt.qualification_sections)
    assert len(evidence["matches"]) == entrants - 1
    assert all(m["rally_count"] > 0 for m in evidence["matches"])
    read_ids.update(m["match_id"] for m in evidence["matches"])
    champion = next(row.points for row in edition.components.award_template.main_awards
                    if row.stage == "champion")
    assert max(row["main_points"] for row in evidence["results"]) == champion
    assert len(evidence["results"]) == entrants
    return evidence["results"]


def _eligible_awards(view, edition_weeks, matches, clock, target):
    all_awards, read_ids = defaultdict(list), set()
    for serial_week, edition in edition_weeks:
        eid = edition.source.edition_id
        if serial_week > target:
            continue
        results = _edition_results(view, edition, read_ids)
        if target - serial_week >= clock.weeks_per_year:
            # Keep the older match and result evidence, but exclude its points.
            continue
        for row in results:
            score = row["main_points"] + row["qualification_points"]
            assert score > 0
            all_awards[row["player_id"]].append((score, serial_week, eid))
    assert matches == read_ids
    return all_awards


def _check_counted_results(ranking, all_awards, clock):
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
    return cut, counted


def _assert_best_fifteen_by_edition(view, edition_weeks, matches, clock, target):
    ranking = view["state"]["rankings"][-1]
    position = clock.position_at_ordinal(target)
    assert ranking["week"] == {"season_index": position.season_index, "week": position.season_week}
    assert (ranking["policy"]["policy_id"], ranking["policy"]["best_n"]) == ("native-tour.initial.v1", 15)
    all_awards = _eligible_awards(view, edition_weeks, matches, clock, target)
    retired = {row["player_id"] for row in view["players"] if row["status"] == "retired"}
    positive = {row["player_id"] for row in ranking["rows"] if row["points"] > 0}
    assert positive == all_awards.keys() - retired
    cut, counted = _check_counted_results(ranking, all_awards, clock)
    counts = sorted((len(awards) for p, awards in all_awards.items() if p not in retired), reverse=True)
    print(f"W52 official ranking S{position.season_index+1}W{position.season_week} "
          f"eligible result totals, highest five={counts[:5]}", flush=True)
    return cut, counted


def _replay_from_root(career, view, *, branch=None, timeout=600):
    result = subprocess.run(
        invoke("audit", career.database, *career.owner(branch)),
        check=True, capture_output=True, text=True, timeout=timeout,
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


def test_native_w52_reuses_two_round_specific_award_revisions_within_one_season(tmp_path):
    first = award_template(SMALL)
    alternate = award_template(SMALL, distinct=True)
    champion, *main_tail = alternate.main_awards
    qualifier, *q_tail = alternate.qualification_awards
    alternate = alternate.model_copy(update={
        "revision": 2,
        "main_awards": (champion.model_copy(update={"points": 111}), *main_tail),
        "qualification_awards": (qualifier.model_copy(update={"points": 25}), *q_tail),
    })
    # The third edition deliberately selects revision 1 again. The saved
    # edition's exact approved selection, rather than recency, governs awards.
    editions_by_week = {
        week: _entry_for_week(CLOCK, i, 0, week, award_template=awards)
        for i, (week, awards) in enumerate(((9, first), (10, alternate), (11, first)), 1)
    }
    # A single category with two explicit boundaries. A later period may
    # select the earlier award table again without rewriting the W10 result.
    selection = _request(*editions_by_week.values())
    periods = tuple(AwardTemplatePeriod(
        basis="scheduled-main-end.v1", category_id="synthetic-open",
        format_fingerprint=item.components.format_template.fingerprint,
        first=item.source.schedule.main[-1].week, last=item.source.schedule.main[-1].week,
        award=item.components.award_template, evidence_fingerprint="e" * 64,
    ) for item in selection.editions)
    request = selection.model_copy(update={
        "editions": tuple(item.model_copy(update={"award_category_id": "synthetic-open"})
                          for item in selection.editions),
        "award_periods": periods,
    })
    career = _create(tmp_path, request)
    first_publication = _play_segment(career, request, 1, 10, career.root)
    final = _play_segment(career, request, 10, 12, first_publication["saved_head_revision_id"])
    matches = set(first_publication["matches"]) | set(final["matches"])
    assert len(matches) == len(first_publication["matches"]) + len(final["matches"]) == 33

    with career.serve() as tour:
        view = tour.view()
        assert view["saved_head_revision_id"] == final["saved_head_revision_id"]
        _assert_best_fifteen(view, editions_by_week, matches, target=11)
        for item in editions_by_week.values():
            _check_qualification_awards(item, view)
    _replay_from_root(career, final)
    print("W52 award_revisions=1,2,1 played_editions=3 matches=33 "
          "separate_early_Q_awards=1 additive_qualifiers=1 replay=1", flush=True)


def _check_qualification_awards(item, view):
    evidence = view["edition_evidence"][item.source.edition_id]
    points = {row.stage: row.points for row in item.components.award_template.qualification_awards}
    q_awarded = {}
    for round_number, position in enumerate(item.source.schedule.qualification, 1):
        q_matches = [row for row in evidence["matches"] if row["slot"] == position.slot]
        assert len(q_matches) == (4 if round_number == 1 else 2)
        for match in q_matches:
            winner = match["winner_player_id"]
            loser, = {match["player_a_id"], match["player_b_id"]} - {winner}
            q_awarded[loser] = points[f"round_{round_number}_loss"]
            if round_number == 2:
                q_awarded[winner] = points["qualifier"]
    actual = {row["player_id"]: row["qualification_points"]
              for row in evidence["results"] if row["qualification_points"]}
    assert actual == q_awarded
