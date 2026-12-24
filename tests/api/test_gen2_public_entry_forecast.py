"""Authenticated opt-in public Entry forecast through real Admin, SQLite and replay."""

import pytest

from beta_engine.domain.tournaments.public_entry_forecast import (
    PublicEntryForecastPolicy,
)
from tests.api.test_gen2_native_entry_portfolio import entry_career, finish_due


@pytest.mark.parametrize("entry_result", (None, "entry_portfolio_result.v2"))
def test_forecast_does_not_read_current_candidates_and_plays_both_editions(tmp_path, entry_result):
    policy = PublicEntryForecastPolicy(
        schema_version="public_entry_forecast_policy.v1", observation_count=2, minimum_observations=1,
        admission_weight=0.25, sporting_gain_weight=0.5, minimum_admission_rate=0,
    )
    career = entry_career(tmp_path, forecast_policy=policy, entry_result=entry_result)
    receipts = {}
    editions = ("synthetic-portfolio-a", "synthetic-portfolio-b")
    with career.serve() as tour:
        for week in range(1, 9):
            if week == 3:
                pending = tour.view()["pending_auto_entry"]
                assert pending["data"]["schema_version"] == "native_entry_portfolio_slot.v2"
                for invalid_schema in ("native_entry_portfolio_slot.v1", ["native_entry_portfolio_slot.v2"]):
                    tour.review("resolve-live-entry", pending["command_id"],
                                data={**pending["data"], "schema_version": invalid_schema}, expected=409)
            receipts[week] = finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        for slot in range(1, 9):
            tour.step("next-slot", f"game-{slot}")
            tour.save()
        for eid in editions:
            tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
            tour.save()
        tour.step("transition", "publish-w10")
        terminal = tour.save()
        assert all(len(terminal["edition_evidence"][eid]["matches"]) == 6 for eid in editions)
        assert all(m["rally_count"] for eid in editions for m in terminal["edition_evidence"][eid]["matches"])
        assert "forecast" not in terminal["entry_portfolio"]
    first = receipts[3][0]
    assert first["forecast"]["source"][editions[0]]["prior_lists"] == []
    second = receipts[3][1]["forecast"]["source"][editions[0]]
    assert [row[0] for row in second["prior_lists"]] == [[2, 1]]
    both = receipts[4][1]["forecast"]["source"]
    assert set(both) == set(editions)
    assert all(row[0] < [3, 2] for event in both.values() for row in event["prior_lists"])
    assert both[editions[1]]["ranking_week"] == 3  # then-current ranking, before B Main close
    assert receipts[6][1]["forecast"]["source"][editions[1]]["ranking_week"] == 4  # B Main-close
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == terminal["saved_head_revision_id"]
    assert career.audit()["head"] == terminal["saved_head_revision_id"]
