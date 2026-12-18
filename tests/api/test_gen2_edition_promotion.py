"""Exact Phase 10F synthetic Draft promotion, actual Tour slots and restart."""
from copy import deepcopy

import pytest

from beta_engine.experiment_gen2.managed_profiles import PADDED_DRAW, REVIEWED, package
from tests.api.test_gen2_edition_drafts import apply, draft_view, header, review
from tests.support.gen2_native_qmain import (
    CompositionCase,
    PaddedCompositionCase,
    published_professionals,
)

PROMOTE = "native_edition_draft_promotion.v1"


class ManagedPaddedComposition(PaddedCompositionCase):
    def category(self):
        return package(REVIEWED[PADDED_DRAW]).model_dump(mode="json")


@pytest.mark.smoke
@pytest.mark.parametrize("case", [
    CompositionCase("synthetic-neutral-w52"),
    CompositionCase("synthetic-neutral-w52-two-round-q", main=4, qualifier_spots=1, main_seed_count=1),
    ManagedPaddedComposition("synthetic-neutral-w52-padded", play_week=4),
])
def test_promote_only_complete_saved_source_then_announce_enter_and_play(tmp_path, case):
    edition = case.edition_id
    career = case.create(tmp_path)
    root = header(career, career.root)
    with career.serve() as tour:
        position = draft_view(tour)["promotion"]
        assert position["state"] == "source_available"
        preset = position["draft"]
        assert preset["edition_id"] == edition
        binding = {"edition_id": edition, "schema_version": PROMOTE, "source_fingerprint": position["source_fingerprint"]}
        tour.review("create-edition", "no-draft", data={**binding, "expected_draft_digest": "0"*64}, expected=409)

        incomplete = deepcopy(preset)
        del incomplete["point_table"]["qualification_final"]
        apply(tour, review(tour, "draft-incomplete", incomplete))
        view = tour.save()
        wrong = draft_view(tour)["promotion"]
        incomplete_id = view["saved_head_revision_id"]
        assert wrong["state"] == "draft_needs_correction"
        assert not view["state"]["editions"] and not view["state"]["transitions"]
        tour.review("create-edition", "incomplete-draft", data={**binding, "expected_draft_digest": wrong["draft_digest"]}, expected=409)
        tour.review("create-edition", "bypass-draft", data={
            "schema_version": position["adoption_schema"], "edition_id": edition,
            "player_ids": published_professionals(tour.view())[:position["entry_count"]],
        }, expected=409)
        apply(tour, review(tour, "draft-complete", preset))
        assert draft_view(tour)["promotion"]["state"] == "save_draft_before_review"
        tour.review("create-edition", "unsaved-draft", data={**binding, "expected_draft_digest": wrong["draft_digest"]}, expected=409)
        view = tour.save()
        complete_id = view["saved_head_revision_id"]
        offer = draft_view(tour)["promotion"]
        assert offer["state"] == "ready_to_schedule"
        intent = {**binding, "expected_draft_digest": offer["draft_digest"]}
        tour.review("create-edition", "wrong-package", data={**intent, "source_fingerprint": "1"*64}, expected=409)
        promotion = tour.review("create-edition", "schedule-reviewed-draft", data=intent)
        assert not tour.view()["state"]["editions"]  # Preview is non-mutating.
        promoted = tour.execute(promotion)
        assert not promoted["draw_created"] and not promoted["entries_open"]
        pending = draft_view(tour)
        assert pending["promotion"]["state"] == "schedule_pending_save"
        assert pending["working"][0]["archived_review"] and "archived_review" not in pending["saved"][0]
        scheduled = tour.save()
        scheduled_id = scheduled["saved_head_revision_id"]
        assert header(career, scheduled_id)["checkpoint_fingerprint"] == root["checkpoint_fingerprint"]
        authority, = scheduled["state"]["editions"]
        assert authority["draft_promotion"]["draft_digest"] == intent["expected_draft_digest"]
        assert authority["created_saved_head"] == complete_id
        assert not authority["draw"] and not authority["submissions"]
        assert not scheduled["state"]["transitions"]

    with career.serve() as tour:
        assert draft_view(tour)["promotion"]["state"] == "scheduled"
        assert tour.view()["draft_promotion"] == {"edition_id": edition, "state": "scheduled"}
        assert tour.view()["saved_head_revision_id"] == scheduled_id
        tour.review("draw", "draw-hidden", edition_id=edition, expected=409)
        review(tour, "rewrite-promoted-draft", {**preset, "seed": 1}, expected=409)
        tour.step("transition", "advance-to-w2")
        w2 = tour.save()
        assert edition not in w2["state"]["transitions"][-1]["public_event"]["announced_edition_ids"]
        tour.step("transition", "advance-to-w3")
        w3 = tour.save()
        assert edition in w3["state"]["transitions"][-1]["public_event"]["announced_edition_ids"]
        assert draft_view(tour)["promotion"]["state"] == "announced"
        entrants = published_professionals(w3)[:offer["entry_count"]]
        assert len(entrants) == offer["entry_count"]
        adoption = {"schema_version": offer["adoption_schema"], "edition_id": edition, "player_ids": entrants}
        tour.review("create-edition", "entry-too-early", data=adoption, expected=409)
        tour.step("transition", "advance-to-w4")
        assert tour.save()["state"]["week"]["week"] == 4
        assert draft_view(tour)["promotion"]["state"] == "ready_for_entry"
        assert tour.view()["draft_promotion"] == {"edition_id": edition, "state": "ready_for_entry"}
        tour.review("draw", "draw-generic-lane", edition_id=edition, expected=409)
        tour.step("create-edition", "bind-existing-field", data=adoption)
        entry = tour.save()
        authority, = entry["state"]["editions"]
        assert authority["canonical_binding"]["source_event"]["event_id"] == edition
        assert authority["draft_promotion"]["command_id"] == "schedule-reviewed-draft"
        assert draft_view(tour)["promotion"]["state"] == "entered"
        counts = (*case.rounds[0], *case.rounds[1])
        for slot, expected in enumerate(counts, 1):
            evidence = tour.step("next-slot", f"promoted-slot-{slot}")
            assert len(evidence["match_ids"]) == expected
            tour.save()
        tour.step("confirm-result", "confirm-promoted-result", edition_id=edition)
        tour.save()
        tour.step("transition", "publish-promoted-points")
        final = tour.save()
        assert len(final["edition_evidence"][edition]["matches"]) == sum(map(sum, case.rounds))
        assert any(row["qualification_points"] > 0 for row in final["edition_evidence"][edition]["results"])
        assert any(row["main_points"] > 0 for row in final["edition_evidence"][edition]["results"])
        if case.main == 13:
            rows = final["edition_evidence"][edition]["matches"]
            qualified = {r["winner_player_id"] for r in rows if r["slot"] == 2}
            played_main = {r[key] for r in rows if r["slot"] > 2
                           for key in ("player_a_id", "player_b_id")}
            assert len(qualified) == 4 and len(played_main) == 13 and qualified <= played_main

    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == final["saved_head_revision_id"]
        reopened = draft_view(tour)
        assert reopened["promotion"]["state"] == "entered"
        assert reopened["saved"][0]["archived_review"] and not reopened["saved"][0]["findings"]
    assert career.audit()["steps"] == 9 + sum(map(len, case.rounds))
    # The previous file-backed incomplete and complete roots are not replaced.
    assert header(career, incomplete_id)["components"]["native_edition_drafts"] != header(
        career, complete_id,
    )["components"]["native_edition_drafts"]
    if case.main == 8:
        # Restore an incomplete pre-announcement ancestor on an independent
        # pointer; the completed/announced parent stays exactly as played.
        pointer = "phase10f-promotion-restore"
        career.fork(branch=pointer, revision="fork-promoted-candidate")
        with career.serve(branch=pointer) as alternative:
            alternative.restore(incomplete_id)
            historical = draft_view(alternative)
            assert historical["promotion"]["state"] == "draft_needs_correction"
            assert "archived_review" not in historical["saved"][0]
            assert not alternative.view()["state"]["editions"]
        assert career.audit(branch=pointer)["steps"] == 13
        with career.serve() as original:
            assert original.view()["saved_head_revision_id"] == final["saved_head_revision_id"]
            assert original.view()["edition_evidence"][edition] == final["edition_evidence"][edition]
