"""Actual W58 FAX v0.3 automatic decisions and signed Main-close witness."""
import json

import pytest

from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.run_packages import canonical_hash
from beta_engine.experiment_gen2 import native_fax_v03_reference as source
from beta_engine.experiment_gen2 import native_fax_v03_first_entry as first
from beta_engine.experiment_gen2 import native_fax_v03_second_entry as second
from tests.api.test_gen2_native_fax_v03_publication import document
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer

FIRST_EVENTS = {"FAX-V03-B01", "FAX-V03-B02", "FAX-V03-G01", "FAX-V03-S01"}
NEW_EVENTS = {"FAX-V03-B03", "FAX-V03-S02"}


def _apps(info):
    return {(r["player_id"], r["edition_id"]): r for r in info["portfolio_result"]["applications"]}


def _submissions(info):
    batch = info["submission_batch"]
    return {(r["player_id"], r["event_id"]): r for r in batch["submissions"]} if batch else {}


@pytest.mark.smoke
def test_actual_second_main_closes_preserve_original_submissions_and_exact_ranking(tmp_path):
    base = document()
    ref = source.NativeFaxV03Reference(base)
    kwargs = dict(design=base.entities[0].payload["design"], clock=ref.announcement.calendar,
                  target_season_index=1, publication_enabled=True, entry_enabled=True,
                  automatic_entry_enabled=True)
    old = source.build_document(**kwargs)
    doc = source.build_document(**kwargs, second_entry_enabled=True)
    assert doc.source_version == 5 and doc.source_fingerprint != old.source_fingerprint
    assert source.validate_document(doc, ref.announcement.calendar).second_entry_enabled
    assert not source.validate_document(old, ref.announcement.calendar).second_entry_enabled
    with pytest.raises(ValueError):
        source.build_document(**{**kwargs, "automatic_entry_enabled": False}, second_entry_enabled=True)
    path, db = tmp_path / "source.json", tmp_path / "second-main.sqlite"
    path.write_text(doc.model_dump_json(), encoding="utf-8")
    args = ("create", db, "--name", "FAX v03 second Main", "--world", "official_fax_world",
            "--players", "24", "--seed", "802", "--year", "1999",
            "--weeks", "61", "--offset", "37", "--seasons", "2", "--edition-package", path)
    creation = run_cli(*args)
    opening = run_cli(*args, "--confirm", creation["preview_fingerprint"])
    path.unlink()
    career = NativeCareer(db, opening)
    data = {"schema_version": second.SCHEMA}
    with career.serve() as tour:
        for week in range(2, 58):
            tour.step("transition", f"second-main-w{week}")
            w57 = tour.save()
            assert w57["fax_reference_second_main"] is None
        assert second.FIRST_SLOT_BLOCKER in w57["transition_blockers"]
        assert second.FIRST_SLOT_BLOCKER in str(tour.review("transition", "skip-first-main", expected=409))
        tour.review("resolve-live-entry", second.COMMAND_ID, data=data, expected=409)
        first_result = tour.step("resolve-live-entry", first.COMMAND_ID, data={"schema_version": first.AUTO_SCHEMA})["entry"]
        tour.review("transition", "unsaved-first-main", expected=409)
        w57 = tour.save()
        assert w57["fax_reference_first_main"] == first_result
        assert second.FIRST_SLOT_BLOCKER not in w57["transition_blockers"]
        tour.step("transition", "second-main-w58")
        draft = tour.view()
        assert draft["fax_reference_first_main"] == first_result
        assert draft["fax_reference_second_main"] is None
        assert draft["fax_reference_catalog"] == w57["fax_reference_catalog"]
        tour.review("resolve-live-entry", second.COMMAND_ID, data=data, expected=409)
        w58 = tour.save()
        assert w58["fax_reference_first_main"] == first_result
        assert w58["state"]["week"]["week"] == 58
        assert w58["state"]["week"]["season_index"] == 0
        assert w58["fax_reference_second_main"] is None
        assert {r["event_id"] for r in w58["fax_reference_catalog"]["editions"]
                if r["planned_entry_window"] == "main"} == FIRST_EVENTS | NEW_EVENTS
        tour.review("resolve-live-entry", first.COMMAND_ID, data={"schema_version": first.AUTO_SCHEMA}, expected=409)
        tour.review("resolve-live-entry", second.COMMAND_ID, data={**data, "applications": []}, expected=409)
        reviewed = tour.review("resolve-live-entry", second.COMMAND_ID, data=data)
        assert tour.review("resolve-live-entry", second.COMMAND_ID, data=data) == reviewed
        result = tour.execute(reviewed)["entry"]
        assert result["previous_entry_fingerprint"] == canonical_hash(first_result)
        assert set(result["open_event_ids"]) == FIRST_EVENTS | NEW_EVENTS
        before, after = _apps(first_result), _apps(result)
        first_sub, second_sub = _submissions(first_result), _submissions(result)
        assert set(before) == set(first_sub)
        assert not set(first_sub) & set(second_sub)
        retained = {k for k in before if after[k]["status"] == "provisional"}
        withdrawn = {k for k in before if after[k]["status"] == "withdrawn"}
        assert retained and withdrawn and second_sub
        for key in before:
            assert after[key]["application_id"] == before[key]["application_id"]
            assert after[key]["origin_position"] == before[key]["origin_position"] == [56, 1]
        assert all(after[k]["origin_position"] == [57, 1] for k in second_sub)
        assert all(after[k]["status"] == "provisional" for k in second_sub)
        assert any(k[1] in NEW_EVENTS for k in second_sub)
        ranking = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(w58["state"]["rankings"][-1]))
        assert (ranking.week.season_index, ranking.week.week) == (0, 58)
        assert result["rankings"] == {eid: ranking.fingerprint for eid in FIRST_EVENTS}
        assert set(result["main_closes"]) == FIRST_EVENTS
        submissions = {**first_sub, **second_sub}
        for eid, close in result["main_closes"].items():
            assert close["ranking_snapshot_fingerprint"] == ranking.fingerprint
            assert close["ranking_completed_week"]["week"] == 57
            assert close["ranking_publication_week"]["week"] == 58
            assert close["main_application_ids"] == sorted(
                submissions[k]["application_id"] for k, row in after.items()
                if k[1] == eid and row["status"] == "provisional"
            )
        assert tour.view()["fax_reference_second_main"] is None
        assert not tour.view()["saved"]
    # Actual draft recovery, Save, cold restart and full independent replay.
    with career.serve() as tour:
        assert tour.view()["fax_reference_first_main"] == first_result
        assert tour.view()["fax_reference_second_main"] is None
        saved = tour.save()
        assert saved["fax_reference_second_main"] == result
        assert saved["state"]["editions"] == []
    with career.serve() as tour:
        view = tour.view()
        assert view["fax_reference_first_main"] == first_result
        assert view["fax_reference_second_main"] == result
        assert view["saved_head_revision_id"] == saved["saved_head_revision_id"]
        tour.review("resolve-live-entry", second.COMMAND_ID, data=data, expected=409)
        tour.review("transition", "cannot-advance", expected=409)
        tour.review("next-slot", "no-draw", expected=409)
    assert career.audit()["started_at"] == career.root
