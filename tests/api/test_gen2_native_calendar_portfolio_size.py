"""Scale owned calendar admissions independently of the sporting package."""
from copy import deepcopy

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_entry_portfolio import reviewed_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


def dated_portfolio(clock, count):
    raw = reviewed_package(clock).model_dump(mode="json")
    template = raw["entities"][0]
    rows = []

    def at(week):
        return {"calendar": clock.to_metadata(), "season_index": 0, "week": week}

    for index in range(count):
        row = deepcopy(template)
        edition_id = f"synthetic-calendar-{index:03}"
        row["source_entity_id"] = edition_id
        main_open = 3 if index < 6 else 4 + (index - 6) % 17
        row["payload"].update(edition_id=edition_id, name=f"Generated Calendar Edition {index:03}",
                              entry_timing={"main_open": at(main_open)}, draw_week=at(main_open + 4),
                              week=at(main_open + 6))
        row["payload"]["tuning"].update(
            baseline_bias=2, main_quality_target=0.0, qualification_quality_target=0.0,
        )
        rows.append(row)
    return CanonicalPackageDocument.model_validate({**raw, "entities": rows})


def create_owned_career(tmp_path, count):
    scenario = NativeScenario(population=24)
    clock = RunCalendar.from_metadata(scenario.calendar)
    document = dated_portfolio(clock, count)
    source, db = tmp_path / "source.json", tmp_path / "calendar.sqlite"
    source.write_text(document.model_dump_json(), encoding="utf-8")
    args = ("create", db, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", "24", "--seed", "802",
            "--year", "2030", "--weeks", "52", "--offset", "1", "--seasons", "2")
    preview = run_cli(*args)
    assert preview["preview_only"] and not db.exists()
    career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    source.unlink()
    return career, [e.source_entity_id for e in document.entities]


@pytest.mark.pr_critical
def test_actual_owned_76_edition_portfolio_publication_and_due_entry(tmp_path):
    career, ids = create_owned_career(tmp_path, 76)
    with career.serve() as tour:
        assert tour.view()["entry_portfolio"]["edition_lists"] == []
        finish_due(tour, 1)
        tour.step("transition", "announce-all")
        announced = tour.save()
        assert announced["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == ids
        assert [row["edition_id"] for row in announced["entry_portfolio"]["edition_lists"]] == ids
        assert all(not row["applications"] for row in announced["entry_portfolio"]["edition_lists"])
        tour.step("transition", "open-first-entry")
        tour.save()
        due = finish_due(tour, 3)
        assert [r["ordinal"] for r in due] == [1, 2]
        active_ids = set(ids[:6])
        for receipt in due:
            decisions = receipt["resolution"]["slot"]["decisions"]
            assert {row["event_id"] for row in decisions} <= active_ids
            assert decisions
            assert {row["edition_id"] for row in receipt["portfolio_result"]["applications"]} <= active_ids
        saved = tour.view()
        lists = saved["entry_portfolio"]["edition_lists"]
        assert [row["edition_id"] for row in lists] == ids
        assert {row["edition_id"] for row in lists if row["applications"]} == active_ids
        assert all(not row["applications"] for row in lists[6:])
    with career.serve() as tour:
        cold = tour.view()
        assert cold["entry_portfolio"] == saved["entry_portfolio"]
        assert cold["saved_head_revision_id"] == saved["saved_head_revision_id"]
    audit = career.audit()
    assert audit["anchor"] == "not-used" and audit["steps"] == 5
    assert audit["head"] == saved["saved_head_revision_id"]


def test_actual_single_owned_edition_uses_same_portfolio_pipeline(tmp_path):
    career, (edition_id,) = create_owned_career(tmp_path, 1)
    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week+1}")
            tour.save()
        for slot in range(1, 5):
            assert tour.view()["next_slot"]["number"] == slot
            tour.step("next-slot", f"play-{slot}")
            tour.save()
        tour.step("confirm-result", "confirm-single", edition_id=edition_id)
        tour.save()
        tour.step("transition", "publish-single")
        saved = tour.save()
        evidence = saved["edition_evidence"][edition_id]
        assert len(evidence["matches"]) == 6 and all(item["rally_count"] for item in evidence["matches"])
        assert len(evidence["results"]) == 7
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == saved["saved_head_revision_id"]
    assert career.audit()["head"] == saved["saved_head_revision_id"]
