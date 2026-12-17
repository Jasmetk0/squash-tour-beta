"""Two larger native brackets using the same real frozen Global Slots."""

import pytest

from tests.api.test_gen2_native_qmain_mixed import _points
from tests.api.test_gen2_native_qmain_season_campaign import _advance_to
from tests.support.gen2_native_qmain import (
    PaddedPairCase,
    complete_match_hashes,
    players_in,
    same_sporting_state,
)


@pytest.mark.smoke
def test_two_padded_editions_save_shared_40_match_week_and_replay(tmp_path):
    case = PaddedPairCase("synthetic-padded-pair", play_week=4)
    career = case.create(tmp_path, confirm_changed_source=True)
    with career.serve() as tour:
        review = _advance_to(tour, 0, 2)
        fields = case.review_fields(review)
        left, right = case.edition_ids
        tour.step("create-edition", f"approve-{left}", data=case.intent(left, fields[left]))
        tour.save()
        refusal = tour.review("transition", "cannot-omit-right", expected=409)
        assert f"configured_pair_saved_approval_required:{right}" in str(refusal)
        refusal = tour.review(
            "create-edition", "cannot-reuse-a-player", data=case.intent(right, [fields[left][0], *fields[right][1:]]),
            expected=409,
        )
        assert "cannot double-book a player" in str(refusal)
        tour.step("create-edition", f"approve-{right}", data=case.intent(right, fields[right]))
        tour.save()
        _advance_to(tour, 0, case.play_week)
        q_slot_rows = case.play(tour, last_slot=2)
        after_q = tour.save()

    with career.serve() as tour:
        same_sporting_state(tour.view(), after_q)
        all_slots = {**q_slot_rows, **case.play(tour, first_slot=3)}
        done = tour.save()
        assert [len(rows) for rows in all_slots.values()] == [8, 8, 10, 8, 4, 2]
        assert set(done["edition_evidence"]) == set(case.edition_ids)
        for event, roster in fields.items():
            matches = {r["match_id"]: r for r in done["edition_evidence"][event]["matches"]}
            assert len(matches) == 20
            assert set(matches) == {m["match_id"] for rows in all_slots.values() for m in rows if m["edition_id"] == event}
            q = [matches[r["match_id"]] for rows in q_slot_rows.values() for r in rows if r["edition_id"] == event]
            q_winners = {r["winner_player_id"] for r in q[4:]}
            q_losers = players_in(q) - q_winners
            main = [matches[r["match_id"]] for sid, rows in all_slots.items() if sid > 2
                    for r in rows if r["edition_id"] == event]
            assert len(q_winners) == 4 and len(q_losers) == 8
            assert players_in(main) == set(roster) - q_losers
            assert all(r["rally_count"] for r in matches.values())
            tour.step("confirm-result", f"confirm-{event}", edition_id=event)
            tour.save()
        published = _advance_to(tour, 0, case.play_week + 1)
        assert _points(published).keys() == {(p, event) for event, roster in fields.items() for p in roster}

    with career.serve() as tour:
        same_sporting_state(tour.view(), published)
    audit = career.audit()
    assert audit["head"] == published["saved_head_revision_id"] and audit["steps"] == 14
    ids = [row["match_id"] for rows in all_slots.values() for row in rows]
    exact = complete_match_hashes(career, audit["head"], ids)
    assert len(exact) == 40
    assert all(len({exact[r["match_id"]]["slot_checkpoint"] for r in rows}) == 1 for rows in all_slots.values())
