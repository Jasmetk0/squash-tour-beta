"""Two synthetic ordinary editions on opposite sides of a real W52 rollover."""
from collections import Counter
import json

import pytest

from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot

from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, PADDED, SMALL, _create, _inspect, _play, _request, _second, _selection, _source,
    format_template,
)


def _pair(explicit):
    first = _selection(_source(CLOCK, SMALL))
    previous = first.components.award_template
    champion, *rest = previous.main_awards
    revised = previous.model_copy(update={
        "revision": 2, "main_awards": (champion.model_copy(update={"points": 111}), *rest),
    })
    # Synthetic publication stress case. S2W3 minus 45 weeks is S1W10,
    # just before the first result changes the official ranking.
    timing = first.components.timing_template.model_copy(update={
        "revision": 2, "ranking_reference_rule": "single-explicit-publication.v1",
        "main_ranking_publication_before_play_weeks": 45,
    })
    second = _second(
        PADDED, season=1, week=3, format_template=format_template(PADDED, revision=2),
        award_template=revised, timing_template=timing if explicit else first.components.timing_template,
    )
    return first, second


def _advance_to_draw(tour, start, draw, edition_id, announcement):
    applications = {}
    for week in range(start, draw):
        if tour.view().get("pending_auto_entry"):
            applications[week] = finish_due(tour, week)
        # The public Tour API deliberately rejects weekly transitions at W52.
        current = CLOCK.position_at_ordinal(week - 1)
        last_week = current.season_week == CLOCK.weeks_per_year
        action = "season-transition" if last_week else "transition"
        tour.step(action, f"open-absolute-{week+1}")
        saved = tour.save()
        if last_week:
            opened = saved["state"]["week"]
            assert (opened["season_index"], opened["week"]) == (current.season_index + 1, 1)
            print(f"W52 official season transition to S{current.season_index+2}W1")
        if week+1 == announcement:
            event = saved["state"]["transitions"][-1]["public_event"]
            assert event["announced_edition_ids"] == [edition_id]
    assert [len(applications[w]) for w in range(draw-4, draw-1)] == [2, 2, 2]
    snapshots = {r["rankings"][edition_id] for w in (draw-3, draw-2) for r in applications[w]}
    assert len(snapshots) == 1
    return snapshots.pop()


def _draw(tour, edition_id, ranking, byes):
    pending = tour.view()["pending_auto_entry"]
    assert pending["stage"] == "draw" and pending["edition_id"] == edition_id
    receipt = tour.step("resolve-live-entry", pending["command_id"], data=pending["data"])
    assert receipt["entry"]["outcome"] == "drawn"
    assert receipt["entry"]["ranking"] == ranking
    draw = receipt["draw"]
    assert len(draw["main"]["bye_slot_indexes"]) == 2
    assert [len(q["bye_slot_indexes"]) for q in draw["qualification_sections"]] == [byes, byes]
    saved = tour.save()
    return next(row["canonical_binding"] for row in saved["state"]["editions"]
                if row["edition"]["edition_id"] == edition_id)


def _play_and_publish(tour, item):
    eid = item.source.edition_id
    schedule = item.source.schedule
    for phase, rounds in (("q", schedule.qualification), ("main", schedule.main)):
        tour.step("transition", f"open-{phase}-{eid}")
        opened = tour.save()
        _play(tour, rounds)
    tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
    tour.save()
    tour.step("transition", f"publish-{eid}")
    return tour.save(), opened["state"]["rankings"][-1]


def _check_results(view, previous, second_id, retired_points):
    evidence = view["edition_evidence"]
    assert evidence[EVENT] == previous
    matches, points = set(), Counter()
    for eid, count, champion in ((EVENT, 11, 100), (second_id, 9, 111)):
        rows = evidence[eid]
        assert len(rows["matches"]) == count
        assert all(m["rally_count"] > 0 for m in rows["matches"])
        matches.update(m["match_id"] for m in rows["matches"])
        assert len(rows["results"]) == count+1
        assert max(r["main_points"] for r in rows["results"]) == champion
        for row in rows["results"]:
            points[row["player_id"]] += row["main_points"] + row["qualification_points"]
    assert len(matches) == 20
    latest = view["state"]["rankings"][-1]["rows"]
    # A retirement removes the player from the current official ranking,
    # never from the signed evidence above. Derive eligibility from the
    # actual lifecycle, independently of the ranking under test.
    status = {r["player_id"]: r["status"] for r in view["players"]}
    retired = {pid for pid in points if status[pid] == "retired"}
    assert tuple(sorted(points[pid] for pid in retired)) == retired_points
    assert retired.isdisjoint(r["player_id"] for r in latest)
    eligible = {pid: score for pid, score in points.items() if pid not in retired}
    assert {r["player_id"]: r["points"] for r in latest if r["points"]} == eligible


# A different edition package creates a different Run identity. The baseline
# must still prove retirement with preserved points, independently of W10.
@pytest.mark.parametrize(("explicit", "retired_points"), [
    pytest.param(False, (70,), id="default-W51", marks=pytest.mark.pr_critical),
    pytest.param(True, (), id="explicit-W10", marks=pytest.mark.smoke),
])
def test_two_actual_editions_entry_in_prior_season_and_padded_q(tmp_path, explicit, retired_points):
    first, second = _pair(explicit)
    later = second.source.edition_id
    request = _request(first, second)
    career = _create(tmp_path, request)
    with career.serve() as tour:
        initial = _advance_to_draw(tour, 1, 8, EVENT, 2)
        early_draw = _draw(tour, EVENT, initial, 0)
        published, before = _play_and_publish(tour, first)
        target = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(before))
        assert (target.week.season_index, target.week.week) == (0, 10)
        assert not any(row.points for row in target.rows)
        evidence = published["edition_evidence"][EVENT]
        scores = {r["player_id"]: r["main_points"] + r["qualification_points"] for r in evidence["results"]}
        ranking = published["state"]["rankings"][-1]["rows"]
        assert {r["player_id"]: r["points"] for r in ranking if r["points"]} == scores
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
        # The second draw is season index 1, W2. W50–51 Main and W52 Q
        # belong to season index 0. No calendar jumps or injected rankings.
        later_ranking = _advance_to_draw(tour, 11, 54, later, 48)
        assert later_ranking != initial
        assert (later_ranking == target.fingerprint) is explicit
        at_draw = tour.view()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == at_draw["saved_head_revision_id"]
        late_draw = _draw(tour, later, later_ranking, 1)
        final, _ = _play_and_publish(tour, second)
        _check_results(final, evidence, later, retired_points)
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == final["saved_head_revision_id"]
        _check_results(tour.view(), evidence, later, retired_points)
    assert career.audit()["head"] == final["saved_head_revision_id"]
    _inspect(career, career.source, request, final, early_draw, late_draw)
    print(f"W52 rollover prior-season Entry editions=2 matches=20 publication=S2W5 "
          f"retired_points={retired_points} replay=1")
