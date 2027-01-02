"""Real Gen II L5 HTTP/SQLite E2E tests for native post-draw withdrawal and repair."""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.run_packages import CanonicalPackageDocument
from beta_engine.experiment_gen2.native_post_draw_repair import (
    SCHEMA as POST_DRAW_SCHEMA,
)
from beta_engine.experiment_gen2.native_post_draw_repair import STAGE as POST_DRAW_STAGE
from tests.api.test_gen2_native_entry_portfolio import finish_due
from tests.experiment_gen2.test_native_finals_reservation import later_season_document
from tests.support.gen2_http import call, run_cli, with_history
from tests.support.gen2_native import NativeCareer
from tests.support.wc_reserve_authority_support import (
    NativeCareerConfig,
    Q16DocumentOptions,
    advance_to_draw_week,
    build_analogous_q16_document,
    create_native_career,
    snapshot_sqlite_state,
)


@dataclass(frozen=True, slots=True)
class _RepairOptions:
    main_window: int = 3
    q_window: int | None = 3
    unavailable: tuple[str, ...] = ()
    repair_seed: int | None = None


def _repair_payload(
    edition_id: str,
    withdrawn_player_id: str,
    opts: _RepairOptions | None = None,
) -> dict[str, Any]:
    cfg = opts or _RepairOptions()
    data: dict[str, Any] = {
        "schema_version": POST_DRAW_SCHEMA,
        "stage": POST_DRAW_STAGE,
        "edition_id": edition_id,
        "withdrawn_player_id": withdrawn_player_id,
        "unavailable_player_ids": list(cfg.unavailable),
        "main_process_window_ordinal": cfg.main_window,
        "reason_category": "injury",
    }
    if cfg.q_window is not None:
        data["qualification_process_window_ordinal"] = cfg.q_window
    if cfg.repair_seed is not None:
        data["repair_draw_seed"] = cfg.repair_seed
    return data


@pytest.mark.pr_critical
def test_repair_week_follows_ordered_closed_and_active_receipts(monkeypatch):
    from types import SimpleNamespace

    from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
    from beta_engine.experiment_gen2 import history_lookup
    from beta_engine.experiment_gen2.ledger import G2IntegrityError
    from beta_engine.experiment_gen2.native_post_draw_repair_verify import (
        RepairVerificationRequest, _collect_repair_receipts,
    )

    def receipt(key, action="resolve-live-entry", **entry):
        return CalendarTourReceipt(
            command_id=key, request={"command": {"action": action}}, result={"entry": entry},
        )

    def repair(key, week, edition="edition"):
        return receipt(key, stage=POST_DRAW_STAGE, edition_id=edition, week=week)

    draw = receipt("draw")
    first = repair("first", 50)
    second = repair("second", 52)
    transition = receipt("next", "transition")
    season = receipt("next-season", "season-transition")
    closed = [draw, first, transition, repair("other", 51, "other")]
    signed = SimpleNamespace(week=SimpleNamespace(ordinal=52), receipts=(season, second))
    seq = SimpleNamespace(element_digests=lambda sink: range(len(closed)))
    runtime = SimpleNamespace(signed=signed, sink=object(), closed={"tour.receipts": seq})
    spec = SimpleNamespace(edition_id="edition", draw_week=SimpleNamespace(ordinal=50))
    request = RepairVerificationRequest(rt=runtime, pilot=None, spec=spec, binding=None, draw_receipt=draw)
    monkeypatch.setattr(history_lookup, "read_all", lambda sink, ids: (closed[i].model_dump_json() for i in ids))
    assert _collect_repair_receipts(request, POST_DRAW_STAGE) == [first, second]
    for wrong in (True, 52.0, 50, 51, 53, None):
        signed.receipts = (season, repair("second", wrong))
        with pytest.raises(G2IntegrityError, match="repair week"):
            _collect_repair_receipts(request, POST_DRAW_STAGE)
    signed.receipts = ()
    with pytest.raises(G2IntegrityError, match="Saved week"):
        _collect_repair_receipts(request, POST_DRAW_STAGE)
    signed.receipts = (season, second)
    closed[:2] = [first, draw]
    with pytest.raises(G2IntegrityError, match="repair week"):
        _collect_repair_receipts(request, POST_DRAW_STAGE)
    closed[:2] = [draw, draw]
    with pytest.raises(G2IntegrityError, match="Duplicate initial Draw"):
        _collect_repair_receipts(request, POST_DRAW_STAGE)


@pytest.mark.pr_critical
def test_saved_repair_requires_exact_command_confirmation_and_revision_summary():
    from types import SimpleNamespace

    from beta_engine.application.calendar_tour_contracts import CalendarTourCommand, CalendarTourCommit
    from beta_engine.domain.tournaments.calendar_tour import CalendarTourReceipt
    from beta_engine.experiment_gen2.native_post_draw_repair_verify import _verify_repair_step_header

    data = _repair_payload("event", "withdrawn")
    command = CalendarTourCommand(
        command_id="repair", action="resolve-live-entry", data=data, expected_saved_head="saved",
        expected_checkpoint_fingerprint="a" * 64, expected_tour_fingerprint="b" * 64,
        operator_label="admin", audit_reason="Review withdrawal",
    )
    confirmation = CalendarTourCommit(
        command=command, expected_preview_fingerprint="c" * 64, explicit_confirmation=True,
    )
    entry = {
        "stage": POST_DRAW_STAGE, "edition_id": "event", "portfolio": "portfolio", "ordinal": 1,
        "withdrawn_player_id": "withdrawn", "reason_category": "injury", "outcome": "repaired",
        "revision_fingerprints": ["revision"],
    }
    payload = {
        "schema_version": POST_DRAW_SCHEMA, "edition_id": "event", "predecessor_draw_fingerprint": "draw",
        "revision_fingerprints": ["revision"], "adopted_source_plan_fingerprint": "plan",
    }
    rec = CalendarTourReceipt(
        command_id="repair", request=confirmation.model_dump(mode="json"),
        result={
            "entry": entry, "post_draw_repair": payload, "command_id": "repair", "action": "resolve-live-entry",
            "manual_save_required": True, "adopted_source_plan_fingerprint": "plan",
        },
    )
    chain = SimpleNamespace(edition_id="event", portfolio_fp="portfolio", schema=POST_DRAW_SCHEMA)
    draw = SimpleNamespace(fingerprint="draw")
    before = rec.model_dump_json()
    for target, key, wrong in (
        (rec.request, "explicit_confirmation", "true"),
        (rec.request, "explicit_confirmation", 1),
        (rec.request, "expected_preview_fingerprint", "invalid"),
        (rec.request["command"], "expected_checkpoint_fingerprint", "invalid"),
        (rec.request["command"], "expected_tour_fingerprint", None),
        (rec.request["command"], "expected_tour_fingerprint", "invalid"),
        (rec.request["command"], "command_id", "another"),
        (rec.result, "command_id", "another"),
        (rec.result, "manual_save_required", 1),
        (rec.result["entry"], "ordinal", True),
        (rec.result["entry"], "ordinal", 2),
        (rec.result["entry"], "withdrawn_player_id", "other"),
        (rec.result["entry"], "reason_category", "illness"),
        (rec.result["entry"], "revision_fingerprints", ["other"]),
        (rec.result, "adopted_source_plan_fingerprint", "other"),
    ):
        original = target[key]
        target[key] = wrong
        with pytest.raises(ValueError, match="Post-draw repair"):
            _verify_repair_step_header(rec, chain, draw, 1)
        target[key] = original

    partial = rec.model_copy(deep=True)
    del partial.request["expected_preview_fingerprint"]
    with pytest.raises(ValueError, match="complete confirmation"):
        _verify_repair_step_header(partial, chain, draw, 1)
    for field in ("expected_checkpoint_fingerprint", "expected_tour_fingerprint", "seed", "edition_id"):
        partial = rec.model_copy(deep=True)
        del partial.request["command"][field]
        with pytest.raises(ValueError, match="complete confirmation"):
            _verify_repair_step_header(partial, chain, draw, 1)

    compatible = rec.model_copy(deep=True)
    compatible.request["command"].update(operator_label=" ", audit_reason=" ")
    _verify_repair_step_header(compatible, chain, draw, 1)

    intent, verified = _verify_repair_step_header(rec, chain, draw, 1)
    assert intent.withdrawn_player_id == "withdrawn"
    assert verified == payload
    assert rec.model_dump_json() == before


@pytest.mark.pr_critical
def test_saved_repair_revision_is_bound_to_the_actual_slot_and_command():
    import json
    from types import SimpleNamespace

    from beta_engine.experiment_gen2.native_post_draw_repair import PortfolioPostDrawRepairCommand
    from beta_engine.experiment_gen2.native_post_draw_repair_verify import _check_revision_command, _complete_repair

    intent = PortfolioPostDrawRepairCommand.model_validate_json(json.dumps(_repair_payload("event", "withdrawn")))
    valid = dict(
        sequence=3, command_id="repair", withdrawn_player_ids=("withdrawn",),
        main_process_window_ordinal=3, qualification_process_window_ordinal=3, repair_draw_seed=None,
    )
    _check_revision_command(SimpleNamespace(**valid), "repair", intent, 3, 0)
    for change in (
        {"sequence": 2}, {"command_id": "other"}, {"withdrawn_player_ids": ("different",)},
        {"main_process_window_ordinal": 2}, {"qualification_process_window_ordinal": 2}, {"repair_draw_seed": 1},
    ):
        with pytest.raises(ValueError, match="withdrawal command"):
            _check_revision_command(SimpleNamespace(**(valid | change)), "repair", intent, 3, 0)
    fill = dict(valid, sequence=4, command_id="repair:ll-fill", withdrawn_player_ids=(),
                qualification_process_window_ordinal=None)
    _check_revision_command(SimpleNamespace(**fill), "repair", intent, 3, 1)
    assert _complete_repair(["lucky_loser_vacancy", "lucky_loser_fill"])
    assert _complete_repair(["frozen_ordinary_fallback"])
    assert not _complete_repair(["lucky_loser_vacancy"])
    assert not _complete_repair(["lucky_loser_fill", "lucky_loser_vacancy"])


def _play_open_slots(tour, prefix: str) -> None:
    while tour.view()["next_slot"] is not None:
        slot_num = tour.view()["next_slot"]["number"]
        tour.step("next-slot", f"{prefix}-s{slot_num}")
        tour.save()


def _play_edition_weeks(tour, *, start_week: int, end_week: int, prefix: str) -> None:
    for week in range(start_week, end_week + 1):
        _play_open_slots(tour, f"{prefix}-w{week}")
        if week < end_week:
            tour.step("transition", f"{prefix}-open-w{week + 1}")
            tour.save()


def _advance_w52_to_play_week(tour) -> None:
    for week in range(1, 9):
        finish_due(tour, week)
        tour.step("transition", f"open-w{week + 1}")
        tour.save()


def _create_w52_finals_career(tmp_path: Path, label: str) -> NativeCareer:
    clock = RunCalendar(52, 1, 2030, 2)
    raw = later_season_document(clock, chronological=True).model_dump(mode="json")
    for entity in raw["entities"]:
        if entity["payload"].get("edition_id") in {"synthetic-portfolio-a", "synthetic-portfolio-b"}:
            entity["payload"]["tuning"].update(
                baseline_bias=25.0,
                main_quality_target=0.0,
                qualification_quality_target=0.0,
            )
    doc = CanonicalPackageDocument.model_validate(raw)
    source = tmp_path / f"{label}.json"
    db = tmp_path / f"{label}.sqlite"
    source.write_text(doc.model_dump_json(), encoding="utf-8")
    args = (
        "create",
        db,
        "--edition-package",
        source,
        "--name",
        f"L5 Repair {label}",
        "--world",
        "official_fax_world",
        "--players",
        "72",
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


def _create_q16_rwc_qbye_career(tmp_path: Path) -> NativeCareer:
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    raw = build_analogous_q16_document(
        clock,
        Q16DocumentOptions(
            main_reserve_order=(21,),
            q_reserve_order=(),
            version="v2",
            max_main_reserves=1,
            max_q_reserves=0,
        ),
    ).model_dump(mode="json")
    raw["entities"][0]["payload"]["tuning"].update(
        baseline_bias=100.0, main_quality_target=0.0, qualification_quality_target=0.0
    )
    doc = CanonicalPackageDocument.model_validate(raw)
    return create_native_career(tmp_path, doc, "l5-rwc-qbye", config=NativeCareerConfig(players=42))


def _published_results(tour, published, edition_id: str):
    """Resolve deferred evidence against the exact position returned by Save."""
    history = with_history(published, lambda query: call("GET", f"{tour.url}/closed-history?{query}", 200))
    return history["edition_evidence"][edition_id]["results"]


def _play_fork_and_audit_repaired(career: NativeCareer, edition_id: str, wc_ids: list[str]) -> None:
    forked = career.fork(branch="timeline-2", revision="fork-repaired-play")
    assert forked["revision_id"] == "fork-repaired-play"
    with career.serve(branch="timeline-2") as fork_tour:
        ed_row = next(e for e in fork_tour.view()["state"]["editions"] if e["edition"]["edition_id"] == edition_id)
        completion_week = ed_row["edition"]["week"]["week"]
        fork_tour.step("transition", "open-play-w9")
        fork_tour.save()
        _play_edition_weeks(fork_tour, start_week=9, end_week=completion_week, prefix="fork-rep")
        fork_tour.step("confirm-result", "confirm-repaired", edition_id=edition_id)
        fork_tour.save()
        fork_tour.step("transition", f"open-w{completion_week + 1}-points")
        published = fork_tour.save()
        result_players = {row["player_id"] for row in _published_results(fork_tour, published, edition_id)}
        assert wc_ids[0] not in result_players and wc_ids[1] not in result_players
        assert len(result_players) == 34
    assert career.audit(branch="timeline-2")["head"] == published["saved_head_revision_id"]


@pytest.mark.pr_critical
def test_l5_post_draw_rwc_q_bye_and_multi_withdrawal_play_fork_restore_audit(tmp_path: Path):
    """Real L5 HTTP/SQLite E2E: 2 withdrawals in 1 window (Q-RWC Q-BYE + WC-release Q-BYE), play, Fork, Restore, audit."""
    career = _create_q16_rwc_qbye_career(tmp_path)

    with career.serve() as tour:
        advance_to_draw_week(tour, draw_week=8)
        due = tour.view()["pending_auto_entry"]
        draw_res = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        assert draw_res["entry"]["outcome"] == "drawn"
        wc_ids = [slot["active_player_id"] for slot in draw_res["initial_wild_card_authority"]["slots"]]
        below_cut = tuple(sorted(draw_res["initial_qualification_wild_card_authority"]["below_cut_player_ids"]))
        edition_id = draw_res["entry"]["edition_id"]
        tour.save()

        opts = _RepairOptions(main_window=3, q_window=3, unavailable=below_cut)
        rep1 = tour.step("resolve-live-entry", "repair-w1-rwc-qbye", data=_repair_payload(edition_id, wc_ids[0], opts))
        assert rep1["entry"]["outcome"] == "repaired"
        assert rep1["entry"]["repair_kinds"] == ["frozen_wild_card_repair"]
        rev1 = rep1["post_draw_repair"]["revisions"][0]
        assert rev1["wild_card_repair_authority"]["schema_version"] == "tournament_post_draw_wild_card_repair.v4"
        assert rev1["qualification_repair_action"] == "frozen_rwc_q_bye"
        assert rev1["successor_draw_input"]["schema_version"] == "tournament_draw_input_authority.q_wc_repair.v1"
        after_first_head = tour.save()["saved_head_revision_id"]

        rep2_data = _repair_payload(edition_id, wc_ids[1], opts)
        rep2 = tour.step("resolve-live-entry", "repair-w1-wc-release-qbye", data=rep2_data)
        assert rep2["entry"]["outcome"] == "repaired"
        assert rep2["entry"]["repair_kinds"] == ["source_bound_pre_q_promotion"]
        rev2 = rep2["post_draw_repair"]["revisions"][0]
        assert len(rev2["successor_draw_input"]["qualification_player_ids"]) == 14
        assert sum(len(b["bye_slot_indexes"]) for b in rev2["successor_draw"]["qualification_sections"]) == 2
        after_second_head = tour.save()["saved_head_revision_id"]

    _play_fork_and_audit_repaired(career, edition_id, wc_ids)

    with career.serve() as reopened:
        assert reopened.view()["saved_head_revision_id"] == after_second_head
        reopened.restore(after_first_head)
        rep2_replay = reopened.step("resolve-live-entry", "repair-w1-wc-release-qbye", data=rep2_data)
        assert rep2_replay["entry"]["revision_fingerprints"] == rep2["entry"]["revision_fingerprints"]
        final_head = reopened.save()["saved_head_revision_id"]
    assert career.audit()["head"] == final_head


def _run_finals_admission_and_draw(tour) -> str:
    due_adm = tour.view()["pending_auto_entry"]
    assert due_adm["stage"] == "finals-admission"
    tour.step("resolve-live-entry", due_adm["command_id"], data=due_adm["data"])
    tour.save()
    due_draw = tour.view()["pending_auto_entry"]
    assert due_draw["stage"] == "finals-draw"
    tour.step("resolve-live-entry", due_draw["command_id"], data=due_draw["data"])
    return tour.save()["saved_head_revision_id"]


def _play_a_qualification_slots(tour) -> tuple[list[str], list[str]]:
    for q_slot in (1, 2):
        assert tour.view()["next_slot"]["number"] == q_slot
        tour.step("next-slot", f"play-a-q-s{q_slot}")
        tour.save()
    ed_a = next(e for e in tour.view()["state"]["editions"] if e["edition"]["edition_id"] == "synthetic-portfolio-a")
    draw_input = ed_a["canonical_binding"]["draw_input"]
    return draw_input["direct_main_player_ids"], draw_input["qualification_player_ids"]


@pytest.mark.pr_critical
def test_l5_post_draw_post_q_lucky_loser_and_late_main_bye_through_finals(tmp_path: Path):
    """Real L5 HTTP/SQLite E2E: post-Q atomic Lucky Loser + late Main BYE, full play, points, Finals, reopen, audit."""
    career = _create_w52_finals_career(tmp_path, "post-q-ll-bye")

    with career.serve() as tour:
        _advance_w52_to_play_week(tour)
        direct_main, q_players = _play_a_qualification_slots(tour)

        ll_res = tour.step(
            "resolve-live-entry",
            "repair-a-post-q-ll",
            data=_repair_payload("synthetic-portfolio-a", direct_main[0], _RepairOptions(q_window=None)),
        )
        assert ll_res["entry"]["outcome"] == "repaired"
        assert ll_res["entry"]["repair_kinds"] == ["lucky_loser_vacancy", "lucky_loser_fill"]
        ll_player = ll_res["post_draw_repair"]["revisions"][1]["lucky_loser_fill_authority"]["selected_candidate"]["player_id"]
        assert ll_player in q_players
        assert ll_res["entry"]["week"] == 8
        assert ll_res["draw"] == ll_res["post_draw_repair"]["revisions"][-1]["successor_draw"]
        assert ll_res["entry"]["ordinal"] == 1
        assert [(r["sequence"], r["command_id"]) for r in ll_res["post_draw_repair"]["revisions"]] == [
            (1, "repair-a-post-q-ll"), (2, "repair-a-post-q-ll:ll-fill"),
        ]
        tour.save()

        remaining_q = tuple(sorted(set(q_players) - {direct_main[1]}))
        bye_res = tour.step(
            "resolve-live-entry",
            "repair-a-late-main-bye",
            data=_repair_payload(
                "synthetic-portfolio-a", direct_main[1], _RepairOptions(q_window=None, unavailable=remaining_q)
            ),
        )
        assert bye_res["entry"]["outcome"] == "repaired"
        assert bye_res["entry"]["repair_kinds"] == ["frozen_ordinary_fallback"]
        bye_rev = bye_res["post_draw_repair"]["revisions"][0]
        assert bye_res["entry"]["week"] == 8
        assert bye_res["draw"] == bye_rev["successor_draw"]
        assert bye_rev["main_repair_action"] == "frozen_source_bye"
        assert bye_res["entry"]["ordinal"] == bye_rev["sequence"] == 3
        assert bye_rev["successor_draw_input"]["late_bye_count"] == 1
        tour.save()

        _play_open_slots(tour, "play-w9")
        tour.step("confirm-result", "confirm-a", edition_id="synthetic-portfolio-a")
        tour.save()
        tour.step("confirm-result", "confirm-b", edition_id="synthetic-portfolio-b")
        tour.save()

        tour.step("transition", "open-w10-finals-cutoff")
        published = tour.save()
        results = _published_results(tour, published, "synthetic-portfolio-a")
        ed_a_results = {row["player_id"]: row for row in results}
        assert direct_main[0] not in ed_a_results
        assert direct_main[1] not in ed_a_results
        assert ed_a_results[ll_player]["main_points"] > 0
        final_head = _run_finals_admission_and_draw(tour)

    with career.serve() as reopened:
        assert reopened.view()["saved_head_revision_id"] == final_head
    assert career.audit()["head"] == final_head


def _assert_invalid_and_stale_repairs_rejected(tour, career: NativeCareer, view_before: dict, dm_player: str) -> None:
    db_before = snapshot_sqlite_state(career)
    invalid_cases = (
        ("bad-ed", _repair_payload("no-such-ed", dm_player)),
        ("bad-player", _repair_payload("synthetic-portfolio-a", "ghost-999")),
        ("bad-self-unavail", _repair_payload("synthetic-portfolio-a", dm_player, _RepairOptions(unavailable=(dm_player,)))),
    )
    for cid, payload in invalid_cases:
        tour.review("resolve-live-entry", cid, data=payload, expected=409)
    assert snapshot_sqlite_state(career) == db_before

    stale_cmd = {
        "action": "resolve-live-entry",
        "command_id": "stale-repair",
        "edition_id": None,
        "expected_saved_head": "rev-stale-does-not-exist",
        "expected_checkpoint_fingerprint": view_before["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view_before["tour_fingerprint"],
        "seed": 77,
        "operator_label": "Admin",
        "audit_reason": "Stale head check",
        "data": _repair_payload("synthetic-portfolio-a", dm_player),
    }
    call("POST", tour.url + "/preview", 409, stale_cmd)
    assert snapshot_sqlite_state(career) == db_before


def test_l5_post_draw_repair_rejects_played_cutoff_invalid_inputs_and_stale_head(tmp_path: Path):
    """Real L5 HTTP/SQLite negative guards: closed cutoff, unknown player, invalid payload, stale head, post-confirm."""
    career = _create_w52_finals_career(tmp_path, "negative-guards")

    with career.serve() as tour:
        _advance_w52_to_play_week(tour)
        view_before = tour.view()
        ed_a = next(e for e in view_before["state"]["editions"] if e["edition"]["edition_id"] == "synthetic-portfolio-a")
        dm_player = ed_a["canonical_binding"]["draw_input"]["direct_main_player_ids"][0]
        _assert_invalid_and_stale_repairs_rejected(tour, career, view_before, dm_player)

        for s_num in (1, 2, 3):
            tour.step("next-slot", f"play-a-s{s_num}")
            tour.save()
        db_after_r1 = snapshot_sqlite_state(career)
        err_cutoff = tour.review(
            "resolve-live-entry",
            "repair-after-main-match",
            data=_repair_payload("synthetic-portfolio-a", dm_player, _RepairOptions(q_window=None)),
            expected=409,
        )
        assert "cutoff" in str(err_cutoff).lower() or "played" in str(err_cutoff).lower()
        assert snapshot_sqlite_state(career) == db_after_r1

        tour.step("next-slot", "play-a-s4")
        tour.save()
        tour.step("confirm-result", "confirm-a-neg", edition_id="synthetic-portfolio-a")
        tour.save()
        db_confirmed = snapshot_sqlite_state(career)
        tour.review(
            "resolve-live-entry",
            "repair-after-confirm",
            data=_repair_payload("synthetic-portfolio-a", dm_player, _RepairOptions(q_window=None)),
            expected=409,
        )
        assert snapshot_sqlite_state(career) == db_confirmed
        final_head = tour.view()["saved_head_revision_id"]

    assert career.audit()["head"] == final_head
