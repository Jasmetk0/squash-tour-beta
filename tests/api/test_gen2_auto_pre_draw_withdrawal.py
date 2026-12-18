"""Reviewed native withdrawal batch: actual reserves, matches and signed replay."""

import hashlib

import pytest

from beta_engine.experiment_gen2.native_pre_draw_withdrawal import STAGE
from tests.api.test_gen2_native_auto_entry import EDITION, auto, create_auto
from tests.support.gen2_http import call
from tests.support.gen2_reviewed_campaign import advance_to


def impact(tour, review):
    return call("POST", tour.url + "/preview", 200, review["command"])["impact"]


def checksum(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


@pytest.mark.smoke
def test_actual_pre_draw_withdrawal_promotes_frozen_reserve_and_replays(tmp_path):
    career = create_auto(tmp_path)
    with career.serve() as tour:
        tour.execute(auto(tour, "announce"))
        assert "pre_draw_withdrawal_options" not in tour.save()
        # The command cannot bypass later application and ranking authority.
        auto(tour, STAGE, expected=409, withdrawals=[{"player_id": "unavailable", "reason_category": "illness"}])
        advance_to(tour, 0, 4)
        main = tour.execute(auto(tour, "main"))["entry"]
        tour.save()
        advance_to(tour, 0, 5)
        q = tour.execute(auto(tour, "qualification"))["entry"]
        tour.save()
        assert q["ranking"] == main["ranking"]
        advance_to(tour, 0, 6)
        original = tour.view()
        base = impact(tour, auto(tour, "draw"))["approved_field"]
        assert original["pre_draw_withdrawal_options"] == {
            "schema_version": "native_pre_draw_withdrawal_options.v1",
            "edition_id": EDITION,
            "command_id": f"native-entry:{EDITION}:{STAGE}",
            "saved_revision_id": original["saved_head_revision_id"],
            "week": original["state"]["week"],
            "candidates": [
                {"player_id": pid, "field": lane}
                for lane, key in (
                    ("main", "direct_main_player_ids"),
                    ("qualification", "qualification_player_ids"),
                    ("reserve", "below_qualification_cut_player_ids"),
                )
                for pid in base[key]
            ],
        }
        main_out, qual_out = base["direct_main_player_ids"][0], base["qualification_player_ids"][1]
        top_promotion = base["qualification_player_ids"][0]
        real_reserves = base["below_qualification_cut_player_ids"][:2]
        assert len(real_reserves) == 2

        rows = [{"player_id": pid, "reason_category": reason}
                for pid, reason in ((main_out, "illness"), (qual_out, "injury"))]
        duplicate = [rows[0], rows[0]]
        foreign = [{"player_id": "never-applied", "reason_category": "illness"}]
        for invalid in (duplicate, foreign):
            auto(tour, STAGE, expected=409, withdrawals=invalid)
            assert tour.view() == original
        first = auto(tour, STAGE, withdrawals=rows)
        second = auto(tour, STAGE, withdrawals=rows[::-1])
        planned = impact(tour, first)
        assert planned == impact(tour, second), "Reversing the batch must not affect its decision"
        assert tour.view() == original, "Review must not record a withdrawal"
        assert planned["withdrawal"]["base_field"] == base
        repaired = planned["withdrawal"]["repaired_field"]
        assert repaired["withdrawn_player_ids"] == sorted((main_out, qual_out))
        assert set(repaired["direct_main_player_ids"]) == set(base["direct_main_player_ids"][1:]) | {top_promotion}
        assert repaired["qualification_player_ids"] == base["qualification_player_ids"][2:] + real_reserves

        receipt = tour.execute(first)
        assert tour.execute(first) == receipt
        assert not tour.view()["saved"]
        assert "pre_draw_withdrawal_options" not in tour.view()
        tour.review("transition", "cannot-skip-draw", expected=409)
        auto(tour, "draw", expected=409)
        withdrawn_saved = tour.save()
        assert "pre_draw_withdrawal_options" not in withdrawn_saved
        assert tour.execute(first) == receipt
        # A retry cannot smuggle an additional applicant through the same ID.
        tour.execute(second | {"command": second["command"] | {"seed": 232}}, expected=409)
        assert tour.view() == withdrawn_saved
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == withdrawn_saved["saved_head_revision_id"]
        draw = tour.execute(auto(tour, "draw"))
        assert draw["approved_field"] == repaired
        assert draw["entry"]["withdrawal_fingerprint"] == receipt["withdrawal_fingerprint"]
        tour.save()
        auto(tour, STAGE, expected=409, withdrawals=rows)
        advance_to(tour, 0, 7)
        resolved = set(repaired["direct_main_player_ids"] + repaired["qualification_player_ids"])
        assert len(resolved) == 7
        participants = set()
        for slot in range(1, 5):
            for match in tour.view()["next_slot"]["matches"]:
                participants.update((match["player_a_id"], match["player_b_id"]))
            tour.step("next-slot", f"repaired-play-{slot}")
            tour.save()
        assert participants == resolved
        tour.step("confirm-result", "confirm-withdrawn-edition", edition_id=EDITION)
        tour.save()
        published = advance_to(tour, 0, 8)
        row = published["edition_evidence"][EDITION]
        assert len(row["matches"]) == 6 and all(item["rally_count"] for item in row["matches"])
        awardees = {p["player_id"] for p in published["state"]["rankings"][-1]["rows"]
                    if any(r["edition_id"] == EDITION for r in p["counted_results"])}
        assert awardees == participants
        assert not awardees.intersection((main_out, qual_out))
    with career.serve() as tour:
        assert tour.view()["edition_evidence"] == published["edition_evidence"]
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
    before = checksum(career.database)
    audit = career.audit()
    assert audit["head"] == published["saved_head_revision_id"]
    assert audit["revisions"] == audit["steps"] == 17
    assert checksum(career.database) == before


@pytest.mark.smoke
def test_withdrawal_exhausting_real_field_is_signed_without_fabricated_reserves(tmp_path):
    career = create_auto(tmp_path)
    with career.serve() as tour:
        for week, stage in ((1, "announce"), (4, "main"), (5, "qualification")):
            advance_to(tour, 0, week)
            tour.execute(auto(tour, stage))
            tour.save()
        advance_to(tour, 0, 6)
        field = impact(tour, auto(tour, "draw"))["approved_field"]
        all_available = (
            field["direct_main_player_ids"] + field["qualification_player_ids"]
            + field["below_qualification_cut_player_ids"]
        )
        assert len(all_available) >= 7
        withdrawal = tour.execute(auto(tour, STAGE, withdrawals=[
            {"player_id": pid, "reason_category": "personal"} for pid in all_available
        ]))
        tour.save()
        result = tour.execute(auto(tour, "draw"))["entry"]
        assert result["outcome"] == "insufficient_applications"
        assert result["withdrawal_fingerprint"] == withdrawal["withdrawal_fingerprint"]
        assert result["field"]["withdrawn_player_ids"] == sorted(all_available)
        assert not result["field"]["direct_main_player_ids"] and not result["field"]["qualification_player_ids"]
        tour.save()
        final = advance_to(tour, 0, 8)
        assert not final["next_slot"] and EDITION not in final["edition_evidence"]
    assert career.audit()["head"] == final["saved_head_revision_id"]
