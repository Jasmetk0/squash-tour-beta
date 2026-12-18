"""An interrupted Save must not publish or repeat a played native Q slot."""

from contextlib import closing

import pytest

from tests.api.test_gen2_admin_restore import _rows
from tests.api.test_gen2_archived_match_batch import _cold
from tests.api.test_gen2_native_qmain_cross_week import (
    CROSS_ADOPTION,
    CrossWeekCompositionCase,
)
from tests.support.gen2_native_qmain import published_professionals


@pytest.mark.smoke
def test_native_qmain_slot_save_crash_recovers_played_matches_exactly_once(tmp_path):
    case = CrossWeekCompositionCase(
        "synthetic-w52-q-save-recovery", main=4, qualification=4, qualifier_spots=1, main_seed_count=1,
    )
    career = case.create(tmp_path, confirm_changed_source=True)
    edition = case.edition_id

    with career.serve() as tour:
        tour.step("transition", "before-adoption")
        entrants = published_professionals(tour.save())[:case.entrants]
        assert len(entrants) == len(set(entrants)) == case.entrants
        tour.step("create-edition", "adopt-plan", data={
            "schema_version": CROSS_ADOPTION, "edition_id": edition, "player_ids": entrants,
        })
        tour.save()
        tour.step("transition", "announce-w3")
        tour.save()
        tour.step("transition", "open-qualification-w4")
        opening = tour.save()

    with closing(career.sqlite()) as db:
        revision_count, = db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone()
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)

    with career.serve(crash_at="save_before_commit") as tour:
        # A clean restart resets the per-process draft counter, not the Saved view.
        assert tour.view() == {**opening, "draft_version": 0}
        assert opening["state"]["week"]["week"] == 4 and opening["saved"]
        due = opening["next_slot"]
        assert due["number"] == 1 and not due["conflicts"]
        assert {row["edition_id"] for row in due["matches"]} == {edition}
        scheduled_ids = {row["match_id"] for row in due["matches"]}
        assert len(scheduled_ids) == len(due["matches"]) == 2
        reviewed = tour.review("next-slot", "play-w4-q1")
        receipt = tour.execute(reviewed)
        assert receipt["slot"] == 1
        assert set(receipt["match_ids"]) == scheduled_ids and len(receipt["match_ids"]) == 2

        pending = tour.view()
        before = opening["saved_head_revision_id"]
        assert not pending["saved"] and pending["saved_head_revision_id"] == before
        assert pending["next_slot"]["number"] == 2 and not pending["next_slot"]["conflicts"]
        next_match, = pending["next_slot"]["matches"]
        assert next_match["edition_id"] == edition and next_match["match_id"] not in scheduled_ids
        assert pending["draft_version"] == 1
        with closing(career.sqlite()) as db:
            assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (1,)
        journaled = _rows(career.database)
        tour.crash_during_save(pending)

    # The killed process reached the pre-COMMIT failpoint. Only the earlier
    # Execute is durable; no partial Saved child or index writes may survive.
    assert _rows(career.database) == journaled
    with career.serve() as tour:
        recovered = {**pending, "draft_recovery": {
            "schema_version": "gen2_admin_draft_recovery.v1",
            "status": "verified_working_draft",
            "entries": 1,
            "saved_head_revision_id": before,
        }}
        assert tour.view() == recovered
        assert tour.execute(reviewed) == receipt
        assert tour.view() == recovered
        assert _rows(career.database) == journaled
        saved = tour.save()
        assert saved["edition_evidence"] == pending["edition_evidence"]
        assert saved["next_slot"] == pending["next_slot"]
        assert saved["tour_fingerprint"] == pending["tour_fingerprint"]
        assert saved["checkpoint_fingerprint"] == pending["checkpoint_fingerprint"]

    with closing(career.sqlite()) as db:
        assert db.execute("SELECT COUNT(*) FROM l5_revisions").fetchone() == (revision_count + 1,)
        assert db.execute("SELECT COUNT(*) FROM l5_drafts").fetchone() == (0,)

    # This is the interrupted qualification slot only: Q2 and Main are not
    # played here. Independent replay checks the signed effects up to this Save.
    audit = career.audit()
    assert audit["head"] == saved["saved_head_revision_id"] and audit["steps"] == 5
    # Active Edition summaries need not include a partial qualification. Read
    # the two full signed match records from the exact new Saved revision.
    match_proof = _cold(career, career.source, audit["head"], sorted(scheduled_ids), "batch")
    assert len(set(match_proof["full_record_sha256"])) == 2
