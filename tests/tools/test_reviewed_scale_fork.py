import pytest

from tools.gen2_controlled_bench.reviewed_three_seasons import (
    phase_matches,
    qualifier_witness,
    schedule,
)


def test_eight_reviewed_windows_are_unique_and_play_a_dense_w52():
    windows = schedule(1, False, review_eight=True)
    assert [window.week for window in windows] == [4, 10, 16, 22, 28, 34, 40, 52]
    assert len({window.template for window in windows}) == 4
    editions = [member for window in windows for member, _ in window.members()]
    assert len({member.edition_id for member in editions}) == 16
    assert sum(member.qualifier_spots for member in editions) == 24
    assert sum(sum(map(sum, member.rounds)) for member in editions) == 130


def test_slot_matching_keeps_q_then_main_even_with_reused_slot_number():
    q = {"slot": 1, "week": {"week": 7}}
    main = {"slot": 1, "week": {"week": 8}}
    assert phase_matches([main, q], 7, [1], 8, [1], 8) == ([q], [main])
    with pytest.raises(ValueError, match="overlap"):
        phase_matches([main], 8, [1], 8, [1], 8)
    with pytest.raises(KeyError):
        phase_matches([{"slot": 9}], 7, [1], 8, [1], 8)


def test_staggered_review_has_two_dated_calendars_and_the_same_end_boundary():
    windows = schedule(2, False, stagger_two=True)
    assert [w.week for w in windows if w.season == 0] == [4, 12, 28, 52]
    assert [w.week for w in windows if w.season == 1] == [6, 18, 35, 52]
    assert sum(sum(map(sum, m.rounds)) for w in windows for m, _ in w.members()) == 158
    with pytest.raises(ValueError, match="two played seasons"):
        schedule(1, False, stagger_two=True)


def test_qualification_witness_rejects_replaced_final_winner():
    window = schedule(2, False, stagger_two=True)[0]
    played = {}
    for member, entity in window.members():
        config = entity["payload"]
        q_slots, main_slots = config["qualification_slots"], config["main_slots"]
        q_rounds, main_rounds = member.rounds
        winner = "advanced-player"
        by_slot = {
            slot: [
                {"slot": slot, "winner_player_id": winner, "rally_count": 1,
                 "player_a_id": winner, "player_b_id": "other-player"}
                for _ in range(count)
            ]
            for slots, rounds in ((q_slots, q_rounds), (main_slots, main_rounds))
            for slot, count in zip(slots, rounds, strict=True)
        }
        played[member.edition_id] = [row for rows in by_slot.values() for row in rows]
    witnessed = qualifier_witness(window, played)
    assert len(witnessed) == 2 and all(value[0] == {"advanced-player"} for value in witnessed.values())
    raw = next(iter(played.values()))
    q_final_slot = next(window.members())[1]["payload"]["qualification_slots"][-1]
    next(row for row in raw if row["slot"] == q_final_slot)["winner_player_id"] = "not-in-main"
    with pytest.raises(AssertionError):
        qualifier_witness(window, played)
