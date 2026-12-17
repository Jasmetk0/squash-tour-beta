"""Actual overlapping participation is not a conditional declaration."""

from collections import defaultdict
from types import SimpleNamespace

import pytest

from beta_engine.experiment_gen2.native_saved_commitment_review import (
    _accepted_participation,
    _sporting_state,
)
from tests.api.test_gen2_native_entry_portfolio import entry_career, finish_due
from tests.api.test_gen2_saved_commitment_review import A, B, _review_url
from tests.support.gen2_http import call


def test_reports_actual_earlier_play_after_later_debut_and_known_prior_elimination(tmp_path):
    career = entry_career(tmp_path, population=8, concrete=True, accepted_overlap=True)
    by_slot = {}
    played = defaultdict(list)
    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        for number in (1, 2, 5, 6, 7, 8, 9, 10):
            slot = tour.view()["next_slot"]
            assert slot["number"] == number and not slot.get("conflicts")
            expected = A if number in (1, 2, 5, 10) else B
            assert {row["edition_id"] for row in slot["matches"]} == {expected}
            by_slot[number] = {m[key] for m in slot["matches"] for key in ("player_a_id", "player_b_id")}
            receipt = tour.step("next-slot", f"interleaved-accepted-slot-{number}")
            assert receipt["completed"] == len(slot["matches"]) and receipt["remaining"] == 0
            assert not receipt["impact"].get("walkover_match_ids")
            saved = tour.save()
            for player in by_slot[number]:
                played[(expected, player)].append(number)
            if number == 5:
                later = next(item for item in saved["state"]["editions"] if item["edition"]["edition_id"] == B)
                inputs = later["canonical_binding"]["draw_input"]
                waiting = min(by_slot[5] & set(inputs["direct_main_player_ids"] + inputs["qualification_player_ids"]))
                before = call("GET", _review_url(tour, saved, waiting), 200)["accepted_participation"]
                assert before["relation"] == "not_yet_proven" and before["first_target_match"] is None

        overlap_player = min(player for player in by_slot[10] if played[(B, player)])
        ended_player = min(player for player in by_slot[1] - by_slot[5] if played[(B, player)])
        overlap = call("GET", _review_url(tour, saved, overlap_player), 200)
        ended = call("GET", _review_url(tour, saved, ended_player), 200)
        a, b = overlap["accepted_participation"], ended["accepted_participation"]
        assert a["relation"] == "source_continued_after_target_started"
        assert a["first_source_match"]["position"] == [8, played[(A, overlap_player)][0]]
        assert a["first_target_match"]["position"] == [8, played[(B, overlap_player)][0]]
        assert overlap["source"]["last_real_match"]["position"] == [8, 10]
        assert a["first_source_match"]["position"] < a["first_target_match"]["position"] < [8, 10]
        assert b["relation"] == "source_ended_before_target_started" and ended["source"]["sporting_state"] == "eliminated"
        assert ended["source"]["last_real_match"]["position"] == [8, played[(A, ended_player)][-1]]
        assert ended["source"]["last_real_match"]["position"] < b["first_target_match"]["position"]
        for review in (overlap, ended):
            assert review["collision_position"] is None
            assert not review["conditional_declaration_verified"] and not review["travel_evaluated"]
            assert not review["can_withdraw"] and not review["can_assign_sanction"]
        assert tour.view() == saved
    with career.serve() as tour:
        assert call("GET", _review_url(tour, saved, overlap_player), 200) == overlap
    audit = career.audit()
    assert audit["anchor"] == "not-used" and audit["head"] == saved["saved_head_revision_id"]


def test_earlier_edition_start_does_not_imply_earlier_player_participation():
    def result(slot, week=8):
        record = SimpleNamespace(week=SimpleNamespace(ordinal=week), match_id=str(slot),
                                 result=SimpleNamespace(winner_player_id="p"), fingerprint="a"*64)
        return slot, 1, record

    source = {"sporting_state": "advanced_in_owned_draw", "last_real_match": {"position": [8, 10]}}
    assert _accepted_participation(source, [result(10)], [result(6)], "p")["relation"] == "not_yet_proven"
    with pytest.raises(ValueError, match="one physical slot"):
        _accepted_participation(source, [result(1), result(7), result(10)], [result(6), result(7)], "p")
    distinct_weeks = _accepted_participation(source, [result(4, 7), result(10, 8)], [result(4, 8)], "p")
    assert distinct_weeks["relation"] == "source_continued_after_target_started"
    assert distinct_weeks["first_source_match"]["position"] == [7, 4]
    assert distinct_weeks["first_target_match"]["position"] == [8, 4]


def test_champion_requires_accepted_winning_terminal_not_an_inferred_feeder():
    graph = SimpleNamespace(champion_player_id="p")
    winner = SimpleNamespace(result=SimpleNamespace(loser_player_id="q", winner_player_id="p"), match_id="semifinal")
    assert _sporting_state("p", None, graph, "final") == "drawn_without_accepted_match"
    assert _sporting_state("p", winner, graph, "final") == "advanced_in_owned_draw"
    winner.match_id = "final"
    assert _sporting_state("p", winner, graph, "final") == "completed_champion"
