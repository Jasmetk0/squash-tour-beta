"""Actual package-neutral Entry, Draw and play across a native season transition."""
import json

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import CalendarOfficialRankingSnapshot
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_entry_portfolio import PortfolioEdition, reviewed_package
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer, NativeScenario


def preseason_document(clock):
    """Two generated editions on any supported clock, no FAX reference adapter."""
    raw = reviewed_package(clock).model_dump(mode="json")
    width = clock.weeks_per_year

    def at(season, week):
        return {"calendar": clock.to_metadata(), "season_index": season, "week": week}

    for index, row in enumerate(raw["entities"]):
        payload = row["payload"]
        payload.update(
            announcement_week=at(0, width - 3),
            entry_timing={"main_open": at(0, width - 2 + index)},
            draw_week=at(1, 2 + index),
            week=at(1, 4),
        )
        payload["tuning"].update(
            baseline_bias=-0.2, main_quality_target=0.0, qualification_quality_target=0.0,
        )
    return CanonicalPackageDocument.model_validate(raw)


@pytest.mark.parametrize("width,offset", [(52, 1), (61, 37)])
def test_prior_season_entry_uses_absolute_dates_not_season_week_labels(width, offset):
    scenario = NativeScenario(width=width, offset=offset)
    clock = RunCalendar.from_metadata(scenario.calendar)
    doc = preseason_document(clock)
    a, b = [PortfolioEdition.model_validate_json(json.dumps(e.payload)) for e in doc.entities]
    assert a.dates()["qualification_close"].week == width
    assert a.dates()["qualification_close"].season_index == 0
    assert b.dates()["main_close"].week == width
    assert b.dates()["qualification_open"].week == 1
    assert b.dates()["qualification_open"].season_index == 1
    for spec in (a, b):
        assert spec.announcement_week.season_index == 0
        assert spec.week.season_index == spec.draw_week.season_index == 1
        assert spec.source_event().event_level_overrides["native_announcement_week"] == spec.announcement_week.model_dump(mode="json")
        payload = spec.model_dump(mode="json")
        with pytest.raises(ValueError):
            PortfolioEdition.model_validate_json(json.dumps({**payload, "announcement_week": payload["entry_timing"]["main_open"]}))
        with pytest.raises(ValueError):
            PortfolioEdition.model_validate_json(json.dumps({**payload, "draw_week": payload["entry_timing"]["main_open"]}))
        # Draw may occur in the previous season if its true chronological
        # position follows commitment. It may never change the Run clock.
        wrong_clock = {**clock.to_metadata(), "start_year": clock.start_year + 1}
        with pytest.raises(ValueError):
            PortfolioEdition.model_validate_json(json.dumps({**payload, "draw_week": {**payload["draw_week"], "calendar": wrong_clock}}))


@pytest.mark.pr_critical
def test_actual_w61_generic_portfolio_entry_survives_season_transition_and_play(tmp_path, monkeypatch):
    # Every private Entry decision is checked. Reading on demand leaves them out of the receipts.
    monkeypatch.setenv("SQUASH_GEN2_HISTORY_ON_DEMAND", "0")
    scenario = NativeScenario(population=48, width=61, offset=37)
    clock = RunCalendar.from_metadata(scenario.calendar)
    doc = preseason_document(clock)
    source, db = tmp_path / "source.json", tmp_path / "preseason.sqlite"
    source.write_text(doc.model_dump_json(), encoding="utf-8")
    args = ("create", db, "--edition-package", source, "--name", scenario.name,
            "--world", "official_fax_world", "--players", "48", "--seed", str(scenario.seed),
            "--year", str(scenario.year), "--weeks", "61", "--offset", "37", "--seasons", "2")
    preview = run_cli(*args)
    career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    source.unlink()
    a, b = "synthetic-portfolio-a", "synthetic-portfolio-b"
    last = clock.weeks_per_year
    receipts = {}
    with career.serve() as tour:
        for week in range(1, last):
            due = finish_due(tour, week)
            if due:
                receipts[week] = due
            tour.step("transition", f"open-w{week+1}")
            saved = tour.save()
            if week + 1 < last - 3:
                assert saved["entry_portfolio"]["edition_lists"] == []
            elif week + 1 == last - 3:
                assert saved["state"]["transitions"][-1]["public_event"]["announced_edition_ids"] == [a, b]
        assert saved["state"]["week"]["week"] == last
        tour.review("season-transition", "cannot-skip-preseason-entry", expected=409)
        receipts[last] = finish_due(tour, last)
        close = tour.view()
        ranking = CalendarOfficialRankingSnapshot.model_validate_json(json.dumps(close["state"]["rankings"][-1]))
        assert (ranking.week.season_index, ranking.week.week) == (0, last)
        mixed = receipts[last]
        assert [r["ordinal"] for r in mixed] == [1, 2]
        assert all(r["rankings"][b] == ranking.fingerprint for r in mixed)
        assert any(d["event_id"] == a and d["target"] == "QUALIFICATION"
                   for r in mixed for d in r["resolution"]["slot"]["decisions"])
        assert any(d["event_id"] == b and d["target"] == "MAIN"
                   for r in mixed for d in r["resolution"]["slot"]["decisions"])
        before = close["entry_portfolio"]
    with career.serve() as tour:
        assert tour.view()["entry_portfolio"] == before
        tour.step("season-transition", "open-next-season")
        rolled = tour.save()
        assert (rolled["state"]["week"]["season_index"], rolled["state"]["week"]["week"]) == (1, 1)
        assert rolled["entry_portfolio"] == before
        next_entry = finish_due(tour, last + 1)
        assert [r["ordinal"] for r in next_entry] == [1, 2]
        assert all(r["rankings"][b] == ranking.fingerprint for r in next_entry)
        assert all(d["event_id"] == b and d["target"] == "QUALIFICATION"
                   for r in next_entry for d in r["resolution"]["slot"]["decisions"])
        apps = next_entry[-1]["portfolio_result"]["applications"]
        assert any(row["edition_id"] == b and row["origin"] == "main" and row["status"] == "confirmed"
                   and row["origin_position"][0] < last for row in apps)
        assert any(row["edition_id"] == b and row["origin"] == "qualification" and row["status"] == "confirmed"
                   and row["origin_position"][0] == last for row in apps)
        tour.step("transition", "next-season-w2")
        tour.save()
        draw_a, = finish_due(tour, last + 2)
        assert draw_a["edition_id"] == a and draw_a["outcome"] == "drawn"
        assert draw_a["ranking"] == receipts[last-1][-1]["rankings"][a]
        tour.step("transition", "next-season-w3")
        tour.save()
        draw_b, = finish_due(tour, last + 3)
        assert draw_b["edition_id"] == b and draw_b["outcome"] == "drawn"
        assert draw_b["ranking"] == ranking.fingerprint
        tour.step("transition", "next-season-w4")
        tour.save()
        for slot in range(1, 9):
            assert tour.view()["next_slot"]["number"] == slot
            tour.step("next-slot", f"actual-slot-{slot}")
            tour.save()
        for eid in (a, b):
            tour.step("confirm-result", f"confirm-{eid}", edition_id=eid)
            tour.save()
        tour.step("transition", "publish-next-season-w5")
        published = tour.save()
    for eid in (a, b):
        evidence = published["edition_evidence"][eid]
        assert len(evidence["matches"]) == 6 and all(item["rally_count"] for item in evidence["matches"])
        assert len(evidence["results"]) == 7
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == published["saved_head_revision_id"]
        assert tour.view()["entry_portfolio"] == published["entry_portfolio"]
    assert career.audit()["head"] == published["saved_head_revision_id"]
