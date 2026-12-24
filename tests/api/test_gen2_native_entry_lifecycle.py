"""Lifecycle eligibility controls over real native SQLite and loopback Admin."""

import pytest

from tests.support.gen2_native_qmain import (
    ADOPTION,
    CompositionCase,
    published_professionals,
    same_sporting_state,
)


@pytest.mark.smoke
def test_owned_active_but_not_turned_pro_is_not_an_entry(tmp_path):
    case = CompositionCase("synthetic-v87-lifecycle", population=40)
    career = case.create(tmp_path)
    with career.serve() as tour:
        tour.step("transition", "start-review-week")
        signed = tour.save()
    with career.serve() as tour:
        cold = tour.view()
        assert cold["saved_head_revision_id"] == signed["saved_head_revision_id"]
        assert cold["saved"]
        same_sporting_state(cold, signed)
        qualified = published_professionals(signed)
        active = {p["player_id"] for p in signed["players"] if p["status"] == "active"}
        # Both sets are nonempty on the real generated roster. An owned, active
        # but unqualified player cannot be made professional by a first Entry.
        assert len(qualified) >= case.entrants
        aspirants = sorted(active.difference(qualified))
        assert aspirants
        field = qualified[:case.entrants]
        intent = {
            "schema_version": ADOPTION,
            "edition_id": case.edition_id,
            "player_ids": [*field[:-1], aspirants[0]],
        }
        failed = tour.review("create-edition", "reject-aspirant", data=intent, expected=409)
        assert "has not turned pro" in str(failed)
        assert tour.view() == cold
        tour.step("create-edition", "admit-professionals", data={**intent, "player_ids": field})
        saved = tour.save()
        assert saved["saved"]
        assert saved["saved_head_revision_id"] != signed["saved_head_revision_id"]
    assert career.audit()["head"] == saved["saved_head_revision_id"]


@pytest.mark.smoke
def test_ai_turn_pro_and_retirement_survive_native_season_boundary(tmp_path):
    from tests.support.gen2_native import NativeScenario

    # A short generated calendar tests elapsed Run weeks, not a FAX fixture.
    career = NativeScenario(name="Synthetic season lifecycle", width=8, population=96).create(
        tmp_path / "career.sqlite",
    )
    decisions = {}
    snapshots = {}
    with career.serve() as tour:
        for index in range(1, 9):
            action = "season-transition" if index == 8 else "transition"
            before = tour.view()
            tour.step(action, f"week-{index + 1}")
            saved = tour.save()
            transition = saved["state"]["transitions"][-1]
            for decision in transition.get("turn_pro_decisions", []):
                pid = decision["player_id"]
                assert pid not in decisions
                assert decision["decision_source"] == "player_ai"
                assert decision["effective_week"] == saved["state"]["week"]
                assert pid not in published_professionals(before)
                assert transition["turn_pro_model"] is not None
                decisions[pid] = decision["effective_week"]
            snapshots[index + 1] = saved
    # Published rankings may intentionally lag the lifecycle by a week.
    first_pro = {pid for pid, week in decisions.items() if week["season_index"] == 0 and week["week"] <= 4}
    assert first_pro
    assert first_pro <= set(published_professionals(snapshots[5]))
    retired = {row["player_id"] for row in snapshots[8]["players"] if row["status"] == "retired"}
    assert retired
    following = snapshots[9]
    assert following["state"]["week"]["season_index"] == following["state"]["week"]["week"] == 1
    assert retired <= {row["player_id"] for row in following["players"] if row["status"] == "retired"}
    assert retired.isdisjoint(published_professionals(following))
    assert first_pro <= set(published_professionals(following))
    with career.serve() as reopened:
        cold = reopened.view()
        assert cold["saved"]
        assert cold["saved_head_revision_id"] == following["saved_head_revision_id"]
        same_sporting_state(cold, following)
    audit = career.audit()
    assert audit["anchor"] == "not-used"
    assert audit["head"] == following["saved_head_revision_id"]
    assert audit["steps"] == audit["revisions"] == 8
