"""A player who retired before the Finals gives the place to the next one of the Race (Master 12.2, 26.1)."""
import pytest

from tests.api import test_gen2_finals_group_tie
from tests.api.test_gen2_finals_group_tie import FINALS, drawn_finals
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.support.gen2_early_retirement import create, earlier_engine

SEED = 542  # the champion of the direct entry Edition and the seventh of the Race retire in the cutoff week
RETIRED = ["P-2030-GER-0036", "P-2030-GER-0016"]


def finals_of(view):
    finals = view["entry_portfolio"]["finals"]
    return finals, [row["player_id"] for row in finals["participants"]]


@pytest.mark.pr_critical
def test_the_place_of_a_retired_player_goes_to_the_next_one_of_the_race(tmp_path):
    career = drawn_finals(tmp_path, seed=SEED, create=create)
    with career.serve() as tour:
        view = tour.view()
        finals, participants = finals_of(view)
        race = [row["player_id"] for row in finals["race"]]
        # The frozen Race still shows where they finished; only the places move on.
        assert [race.index(player) + 1 for player in RETIRED] == [1, 7]
        assert finals["passed_over"] == [{"player_id": player, "reason": "retired"} for player in RETIRED]
        assert participants == [player for player in race[:10] if player not in RETIRED]
        assert [row["seed"] for row in finals["participants"]] == list(range(1, 9))
        for slot in (1, 3, 5, 7, 9):
            assert view["next_slot"]["number"] == slot and not view["next_slot"]["blockers"]
            tour.step("next-slot", f"finals-slot-{slot}")
            view = tour.save()
        tour.step("confirm-result", "finals-confirm", edition_id=FINALS)
        tour.save()
        tour.step("transition", "open-w11")
        finished = tour.save()
    with career.serve() as tour:
        reopened = tour.view()
        assert reopened["saved_head_revision_id"] == finished["saved_head_revision_id"]
        assert finals_of(reopened) == (finals, participants)
    assert career.audit()["head"] == finished["saved_head_revision_id"]


@pytest.mark.pr_critical
def test_a_career_stopped_by_the_earlier_rule_opens_and_continues_after_restore(tmp_path, monkeypatch):
    with earlier_engine(monkeypatch):
        career = drawn_finals(tmp_path, seed=SEED, create=create)
        with career.serve() as tour:
            stopped = tour.view()
            finals, participants = finals_of(stopped)
            assert participants == [row["player_id"] for row in finals["race"][:8]] and set(RETIRED) <= set(participants)
            tour.review("next-slot", "cannot-play", expected=409)
    with career.serve() as tour:
        # The Saved decision stays exactly as it was made.
        view = tour.view()
        assert view["saved_head_revision_id"] == stopped["saved_head_revision_id"]
        assert finals_of(view) == (finals, participants) and "passed_over" not in finals
        before_admission = tour.lineage()["saved_revisions"][-3]["revision_id"]
        tour.restore(before_admission)
        finish_due(tour, 10)
        continued, field = finals_of(tour.view())
        assert [row["player_id"] for row in continued["passed_over"]] == RETIRED and not set(RETIRED) & set(field)
        tour.step("next-slot", "finals-slot-1")
        played = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == played["saved_head_revision_id"]
    # Replay repeats both decisions, each by the rule under which it was Saved.
    assert career.audit()["head"] == played["saved_head_revision_id"]


def test_an_unsaved_admission_of_the_earlier_engine_is_recovered(tmp_path, monkeypatch):
    def leave_unsaved(tour, week):
        if week != 10:
            return finish_due(tour, week)
        due = tour.view()["pending_auto_entry"]
        assert due["data"]["stage"] == "finals-admission"
        tour.step("resolve-live-entry", due["command_id"], data=due["data"])

    with earlier_engine(monkeypatch):
        with monkeypatch.context() as patch:
            patch.setattr(test_gen2_finals_group_tie, "finish_due", leave_unsaved)
            career = drawn_finals(tmp_path, seed=SEED, create=create)
    with career.serve() as tour:
        before_admission = tour.view()["saved_head_revision_id"]
        # The confirmation belongs to the earlier selection, so exactly that one comes back.
        finals, participants = finals_of(tour.save())
        assert set(RETIRED) <= set(participants) and "passed_over" not in finals
        tour.restore(before_admission)
        finish_due(tour, 10)
        assert not set(RETIRED) & set(finals_of(tour.view())[1])
        saved = tour.view()["saved_head_revision_id"]
    assert career.audit()["head"] == saved
