"""Real Gen II HTTP/SQLite E2E resilience tests for cancelled editions, Finals, and Season Transition."""
from __future__ import annotations

from pathlib import Path
from types import SimpleNamespace

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_creation import _read_edition_document
from beta_engine.experiment_gen2.native_entry_portfolio import PortfolioCommand, key
from beta_engine.experiment_gen2.native_finals_admission import (
    _is_verified_cancelled_draw_receipt,
    _verified_cancelled_editions,
)
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.experiment_gen2.test_native_finals_reservation import later_season_document
from tests.support.gen2_http import run_cli
from tests.support.gen2_native import NativeCareer


def _create_career(tmp_path: Path, doc: CanonicalPackageDocument, label: str, *, players: int = 72) -> NativeCareer:
    source = tmp_path / f"{label}.json"
    db = tmp_path / f"{label}.sqlite"
    source.write_text(doc.model_dump_json(), encoding="utf-8")
    args = (
        "create",
        db,
        "--edition-package",
        source,
        "--name",
        f"Phase3 {label}",
        "--world",
        "official_fax_world",
        "--players",
        str(players),
        "--seed",
        "802",
        "--year",
        "2030",
        "--weeks",
        "52",
        "--offset",
        "1",
        "--seasons",
        "2",
    )
    preview = run_cli(*args)
    career = NativeCareer(db, run_cli(*args, "--confirm", preview["preview_fingerprint"]))
    source.unlink()
    return career


def _force_biases(doc: CanonicalPackageDocument, biases: dict[str, float]) -> CanonicalPackageDocument:
    raw = doc.model_dump(mode="json")
    for entity in raw["entities"]:
        eid = entity["payload"].get("edition_id")
        if eid in biases:
            entity["payload"]["tuning"].update(
                baseline_bias=biases[eid],
                main_quality_target=0.0,
                qualification_quality_target=0.0,
            )
    return CanonicalPackageDocument.model_validate(raw)


def _play_all_open_slots(tour, prefix: str) -> None:
    while tour.view()["next_slot"] is not None:
        slot_num = tour.view()["next_slot"]["number"]
        tour.step("next-slot", f"{prefix}-s{slot_num}")
        tour.save()


def _advance_through_season_to_s1(tour, *, start_week: int) -> dict:
    for week in range(start_week, 52):
        tour.step("transition", f"open-w{week + 1}")
        tour.save()
    tour.step("season-transition", "open-s1-w1")
    return tour.save()


@pytest.mark.pr_critical
def test_all_ordinary_editions_cancelled_still_runs_finals_reaches_s1_and_audits(tmp_path: Path):
    """Even if every ordinary source edition is cancelled, Finals fills from Race and S1 W1 succeeds."""
    clock = RunCalendar(52, 1, 2030, 2)
    doc = _force_biases(
        later_season_document(clock, chronological=True),
        {"synthetic-portfolio-a": -100.0, "synthetic-portfolio-b": -100.0},
    )
    career = _create_career(tmp_path, doc, "all-cancelled-s1")

    with career.serve() as tour:
        cancelled_seen: list[str] = []
        for week in range(1, 10):
            for item in finish_due(tour, week):
                if item.get("stage") == "draw" and item.get("outcome") == "insufficient_applications":
                    cancelled_seen.append(item["edition_id"])
            tour.step("transition", f"open-w{week + 1}")
            tour.save()
        assert sorted(cancelled_seen) == ["synthetic-portfolio-a", "synthetic-portfolio-b"]

        pre_admission_head = tour.view()["saved_head_revision_id"]
        due_adm = tour.view()["pending_auto_entry"]
        assert due_adm["stage"] == "finals-admission"
        adm_res = tour.step("resolve-live-entry", due_adm["command_id"], data=due_adm["data"])
        admission = adm_res["entry"]["admission"]
        assert admission["cancelled_source_event_ids"] == ["synthetic-portfolio-a", "synthetic-portfolio-b"]
        assert admission["cancelled_direct_entry_event_ids"] == ["synthetic-portfolio-a"]
        assert admission["direct_winners"] == []
        assert len(admission["selection"]["participants"]) == 8
        assert all(p["qualification_source"] == "race" for p in admission["selection"]["participants"])
        tour.save()

        due_draw = tour.view()["pending_auto_entry"]
        assert due_draw["stage"] == "finals-draw"
        tour.step("resolve-live-entry", due_draw["command_id"], data=due_draw["data"])
        tour.save()

        _play_all_open_slots(tour, "finals-all-cancel")
        finals_id = tour.view()["state"]["editions"][0]["edition"]["edition_id"]
        tour.step("confirm-result", "confirm-finals", edition_id=finals_id)
        tour.save()

        s1 = _advance_through_season_to_s1(tour, start_week=10)
        assert s1["state"]["week"]["season_index"] == 1
        assert s1["state"]["week"]["week"] == 1
        s1_head = s1["saved_head_revision_id"]

    # Fork from S1 W1 and verify Restore + cold reopen + full L5 audit from root.
    forked = career.fork(branch="timeline-2", revision="fork-s1-all-cancelled")
    assert forked["revision_id"] == "fork-s1-all-cancelled"
    assert career.audit(branch="timeline-2")["head"] == "fork-s1-all-cancelled"

    with career.serve() as reopened:
        assert reopened.view()["saved_head_revision_id"] == s1_head
        reopened.restore(pre_admission_head)
        due_adm2 = reopened.view()["pending_auto_entry"]
        adm_res2 = reopened.step("resolve-live-entry", due_adm2["command_id"], data=due_adm2["data"])
        admission2 = adm_res2["entry"]["admission"]
        assert admission2["cancelled_source_event_ids"] == admission["cancelled_source_event_ids"]
        assert admission2["cancelled_direct_entry_event_ids"] == admission["cancelled_direct_entry_event_ids"]
        assert admission2["direct_winners"] == admission["direct_winners"]
        assert admission2["race"] == admission["race"]
        assert admission2["selection"] == admission["selection"]
        assert admission2["source_saved_head"] != admission["source_saved_head"]
        final_head = reopened.save()["saved_head_revision_id"]
    assert career.audit()["head"] == final_head


def test_direct_entry_cancellation_reallocates_berth_to_race_and_completes_season(tmp_path: Path):
    """When direct-entry championship is cancelled, next eligible Race player takes the berth cleanly."""
    clock = RunCalendar(52, 1, 2030, 2)
    doc = _force_biases(
        later_season_document(clock, chronological=True),
        {"synthetic-portfolio-a": -100.0, "synthetic-portfolio-b": 20.0},
    )
    career = _create_career(tmp_path, doc, "direct-cancel-s1")

    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week + 1}")
            tour.save()
        _play_all_open_slots(tour, "ed-b")
        tour.step("confirm-result", "confirm-ed-b", edition_id="synthetic-portfolio-b")
        tour.save()

        tour.step("transition", "open-w10-cutoff")
        tour.save()
        due_adm = tour.view()["pending_auto_entry"]
        adm = tour.step("resolve-live-entry", due_adm["command_id"], data=due_adm["data"])["entry"]["admission"]
        assert adm["cancelled_source_event_ids"] == ["synthetic-portfolio-a"]
        assert adm["cancelled_direct_entry_event_ids"] == ["synthetic-portfolio-a"]
        assert adm["direct_winners"] == []
        top8_race = [row["player_id"] for row in adm["race"]["rows"][:8]]
        selected = [p["player_id"] for p in adm["selection"]["participants"]]
        assert selected == top8_race
        tour.save()

        due_draw = tour.view()["pending_auto_entry"]
        tour.step("resolve-live-entry", due_draw["command_id"], data=due_draw["data"])
        tour.save()
        _play_all_open_slots(tour, "finals-direct-cancel")
        finals_id = tour.view()["state"]["editions"][0]["edition"]["edition_id"]
        tour.step("confirm-result", "confirm-finals-dc", edition_id=finals_id)
        tour.save()
        s1 = _advance_through_season_to_s1(tour, start_week=10)
        s1_head = s1["saved_head_revision_id"]

    assert career.audit()["head"] == s1_head


def test_tampered_or_missing_cancellation_receipt_fails_closed():
    """Finals cancellation authentication rejects missing, unconfirmed, wrong-owner, or active editions."""
    clock = RunCalendar(52, 1, 2030, 2)
    doc = later_season_document(clock, chronological=True)
    pilot = _read_edition_document(doc.entities, clock, doc.explicit_scope)
    source = pilot.editions[0]
    draw_id = key(source.draw_week.ordinal, "draw", edition_id=source.edition_id)
    valid_data = PortfolioCommand(stage="draw", ordinal=1, edition_id=source.edition_id).model_dump(mode="json")

    def make_receipt(**overrides):
        req = {
            "explicit_confirmation": overrides.get("explicit_confirmation", True),
            "command": {
                "command_id": overrides.get("cmd_id", draw_id),
                "action": overrides.get("action", "resolve-live-entry"),
                "edition_id": overrides.get("cmd_edition_id", None),
                "data": overrides.get("data", valid_data),
            },
        }
        entry = {
            "portfolio": overrides.get("portfolio", pilot.fingerprint),
            "stage": overrides.get("stage", "draw"),
            "week": overrides.get("week", source.draw_week.ordinal),
            "ordinal": overrides.get("ordinal", 1),
            "edition_id": overrides.get("edition_id", source.edition_id),
            "outcome": overrides.get("outcome", "insufficient_applications"),
        }
        return SimpleNamespace(command_id=overrides.get("rec_cmd_id", draw_id), request=req, result={"entry": entry})

    good = make_receipt()
    assert _is_verified_cancelled_draw_receipt(
        good, draw_id=draw_id, source=source, portfolio_fingerprint=pilot.fingerprint
    )
    for bad_kwargs in (
        {"explicit_confirmation": False},
        {"explicit_confirmation": 1},
        {"week": float(source.draw_week.ordinal)},
        {"ordinal": True},
        {"data": {**valid_data, "ordinal": 1.0}},
        {"outcome": "drawn"},
        {"portfolio": "0" * 64},
        {"week": source.draw_week.ordinal + 1},
        {"action": "transition"},
        {"data": {"stage": "draw", "ordinal": 1, "edition_id": source.edition_id}},
    ):
        assert not _is_verified_cancelled_draw_receipt(
            make_receipt(**bad_kwargs),
            draw_id=draw_id,
            source=source,
            portfolio_fingerprint=pilot.fingerprint,
        )

    # Active edition still in state.editions cannot be treated as cancelled even with a draw receipt.
    rt_active = SimpleNamespace(
        iter_history_receipts=lambda ids: [good],
        signed=SimpleNamespace(receipts=()),
        state=SimpleNamespace(editions=(SimpleNamespace(edition=SimpleNamespace(edition_id=source.edition_id)),)),
    )
    with pytest.raises(ValueError, match="Missing Finals source completions"):
        _verified_cancelled_editions(rt_active, pilot, {source.edition_id: source})

    # Missing receipt entirely fails closed.
    rt_missing = SimpleNamespace(
        iter_history_receipts=lambda ids: [],
        signed=SimpleNamespace(receipts=()),
        state=SimpleNamespace(editions=()),
    )
    with pytest.raises(ValueError, match="Missing Finals source completions"):
        _verified_cancelled_editions(rt_missing, pilot, {source.edition_id: source})
