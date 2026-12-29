"""Guard the synthetic 138-event exercise without counting capacity as completed play."""
from types import SimpleNamespace

import pytest

from tests.support.atp_dense_schedule import campaign, preflight
from tests.support.atp_dense_results import _cross_season, _official
from tests.support.atp_dense_seasons import MAPS, PRIOR, _merge
from tests.support.atp_template_saved import check_feeders
from tests.support.ordinary_template_season_runner import _planned_slot_counts


def _joint(identifier):
    shape = SimpleNamespace(qualification_section_capacity=4, qualification_entrants=8,
                            qualifier_spots=2, main_capacity=8, main_entrants=6)

    def position(slot):
        return SimpleNamespace(week=SimpleNamespace(ordinal=8), slot=slot)

    rounds = SimpleNamespace(qualification=[position(1), position(2)], main=list(map(position, [3, 4, 5])))
    return SimpleNamespace(edition_id=identifier, shape=shape, joint_entry="same-time", schedule=lambda: rounds)


def _finals(ordinal):
    return SimpleNamespace(week=SimpleNamespace(ordinal=ordinal),
                           slot_schedule=SimpleNamespace(group_slots=(1, 2, 3), knockout_slots=(4, 5)))


@pytest.mark.pr_critical
def test_the_finals_reservation_does_not_split_parallel_ordinary_slots():
    specs = (_joint("a"), _joint("b"))
    finals = (_finals(50), _finals(102))
    planned = _planned_slot_counts(specs, finals)
    assert planned[9] == [(1, 8), (2, 4), (3, 4), (4, 4), (5, 2)]
    assert planned[51] == planned[103] == [(1, 4), (2, 4), (3, 4), (4, 2), (5, 1)]
    # The season-runner fixture assigns a whole week of matches to one Finals.
    with pytest.raises(AssertionError):
        _planned_slot_counts(specs, (_finals(8),))
    with pytest.raises(AssertionError):
        _planned_slot_counts(specs, (_finals(50), _finals(50)))


@pytest.mark.pr_critical
def test_compiled_synthetic_capacity_two_seasons_without_source_editions():
    early, request, population = campaign()
    assert population == 384
    assert request.editions[:2] == early.editions
    assert all(item.source.edition_id.startswith("synthetic-") for item in request.editions)
    digest, plan = preflight(request)
    assert digest == "1ee204f9aa730a6d5f363b1848f28f60c922c183bef81a1f4177c8d22f5118c1"
    assert len(plan) == 88
    assert sum(plan.values()) == 5216 and sum(n for w, n in plan.items() if w <= 52) == 2608
    for start in (0, 52):
        assert [plan[start+i] for i in (1, 2, 6, 7, 9, 10, 11, 12, 13, 14, 51)] == [
            40, 58, 28, 31, 20, 59, 21, 55, 112, 127, 15,
        ]
        assert (start+52) not in plan
    assert plan[17] + plan[18] == plan[69] == 76 and 70 not in plan
    assert plan[37] + plan[38] == plan[89] == 76 and 90 not in plan


def _handoff():
    ids = ("test-0", "test-1")
    schedule = SimpleNamespace(qualification=[SimpleNamespace(week=SimpleNamespace(ordinal=52))])
    request = SimpleNamespace(editions=[
        SimpleNamespace(source=SimpleNamespace(edition_id=eid, schedule=schedule)) for eid in ids
    ])
    report = {
        "ordinary_bindings": dict.fromkeys(ids), "draw_rankings": dict.fromkeys(ids, "a"*64),
        "prior_season_main_applications": {key: {"48": 5} for key in ids},
        "prior_season_refs": {key: {"49": "a"*64, "50": "a"*64} for key in ids},
    }
    return request, report


@pytest.mark.parametrize("key, value", [
    ("prior_season_main_applications", {"48": 0}), ("prior_season_main_applications", {"48": 1}),
    ("prior_season_main_applications", {"53": 8}),
    ("prior_season_main_applications", {"49": 5}), ("prior_season_refs", {"49": "a"*64}),
    ("prior_season_refs", {"50": "a"*64}), ("prior_season_refs", {"49": "a"*64, "50": "a"*64, "51": "a"*64}),
    ("prior_season_refs", {}), ("prior_season_refs", {"49": "b"*64}),
    ("prior_season_refs", {"53": "a"*64}), ("draw_rankings", "b"*64),
])
def test_s2_draw_must_use_real_prior_applications_and_same_s1_reference(key, value):
    request, report = _handoff()
    assert _cross_season(request, report) == report["draw_rankings"]
    report[key]["test-0"] = value
    with pytest.raises(AssertionError):
        _cross_season(request, report)


def test_segment_summary_cannot_silently_overwrite_a_match_draw_or_prior_receipt():
    a = {"week": 3, "matches": ["previous"], "joint_decisions": {}, "saved_root": "root",
         **{k: {"e": {"48": "past"}} for k in (*MAPS, *PRIOR)}}
    b = {"matches": ["new"], "joint_decisions": {"next": [{"score": 5}]},
         "saved_head_revision_id": "next", "tour_fingerprint": "new-digest",
         **{k: {} for k in (*MAPS, *PRIOR)}}
    plan = {1: 1, 5: 1}
    for changed in [{"matches": ["previous"]}, *[{k: {"e": {"48": "other"}}} for k in (*MAPS, *PRIOR)]]:
        with pytest.raises(AssertionError):
            _merge(a, {**b, **changed}, 8, plan)
        assert a["matches"] == ["previous"] and a["week"] == 3
    _merge(a, {**b, PRIOR[0]: {"e": {"49": "second"}}}, 8, plan)
    assert a["matches"] == ["previous", "new"] and a["week"] == 8
    assert a[PRIOR[0]]["e"] == {"48": "past", "49": "second"}
    assert a["joint_decisions"] == b["joint_decisions"]


def test_counted_points_require_the_same_main_and_q_split_and_52_week_lifetime():
    active = {str(i): (i, (3, 4)) for i in range(16)}
    counted = [
        {"edition_id": str(i), "main_points": 3, "qualification_points": 4, "validity_weeks": 52,
         "completed_week": {"season_index": 0, "week": i+1},
         "first_publication_week": {"season_index": 0, "week": i+2}}
        for i in range(15, 0, -1)
    ]
    ranking = {"policy": {"best_n": 15}, "rows": [{"player_id": "one", "points": 105, "counted_results": counted}]}
    assert _official(ranking, {"one": active}, []) == 1
    for change in ({"main_points": 2, "qualification_points": 5}, {"validity_weeks": 53}, {"edition_id": "0"}):
        original = counted[0]
        counted[0] = {**original, **change}
        with pytest.raises(AssertionError):
            _official(ranking, {"one": active}, [])
        counted[0] = original


def test_official_ties_use_score_profile_then_age_then_prior_rank_then_token():
    from tests.support.atp_dense_saved import check_official_order

    def row(pid, rank, *scores):
        return {
            "player_id": pid, "rank": rank, "points": sum(n for n, _ in scores), "disciplinary_zeros": [],
            "counted_results": [
                {"main_points": n - 1, "qualification_points": 1,
                 "completed_week": {"season_index": 0, "week": w}} for n, w in scores
            ],
        }

    tokens = dict(zip("abcdefg", ("h", "g", "f", "e", "d", "c", "b"), strict=True))
    prior = dict(zip("edcba", range(1, 6), strict=True))
    rows = [row("a", 1, (10, 5)), row("b", 2, (6, 8), (4, 1)), row("c", 3, (6, 7), (4, 2)),
            row("e", 4, (6, 7), (4, 1)), row("d", 5, (6, 7), (4, 1)), row("g", 6), row("f", 7)]
    check_official_order(rows, prior, tokens)
    for i in range(len(rows)-1):
        swapped = rows.copy()
        swapped[i], swapped[i+1] = {**rows[i+1], "rank": i+1}, {**rows[i], "rank": i+2}
        with pytest.raises(AssertionError):
            check_official_order(swapped, prior, tokens)
    for bad in (rows[:-1], [{**rows[0], "rank": 0}, *rows[1:]], [*rows, rows[-1]]):
        with pytest.raises(AssertionError):
            check_official_order(bad, prior, tokens)


def test_joint_reviews_must_match_each_signed_decision_in_order():
    from tests.support.atp_dense_saved import check_joint_rows

    def signed(week, slot, groups):
        return {"week": week, "ordinal": slot, "portfolio": "p", "stage": "decide", "joint_entry_review": groups}

    wanted = {"a": [{"sample": 2}, {"protected": 1, "single": 1}], "b": [{"protected": 3}]}
    one = signed(4, 2, {"a": wanted["a"][0]})
    two = signed(5, 1, {"a": wanted["a"][1], "b": wanted["b"][0]})
    positions = {(4, 2): {"a"}, (5, 1): {"a", "b"}}
    check_joint_rows(positions, {(5, 1): two, (4, 2): one}, "p", wanted)
    for change in ({"portfolio": "q"}, {"week": 6}, {"ordinal": True}, {"cutoff_attention": ["b"]},
                   {"joint_entry_review": {"a": wanted["a"][1]}}, {"stage": "draw"}):
        with pytest.raises(AssertionError):
            check_joint_rows(positions, {(4, 2): one, (5, 1): {**two, **change}}, "p", wanted)
    for rows in ([*wanted["a"], wanted["a"][1]], wanted["a"][::-1], [{"sample": 2}, {"protected": 2}]):
        with pytest.raises(AssertionError):
            check_joint_rows(positions, {(4, 2): one, (5, 1): two}, "p", {**wanted, "a": rows})
    with pytest.raises(AssertionError):
        check_joint_rows(positions, {(5, 1): two}, "p", wanted)


def test_mixed_sections_must_keep_the_exact_qualifier_and_do_not_play_a_future_slot():
    def node(key, *sources):
        return SimpleNamespace(match_id=key, participant_sources=sources)

    def game(key, slot, a, b):
        return ({"match_id": key, "player_a_id": a, "player_b_id": b,
                 "winner_player_id": a, "slot": slot}, 5, 0, 9, None)

    plans = [node("q1", "player:a", "player:b"), node("q2", "player:c", "player:d"),
             node("m", "winner:q1", "winner:q2")]
    week = SimpleNamespace(ordinal=8, season_index=0, week=9)
    positions = {key: SimpleNamespace(week=week, slot=2 if key == "m" else 1) for key in ("q1", "q2", "m")}
    matches = {"q1": game("q1", 1, "a", "b"), "q2": game("q2", 1, "c", "d"), "m": game("m", 2, "a", "c")}
    check_feeders(plans, positions, matches)
    check_feeders(plans, positions, {}, pending=True)
    with pytest.raises(AssertionError):
        check_feeders(plans, positions, matches, pending=True)
    for changed in ({"q1": game("q1", 1, "a", "d"), "q2": game("q2", 1, "c", "b")},
                    {"m": game("m", 2, "c", "a")}, {"m": game("m", 1, "a", "c")}):
        with pytest.raises(AssertionError):
            check_feeders(plans, positions, {**matches, **changed})
