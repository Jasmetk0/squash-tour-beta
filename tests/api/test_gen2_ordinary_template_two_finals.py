"""Two ranked Finals use separate native Races, rule versions and histories."""
from collections import defaultdict

import pytest

from tests.api.test_gen2_ordinary_template_best_n import _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_finals import _mixed
from tests.api.test_gen2_ordinary_template_package import CLOCK, SMALL, _create, _inspect, _selection, _source

pytestmark = pytest.mark.smoke


def _selection_with_two_feeders_in_year_two():
    request = _mixed(second=True)
    first, second = request.finals
    revised = second.model_copy(update={"best_n": 1, "group_best_of": 5, "group_win_points": 9})
    early = _selection(_source(CLOCK, SMALL, event="synthetic-template-second-early", season=1, week=7))
    return request.model_copy(update={"editions": (*request.editions, early), "finals": (first, revised)})


def _feeder_points(view, feeder_ids):
    points = defaultdict(list)
    for eid in feeder_ids:
        for result in view["edition_evidence"][eid]["results"]:
            points[result["player_id"]].append(result["main_points"] + result["qualification_points"])
    return points


def _check_finals(proof, spec, view, feeder_ids):
    admission = proof["admission"]
    conf = admission["configuration"]
    assert conf["finals_event_id"] == spec.edition_id
    assert conf["best_n"] == spec.best_n and conf["target_season_index"] == spec.week.season_index
    assert admission["reservation_fingerprint"] == spec.fingerprint
    race = admission["race"]
    assert race["eligible_result_count"] == 12 * len(feeder_ids)
    points = _feeder_points(view, feeder_ids)
    for row in race["rows"]:
        earned = points[row["player_id"]]
        assert row["race_points"] == sum(sorted(earned, reverse=True)[:spec.best_n])
    if len(feeder_ids) == 2:
        assert any(len(points[r["player_id"]]) > spec.best_n for r in race["rows"])
    feeder, = spec.direct_entry_event_ids
    champion, = [r["player_id"] for r in view["edition_evidence"][feeder]["results"] if r["main_points"] == 100]
    assert admission["direct_winners"] == [[feeder, champion]]

    awards = proof["awards"]
    assert len({a["player_id"] for a in awards}) == 8
    assert sum(a["group_points"] for a in awards) == 12 * spec.group_win_points
    assert sum(a["knockout_points"] for a in awards) == 220
    assert all(a["main_points"] == a["group_points"] + a["knockout_points"] for a in awards)
    assert len(set(proof["match_ids"])) == 15
    return {r["player_id"]: r["main_points"] for r in awards}


def _official_finals_points(view, eid):
    return {r["player_id"]: r["main_points"] for row in view["state"]["rankings"][-1]["rows"]
            for r in row["counted_results"] if r["edition_id"] == eid}


def test_ranked_finals_keep_each_native_race_separate_after_a_season_transition(tmp_path):
    request = _selection_with_two_feeders_in_year_two()
    career = _create(tmp_path, request)
    first, second = request.finals
    s1 = _play_segment(career, request, 1, 13, career.root)
    s2 = _play_segment(career, request, 13, 65, s1["saved_head_revision_id"])
    a, b = s1["finals"][first.edition_id], s2["finals"][second.edition_id]
    assert len(s1["matches"]) == 26 and len(s2["matches"]) == 37
    assert len(set((*s1["matches"], *s2["matches"]))) == 63
    with career.serve() as tour:
        final = tour.view()
        assert final["saved_head_revision_id"] == s2["saved_head_revision_id"]
        assert final["tour_fingerprint"] == s2["tour_fingerprint"]
        legitimate = [item.source.edition_id for item in request.editions
                      if item.source.schedule.main[-1].week.season_index == 1]
        _check_finals(a, first, final, first.direct_entry_event_ids)
        second_points = _check_finals(b, second, final, legitimate)
        assert _official_finals_points(final, first.edition_id) == {}
        ranked = {r["player_id"] for r in final["state"]["rankings"][-1]["rows"]}
        expected = {p: n for p, n in second_points.items() if p in ranked}
        assert _official_finals_points(final, second.edition_id) == expected
        historical, latest = final["entry_portfolio"]["finals_reservations"]
        assert historical["participants"] == a["admission"]["selection"]["participants"]
        assert latest["participants"] == b["admission"]["selection"]["participants"]
    draws = {**s1["ordinary_bindings"], **s2["ordinary_bindings"]}
    formats = tuple(
        (match_id, spec.group_best_of if i < 12 else spec.knockout_best_of)
        for proof, spec in ((a, first), (b, second)) for i, match_id in enumerate(proof["match_ids"])
    )
    bindings = tuple(draws[item.source.edition_id] for item in request.editions)
    _inspect(career, career.source, request, final, *bindings, group_formats=formats)
    _replay_from_root(career, final)

    branch = "two-finals-fork"
    career.fork(branch=branch, revision="two-finals-fork-root")
    with career.serve(branch=branch) as tour:
        tour.restore(b["drawn_head"])
    with career.serve(branch=branch) as tour:
        repeated = tour.step("next-slot", "race-fork-first-slot")
        assert repeated["match_ids"] == b["match_ids"][:4]
        fork = tour.save()
    _replay_from_root(career, fork, branch=branch)
    print("W52 repeated ranked Finals ordinary_matches=33 group_matches=24 knockout_matches=6 "
          "races=2 year_two_best1=1 group_best_of=3,5 replay=2 restore=1 fork=1")
