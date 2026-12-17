"""Exact Saved competing-tournament evidence from generated native matches."""

from urllib.parse import urlencode

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_gen2_native_entry_portfolio import entry_career, finish_due
from tests.support.gen2_http import call

A, B = "synthetic-portfolio-a", "synthetic-portfolio-b"


def _review_url(tour, view, player, **changed):
    editions = {row["edition"]["edition_id"]: row for row in view["state"]["editions"]}
    keys = {
        "expected_revision_id": view["saved_head_revision_id"], "player_id": player,
        "source_edition_id": A, "target_edition_id": B,
        "expected_source_draw": canonical_hash(editions[A]["draw"]),
        "expected_target_draw": canonical_hash(editions[B]["draw"]),
    }
    return tour.url + "/saved-commitment-review?" + urlencode({**keys, **changed})


def test_real_qualification_distinguishes_advance_elimination_and_actual_simultaneous_slots(tmp_path):
    career = entry_career(tmp_path, population=8, concrete=True, commitment_collision=True)
    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        q_players = set()
        for ordinal in range(1, 3):
            slot = tour.view()["next_slot"]
            assert slot["number"] == ordinal and all(row["edition_id"] == A for row in slot["matches"])
            players = {match[key] for match in slot["matches"] for key in ("player_a_id", "player_b_id")}
            if ordinal == 1:
                assert len(players) == 4
                q_players = players
            receipt = tour.step("next-slot", f"qualify-earlier-edition-{ordinal}")
            assert receipt["completed"] == (2 if ordinal == 1 else 1) and not receipt["remaining"]
            assert not receipt["impact"].get("walkover_match_ids")
            assert "saved_commitment_review" not in tour.view()  # A dirty slot cannot advertise a Saved review.
            saved = tour.save()
        assert saved["next_slot"]["number"] == 5
        pending_slots = saved["next_slot"]["matches"]
        a_players = {mid[key] for mid in pending_slots if mid["edition_id"] == A for key in ("player_a_id", "player_b_id")}
        b_players = {mid[key] for mid in pending_slots if mid["edition_id"] == B for key in ("player_a_id", "player_b_id")}
        assert a_players & b_players
        # Before Edition completion the public aggregate has no match detail.
        # The played final's two archived feeder participants are independently
        # visible in its normal slot and exactly one advances to the Main field.
        champion, = players & a_players
        assert champion in q_players
        b_edition = next(row for row in saved["state"]["editions"] if row["edition"]["edition_id"] == B)
        b_inputs = b_edition["canonical_binding"]["draw_input"]
        b_drawn = set(b_inputs["direct_main_player_ids"] + b_inputs["qualification_player_ids"])
        losers = q_players - {champion}
        adopted_losers = sorted(losers & b_drawn)
        assert adopted_losers and champion in b_drawn
        winner_url = _review_url(tour, saved, champion)
        advanced = call("GET", winner_url, 200)
        assert advanced["source"]["sporting_state"] == "advanced_in_owned_draw"
        assert advanced["source"]["last_real_match"]["outcome"] == "win"
        eliminated = call("GET", _review_url(tour, saved, adopted_losers[0]), 200)
        assert eliminated["source"]["sporting_state"] == "eliminated"
        assert eliminated["source"]["last_real_match"]["outcome"] == "loss"
        assert eliminated["source"]["known_unplayed_match"] is None
        assert eliminated["same_known_match_slot"] is None and eliminated["collision_position"] is None

        real_collision = call("GET", _review_url(tour, saved, min(a_players & b_players)), 200)
        assert real_collision["same_known_match_slot"] is True
        assert real_collision["collision_position"] == [8, 5]
        capability = saved["saved_commitment_review"]
        assert capability["schema_version"] == "gen2_saved_commitment_review_capability.v1"
        assert capability["saved_revision_id"] == saved["saved_head_revision_id"]
        assert capability["saved_root"] == real_collision["saved_root"]
        advertised = [row for row in capability["rows"] if row["player_id"] == real_collision["player_id"]]
        assert advertised and all(row["editions"] == [A, B] and row["warning_position"][0] < 8 for row in advertised)
        assert all(set(row) == {"player_id", "editions", "timing", "reason", "warning_position"} for row in advertised)
        for review in (advanced, eliminated, real_collision):
            assert not review["conditional_declaration_verified"] and not review["travel_evaluated"]
            assert not review["can_withdraw"] and not review["can_assign_sanction"]
            assert review["review_fingerprint"] == canonical_hash({k: v for k, v in review.items() if k != "review_fingerprint"})
        call("GET", _review_url(tour, saved, champion, expected_target_draw="0" * 64), 409)
        call("GET", _review_url(tour, saved, champion, expected_revision_id="stale"), 409)
        call("GET", _review_url(tour, saved, champion, target_edition_id=A), 409)
        call("GET", _review_url(tour, saved, champion, source_edition_id=B, target_edition_id=A,
             expected_source_draw=advanced["target"]["draw_fingerprint"],
             expected_target_draw=advanced["source"]["draw_fingerprint"]), 409)
        call("GET", winner_url + "&player_id=duplicate", 422)
        assert tour.view() == saved
    with career.serve() as tour:
        assert call("GET", _review_url(tour, saved, champion), 200) == advanced
    replay = career.audit()
    assert replay["anchor"] == "not-used" and replay["head"] == saved["saved_head_revision_id"]
