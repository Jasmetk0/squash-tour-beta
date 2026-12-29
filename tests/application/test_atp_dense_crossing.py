"""Synthetic negative controls for exact W48–52 Entry evidence."""
import pytest

from tests.support.atp_dense_crossing import SLOTS, check_entries

pytestmark = pytest.mark.smoke


def _evidence():
    fields = {"left": "ab", "right": "cd"}
    payload = {
        "crossing": dict.fromkeys(fields, "s1-w49-rank"),
        "prior_season_main_applications": {k: {"48": 4} for k in fields},
        "bindings": {eid: {"draw_input": {
            "direct_main_player_ids": [a], "qualification_player_ids": [b],
        }} for eid, (a, b) in fields.items()},
    }
    positions = {}
    for week, slot in SLOTS:
        apps = []
        for eid, retained in fields.items():
            for pid in "abcd":
                status = "provisional"
                if (week, slot) >= (48, 2) and pid not in retained:
                    status = "withdrawn"
                elif (week, slot) == SLOTS[-1]:
                    status = "confirmed"
                apps.append({"application_id": eid + pid, "origin": "main", "origin_position": [47, 1],
                             "edition_id": eid, "player_id": pid, "status": status})
        positions[week, slot] = {
            "stage": "decide", "week": week, "ordinal": slot, "portfolio": "joint",
            "rankings": dict(payload["crossing"]) if week >= 48 else {},
            "portfolio_result": {"applications": apps},
        }
    draws = {k: {"stage": "draw", "week": 51, "ordinal": 1, "portfolio": "joint",
                 "edition_id": k, "outcome": "drawn", "ranking": "s1-w49-rank"} for k in fields}
    return positions, draws, payload


@pytest.mark.parametrize("defect", [
    "count", "slot", "missing_rank", "wrong_rank", "early_origin", "duplicate_id", "duplicate_player",
    "replaced_application", "competing_seat", "withdrawn_qualifier", "draw_after_rollover", "wrong_draw",
])
def test_one_applicant_cannot_stand_in_for_the_joint_receipts(defect):
    decisions, draws, payload = _evidence()
    assert check_entries(decisions, draws, "joint", payload) == {"left": 2, "right": 2}
    closing = decisions[SLOTS[-1]]
    apps = closing["portfolio_result"]["applications"]
    if defect == "count":
        payload["prior_season_main_applications"] = {k: {"48": 1} for k in draws}
    elif defect == "slot":
        del decisions[48, 1]
    elif defect == "missing_rank":
        del closing["rankings"]["left"]
    elif defect == "wrong_rank":
        decisions[48, 1]["rankings"]["right"] = "another"
    elif defect == "early_origin":
        apps[0]["origin_position"] = [46, 1]
    elif defect == "duplicate_id":
        apps[0]["application_id"] = apps[-1]["application_id"]
    elif defect == "duplicate_player":
        apps[0]["player_id"] = "b"
    elif defect == "replaced_application":
        apps[0]["application_id"] = "replacement"
    elif defect == "competing_seat":
        apps[4]["status"] = "confirmed"
    elif defect == "withdrawn_qualifier":
        payload["bindings"]["left"]["draw_input"]["qualification_player_ids"] = ["c"]
    elif defect == "draw_after_rollover":
        draws["right"]["week"] = 52
    else:
        draws["right"]["edition_id"] = "left"
    with pytest.raises(AssertionError):
        check_entries(decisions, draws, "joint", payload)
