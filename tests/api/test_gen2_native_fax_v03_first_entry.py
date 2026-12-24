"""Actual first Main slot on an owned native FAX v0.3 v3 source."""
import json

import pytest

from beta_engine.experiment_gen2 import native_fax_v03_reference as source
from beta_engine.experiment_gen2.native_fax_v03_first_entry import COMMAND_ID, SCHEMA
from tests.api.test_gen2_native_fax_v03_publication import document
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer
from tests.support.gen2_native_qmain import published_professionals


@pytest.mark.smoke
def test_actual_first_main_slot_is_canonical_saved_and_replayed(tmp_path):
    old = document()
    ref = source.validate_document(old, source.NativeFaxV03Reference(old).announcement.calendar)
    doc = source.build_document(
        design=old.entities[0].payload["design"], clock=ref.announcement.calendar,
        target_season_index=1, publication_enabled=True, entry_enabled=True,
    )
    assert doc.source_version == 3 and doc.source_fingerprint != old.source_fingerprint
    assert source.validate_document(doc, ref.announcement.calendar).entry_enabled
    assert not ref.entry_enabled
    path, db = tmp_path / "source.json", tmp_path / "first-main.sqlite"
    path.write_text(doc.model_dump_json(), encoding="utf-8")
    args = (
        "create", db, "--name", "FAX v03 first Main", "--world", "official_fax_world",
        "--players", "24", "--seed", "802", "--year", "1999",
        "--weeks", "61", "--offset", "37", "--seasons", "2", "--edition-package", path,
    )
    creation = run_cli(*args)
    opening = run_cli(*args, "--confirm", creation["preview_fingerprint"])
    path.unlink()
    career = NativeCareer(db, opening)
    data = {"schema_version": SCHEMA, "applications": []}
    with career.serve() as tour:
        for week in range(2, 56):
            tour.step("transition", f"first-main-w{week}")
            tour.save()
        tour.step("transition", "first-main-publish-w56")
        assert tour.view()["fax_reference_publication"] is None
        tour.review("transition", "unpublished-w57", expected=409)
        published = tour.save()
        assert len(published["fax_reference_publication"]["edition_ids"]) == 76
        tour.review("resolve-live-entry", COMMAND_ID, data=data, expected=409)
        tour.step("transition", "first-main-open-w57")
        draft = tour.view()
        assert draft["fax_reference_first_main"] is None
        assert draft["fax_reference_catalog"] == published["fax_reference_catalog"]
        tour.review("resolve-live-entry", COMMAND_ID, data=data, expected=409)
        live = tour.save()
        assert live["state"]["week"]["week"] == 57
        open_ids = sorted(row["event_id"] for row in live["fax_reference_catalog"]["editions"]
                          if row["planned_entry_window"] == "main")
        assert open_ids == ["FAX-V03-B01", "FAX-V03-B02", "FAX-V03-G01", "FAX-V03-S01"]
        assert live["fax_reference_publication"] == published["fax_reference_publication"]
        assert live["fax_reference_first_main"] is None
        assert live["state"]["editions"] == []
        player = published_professionals(live)[0]
        data["applications"] = [
            {"player_id": player, "event_id": open_ids[0], "priority": 2},
            {"player_id": player, "event_id": open_ids[1], "priority": 1},
        ]
        for invalid in (
            [*data["applications"], data["applications"][-1]],
            [{"player_id": player, "event_id": "foreign", "priority": 1}],
            [{"player_id": "unknown", "event_id": open_ids[0], "priority": 1}],
            [{"player_id": player, "event_id": "FAX-V03-B03", "priority": 1}],
        ):
            tour.review("resolve-live-entry", COMMAND_ID,
                        data={**data, "applications": invalid}, expected=409)
        reviewed = tour.review("resolve-live-entry", COMMAND_ID, data=data)
        result = tour.execute(reviewed)
        entry = result["entry"]
        assert entry["open_event_ids"] == open_ids
        assert entry["input_mode"] == "reviewed_explicit_intents"
        submissions = entry["submission_batch"]["submissions"]
        assert len(submissions) == 2
        assert {row["event_id"] for row in submissions} == set(open_ids[:2])
        assert all(row["player_id"] == player and row["entry_window"] == "main" for row in submissions)
        assert all(row["submission_week"]["week"] == 57 and row["decision_slot_ordinal"] == 1
                   for row in submissions)
        portfolio = entry["portfolio_result"]["applications"]
        assert [row["priority"] for row in portfolio] == [2, 1]
        assert all(row["status"] == "provisional" for row in portfolio)
        draft = tour.view()
        assert draft["fax_reference_first_main"] is None and not draft["saved"]
        assert draft["saved_head_revision_id"] == live["saved_head_revision_id"]
        tour.review("transition", "cannot-advance-after-entry", expected=409)
    with career.serve() as tour:
        assert tour.view()["fax_reference_first_main"] is None
        saved = tour.save()
        assert saved["fax_reference_first_main"] == entry
        assert saved["state"]["editions"] == []
    with career.serve() as tour:
        assert tour.view()["fax_reference_first_main"] == entry
        assert tour.view()["saved_head_revision_id"] == saved["saved_head_revision_id"]
        tour.review("resolve-live-entry", COMMAND_ID, data=data, expected=409)
        tour.review("transition", "cannot-advance", expected=409)
        tour.review("next-slot", "cannot-play", expected=409)
    assert career.audit()["started_at"] == career.root
