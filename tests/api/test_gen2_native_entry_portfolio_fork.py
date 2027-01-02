"""Authenticated Fork -> Restore between two global native Entry Decision Slots."""

from tests.api.test_gen2_native_entry_portfolio import entry_career, finish_due


def _next(tour):
    due = tour.view()["pending_auto_entry"]
    reviewed = tour.review("resolve-live-entry", due["command_id"], data=due["data"])
    result = tour.execute(reviewed)
    assert tour.execute(reviewed) == result
    return due, result, tour.save()


def test_restore_child_between_portfolio_slots_and_replay_without_touching_parent(tmp_path, monkeypatch):
    # The complete private decisions are compared. Reading on demand leaves them out of the receipts.
    monkeypatch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", "0")
    career = entry_career(tmp_path, population=24)
    with career.serve() as original:
        for week in range(1, 4):
            finish_due(original, week)
            original.step("transition", f"open-w{week+1}")
            original.save()
        earlier, first, before_second = _next(original)
        due, second, parent_final = _next(original)
        assert [earlier["data"]["ordinal"], due["data"]["ordinal"]] == [1, 2]
        assert len(second["entry"]["rankings"]) == 1
        assert first["entry"]["portfolio_result"] != second["entry"]["portfolio_result"]

    child = "portfolio-restored-fork"
    career.fork(branch=child, revision="portfolio-restored-fork-v1")
    with career.serve(branch=child) as alternate:
        # Fork initially sees the parent's full sport; restoring to slot one
        # removes slot two from the child's active lineage, not from shared history.
        assert "pending_auto_entry" not in alternate.view()
        alternate.restore(before_second["saved_head_revision_id"])
        restored = alternate.view()
        assert restored["state"]["week"] == before_second["state"]["week"]
        assert restored["entry_portfolio"] == before_second["entry_portfolio"]
        assert restored["pending_auto_entry"] == due
        actual_due, child_result, child_final = _next(alternate)
        assert actual_due == due
        assert child_final["saved_head_revision_id"] != parent_final["saved_head_revision_id"]
        assert child_result["entry"]["rankings"] == second["entry"]["rankings"]
        assert child_result["entry"]["portfolio_result"] == second["entry"]["portfolio_result"]
        assert child_result["entry"]["resolution"] == second["entry"]["resolution"]

    with career.serve() as parent:
        assert parent.view()["saved_head_revision_id"] == parent_final["saved_head_revision_id"]
        assert parent.view()["entry_portfolio"] == parent_final["entry_portfolio"]
    with career.serve(branch=child) as alternate:
        assert alternate.view()["saved_head_revision_id"] == child_final["saved_head_revision_id"]
    assert career.audit(branch=child)["head"] == child_final["saved_head_revision_id"]
