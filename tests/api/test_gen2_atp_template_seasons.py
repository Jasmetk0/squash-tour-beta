"""Fast controls for the opt-in two-season W52 sporting acceptance."""
from copy import deepcopy

import pytest

from beta_engine.experiment_gen2.ordinary_template_package import NativeTemplatePackage
from tests.support.atp_template_results import _round, check_counted_feeders, check_finals_results, expected_details
from tests.support.atp_template_seasons import FEATURE, SOURCE, _check_field, preflight, selection


def test_synthetic_opening_eight_full_fields_and_two_finals_share_one_reviewed_order():
    request, players = selection()
    assert players == 896
    decoded = NativeTemplatePackage.model_validate_json(request.model_dump_json())
    assert decoded == request
    assert preflight(decoded) == (SOURCE, [
        FEATURE, "synthetic-open-0-1", "synthetic-open-0-2", "synthetic-open-0-3", "synthetic-finals-0",
        "synthetic-open-1-0", "synthetic-open-1-1", "synthetic-open-1-2", "synthetic-open-1-3",
        "synthetic-finals-1",
    ])
    assert [s.best_n for s in request.finals] == [4, 2]
    assert [s.week.ordinal for s in request.finals] == [47, 99]
    assert [s.source.schedule.qualification[0].week.ordinal for s in request.editions] == [
        0, 19, 32, 44, 60, 71, 84, 96,
    ]
    assert decoded.editions[0].opening_notice.prior.effective.ordinal == -4
    assert all(item.opening_notice is None for item in decoded.editions[1:])


@pytest.mark.pr_critical
@pytest.mark.parametrize("i", [0, 1, 5, 6, 7])
def test_synthetic_seats_require_the_actual_lanes_seeds_and_wild_cards(i):
    p = [str(n) for n in range(240)]
    field = {
        "direct_main_player_ids": p[:104 if i else 112],
        "main_seed_player_ids": p[:32 if i >= 6 else 16],
        "qualification_player_ids": p[112:],
        "qualification_seed_player_ids": p[112:144],
    }
    if i:
        field.update(wild_card_player_ids=p[104:112], qualification_wild_card_player_ids=p[-8:])
    _check_field(field, i)
    for key, ids in field.items():
        for invalid in (ids[:-1], [*ids, ids[0]], [*ids[1:], ids[1]]):
            with pytest.raises(AssertionError):
                _check_field({**field, key: invalid}, i)
    with pytest.raises(AssertionError):
        _check_field({**field, "qualification_seed_player_ids": p[:32]}, i)
    with pytest.raises(AssertionError):
        _check_field({**field, "main_seed_player_ids": p[-len(field["main_seed_player_ids"]):]}, i)
    if i:
        with pytest.raises(AssertionError):
            _check_field({**field, "qualification_wild_card_player_ids": p[:8]}, i)
        with pytest.raises(AssertionError):
            _check_field({**field, "wild_card_player_ids": p[-8:]}, i)


def _match(identity, pair, slot):
    a, b = pair
    return {"match_id": str(identity), "slot": slot, "winner_player_id": a,
            "player_a_id": a, "player_b_id": b, "rally_count": 1}


def test_one_player_cannot_advance_twice_or_be_replaced_without_a_result():
    a, b = _match(1, "ab", 1), _match(2, "cd", 1)
    assert _round([b, a], "abcd") == {"a", "c"}
    for changed in ({"winner_player_id": "d"}, {"player_b_id": "c"}, {"rally_count": 0}):
        with pytest.raises(AssertionError):
            _round([{**a, **changed}, b], "abcd")


def test_best_two_cannot_substitute_an_earlier_equal_score_or_move_its_date():
    request, _ = selection()
    spec, feeders = request.finals[1], request.editions[4:]
    events = {}
    counted = []
    for item in feeders:
        eid = item.source.edition_id
        events[eid] = {"results": [{"player_id": "p", "main_points": 2, "qualification_points": 3}]}
        counted.append({"event_id": eid, "edition_id": eid, "race_points": 5,
                        "completed_week": {"season_index": 1, "week": item.source.schedule.main[-1].week.week}})
    view = {"edition_evidence": events}
    row = {"rank": 1, "player_id": "p", "tie_break_token": "a", "race_points": 10,
           "counted_results": list(reversed(counted[-2:]))}
    check_counted_feeders(view, spec, feeders, [row])
    for changed in (counted[1], {**counted[2], "completed_week": counted[3]["completed_week"]}):
        with pytest.raises(AssertionError):
            check_counted_feeders(view, spec, feeders, [{**row, "counted_results": [counted[3], changed]}])
    events[counted[0]["event_id"]]["results"] *= 2
    with pytest.raises(AssertionError):
        check_counted_feeders(view, spec, feeders, [row])


def _mini_finals(spec):
    from beta_engine.domain.run_packages import canonical_hash

    a, b, c = spec.slot_schedule.group_slots
    sf, f = spec.slot_schedule.knockout_slots
    rounds = [(a, ("ab", "cd", "ef", "gh")), (b, ("ac", "bd", "eg", "fh")),
              (c, ("ad", "bc", "eh", "fg")), (sf, ("af", "eb")), (f, ("ae",))]
    played, awards, participants = [], [], []
    for slot, pairs in rounds:
        for pair in pairs:
            played.append(_match(len(played), pair, slot))
    for pid, stage in zip("abcdefgh", ("champion", "semifinal", "group_position_3", "group_position_4",
                                       "finalist", "semifinal", "group_position_3", "group_position_4"), strict=True):
        wins = (3 - "abcdefgh".index(pid) % 4) * spec.group_win_points
        knockout = spec.knockout_points.get(stage, 0)
        participants.append({"player_id": pid})
        awards.append({"player_id": pid, "group_points": wins, "knockout_points": knockout,
                       "main_points": wins + knockout, "reached_stage": stage})
    proof = {"admission": {"selection": {"participants": participants}}, "awards": awards,
             "match_ids": [m["match_id"] for m in played]}
    proof["admission_fingerprint"] = canonical_hash(proof["admission"])
    results = [{"player_id": a["player_id"], "stage": a["reached_stage"], "qualification_points": 0,
                "main_points": a["main_points"]} for a in awards]
    return proof, {"matches": played, "results": results}


@pytest.mark.parametrize("change", ["admission", "two_fourths", "fourth_in_wrong_group"])
def test_finals_bind_the_reviewed_admission_and_places_in_each_group(change):
    from beta_engine.domain.run_packages import canonical_hash

    spec = selection()[0].finals[0]
    proof, evidence = _mini_finals(spec)
    proof["admission"]["source_saved_head"] = "early"
    proof["admission_fingerprint"] = canonical_hash(proof["admission"])
    check_finals_results(spec, proof, evidence)
    if change == "admission":
        proof["admission"]["source_saved_head"] = "after-draw"
    else:
        proof["awards"][2]["reached_stage"] = evidence["results"][2]["stage"] = "group_position_4"
        if change == "fourth_in_wrong_group":
            proof["awards"][7]["reached_stage"] = evidence["results"][7]["stage"] = "group_position_3"
    with pytest.raises(AssertionError):
        check_finals_results(spec, proof, evidence)


def test_finals_require_credited_wins_and_knockout_stages_by_player_even_if_all_totals_match():
    spec = selection()[0].finals[0]
    proof, evidence = _mini_finals(spec)
    check_finals_results(spec, proof, evidence)
    for index in (0, 12, 14):
        changed = deepcopy(evidence)
        match = changed["matches"][index]
        match["winner_player_id"] = match["player_b_id"]
        with pytest.raises(AssertionError):
            check_finals_results(spec, proof, changed)
    evidence["results"][-1]["qualification_points"] = 1
    with pytest.raises(AssertionError):
        check_finals_results(spec, proof, evidence)


@pytest.mark.parametrize("a,b", [(0, 2), (12, 13)])
def test_finals_require_disjoint_round_robins_then_cross_group_semifinals(a, b):
    spec = selection()[0].finals[0]
    proof, evidence = _mini_finals(spec)
    left, right = (evidence["matches"][i] for i in (a, b))
    # Keep every player, win, point and match ID. Swap only the opponents.
    left["player_b_id"], right["player_b_id"] = right["player_b_id"], left["player_b_id"]
    with pytest.raises(AssertionError):
        check_finals_results(spec, proof, evidence)


def test_expected_details_preserve_slot_specific_formats_and_original_order_without_reusing_ids():
    request, _ = selection()
    spec = request.finals[0]
    proof, evidence = _mini_finals(spec)
    view = {"edition_evidence": {spec.edition_id: evidence}}
    report = {"matches": proof["match_ids"][::-1], "ordinary_bindings": {}, "finals": {spec.edition_id: proof}}
    expected = expected_details(request, report, view)
    assert list(expected) == report["matches"]
    assert [row[1] for row in expected.values()] == [spec.knockout_best_of] * 3 + [spec.group_best_of] * 12
    evidence["matches"].append(evidence["matches"][0])
    with pytest.raises(AssertionError):
        expected_details(request, report, view)
