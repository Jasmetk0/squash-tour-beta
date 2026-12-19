"""Real native FAX v0.3 preseason publication (no fabricated past weeks)."""
import json
from pathlib import Path
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2 import native_fax_v03_reference as source
from beta_engine.experiment_gen2.native_fax_v03_publication import NOTICE_KEY, notice, publication_read, signed_publication
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt, CalendarTourTransition
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer

DESIGN = Path(__file__).resolve().parents[1] / "support/fax_reference_season_v03.json"


def document():
    return source.build_document(
        design=json.loads(DESIGN.read_text(encoding="utf-8")),
        clock=RunCalendar.fax_default(start_year=1999, season_count=2),
        target_season_index=1,
        publication_enabled=True,
    )


@pytest.mark.pr_critical
def test_publication_requires_exact_versioned_opt_in_and_real_first_preceding_season():
    doc = document()
    clock = RunCalendar.fax_default(start_year=1999, season_count=2)
    ref = source.validate_document(doc, clock)
    assert ref.publication_enabled
    assert (ref.announcement.season_index, ref.announcement.week) == (0, 56)
    old = source.build_document(
        design=doc.entities[0].payload["design"], clock=clock, target_season_index=1,
    )
    assert old.source_fingerprint != doc.source_fingerprint
    assert not source.validate_document(old, clock).publication_enabled
    assert doc.source_version == 2 and old.source_version == 1
    assert len(notice(ref)["edition_ids"]) == 76
    with pytest.raises(ValueError):
        source.validate_document(doc.model_copy(update={"source_version": 1}), clock)
    with pytest.raises(ValueError, match="first real preceding"):
        source.build_document(
            design=doc.entities[0].payload["design"],
            clock=RunCalendar.fax_default(start_year=1999, season_count=3),
            target_season_index=2, publication_enabled=True,
        )


@pytest.mark.smoke
def test_actual_native_55_transitions_publish_all_76_only_on_save_and_replay(tmp_path):
    doc = document()
    ref = source.NativeFaxV03Reference(doc)
    expected = notice(ref)
    path, db = tmp_path / "source.json", tmp_path / "preseason.sqlite"
    path.write_text(doc.model_dump_json(), encoding="utf-8")
    args = (
        "create", db, "--name", "FAX v03 preseason", "--world", "official_fax_world",
        "--players", "8", "--seed", "802", "--year", "1999",
        "--weeks", "61", "--offset", "37", "--seasons", "2", "--edition-package", path,
    )
    preview = run_cli(*args)
    assert preview["preview_only"] and not db.exists()
    opening = run_cli(*args, "--confirm", preview["preview_fingerprint"])
    path.unlink()
    career = NativeCareer(db, opening)
    with career.serve() as tour:
        before = tour.view()
        assert before["fax_reference_publication"] is None and before["fax_reference_catalog"] is None
        assert source.BLOCKER not in before["transition_blockers"]
        for action in ("next-slot", "create-edition", "season-transition", "resolve-live-entry"):
            assert source.BLOCKER in str(tour.review(action, "blocked-" + action, expected=409))
        assert source.BLOCKER in str(tour.review("transition", "forged-data", data={"edition_ids": ["foreign"]}, expected=409))
        # Advance all real weeks, using the existing native Lifecycle/Health,
        # official ranking, Preview/Execute and Save path for every week.
        for week in range(2, 56):
            tour.step("transition", f"preseason-w{week}")
            saved = tour.save()
            assert saved["state"]["week"]["week"] == week
            assert saved["fax_reference_publication"] is None and saved["fax_reference_catalog"] is None
            event = saved["state"]["transitions"][-1]["public_event"]
            assert event["announced_edition_ids"] == [] and NOTICE_KEY not in event
        prior = saved
        reviewed = tour.review("transition", "publish-reference-w56")
        execution = tour.execute(reviewed)
        assert execution["impact"][NOTICE_KEY] == expected
        draft = tour.view()
        assert not draft["saved"] and draft["state"]["week"]["week"] == 56
        assert draft["saved_head_revision_id"] == prior["saved_head_revision_id"]
        assert draft["fax_reference_publication"] is None and draft["fax_reference_catalog"] is None
        event = draft["state"]["transitions"][-1]["public_event"]
        assert event[NOTICE_KEY] == expected
        assert event["announced_edition_ids"] == expected["edition_ids"]
        assert len(set(event["announced_edition_ids"])) == 76
        assert source.BLOCKER in str(tour.review("transition", "cannot-open-entry", expected=409))
        assert draft["state"]["editions"] == []
    # The pending publication is recovered from the real journal, but is
    # still not an official public notice until explicit manual Save.
    with career.serve() as tour:
        recovered = tour.view()
        assert recovered["state"]["week"]["week"] == 56
        assert recovered["fax_reference_publication"] is None and recovered["fax_reference_catalog"] is None
        assert recovered["saved_head_revision_id"] == prior["saved_head_revision_id"]
        signed = tour.save()
        assert signed["fax_reference_publication"] == expected
        catalog = signed["fax_reference_catalog"]
        assert catalog["source_fingerprint"] == expected["source_fingerprint"]
        assert [row["event_id"] for row in catalog["editions"]] == expected["edition_ids"]
        assert all(not row["entry_execution_ready"] for row in catalog["editions"])
        assert all(row["planned_entry_window"] == "not_open" for row in catalog["editions"][:-1])
        first = catalog["editions"][0]
        assert first["main_open"] == {"season_index": 0, "week": 57}
        assert first["first_play"] == {"season_index": 1, "week": 3}
        assert first["main_entrants"] == 32 and first["qualification_entrants"] == 24
        finals = catalog["editions"][-1]
        assert (finals["group_count"], finals["players_per_group"], finals["advance_per_group"]) == (2, 4, 2)
        assert finals["planned_entry_window"] == "race_only"
        assert signed["state"]["editions"] == []
        assert signed["state"]["transitions"][-1]["public_event"][NOTICE_KEY] == expected
        assert source.BLOCKER in signed["transition_blockers"]
    with career.serve() as tour:
        reopened = tour.view()
        assert reopened["saved_head_revision_id"] == signed["saved_head_revision_id"]
        assert reopened["fax_reference_publication"] == expected
        assert reopened["fax_reference_catalog"] == catalog
        assert reopened["state"]["week"]["week"] == 56
        assert source.BLOCKER in str(tour.review("transition", "cannot-open-after-restart", expected=409))
        assert source.BLOCKER in str(tour.review("next-slot", "cannot-play", expected=409))
        assert source.BLOCKER in str(tour.review("resolve-live-entry", "cannot-submit", expected=409))
    assert career.audit()["started_at"] == career.root

    # Counterexamples are copies of the real Saved witness, never actual
    # authorized writes. Cover exact (not merely superset) publication.
    state = signed["state"]
    parse = lambda model, rows: tuple(model.model_validate_json(json.dumps(row)) for row in rows)
    transitions = parse(CalendarTourTransition, state["transitions"])
    rankings = parse(CalendarOfficialRankingSnapshot, state["rankings"])
    receipts = parse(CalendarTourReceipt, state["receipts"])
    witness = SimpleNamespace(week=ref.announcement, transitions=transitions, rankings=rankings, receipts=receipts)
    assert publication_read(SimpleNamespace(signed=witness), ref) == (expected, catalog)
    latest = transitions[-1]
    ids = expected["edition_ids"]
    for altered_ids in (ids[:-1], [*ids, ids[0]], [*ids, "foreign"]):
        changed = latest.model_copy(update={"public_event": {
            **latest.public_event, "announced_edition_ids": altered_ids,
        }})
        corrupted = SimpleNamespace(**{**vars(witness), "transitions": (*transitions[:-1], changed)})
        with pytest.raises(ValueError):
            signed_publication(SimpleNamespace(signed=corrupted), ref)
