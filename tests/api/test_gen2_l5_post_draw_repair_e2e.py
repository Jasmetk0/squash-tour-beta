"""Real Gen II L5 HTTP/SQLite E2E tests for native post-draw withdrawal and repair."""
from __future__ import annotations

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
from tests.support.gen2_http import call, run_cli
from tests.support.gen2_native import NativeCareer
from tests.support.wc_reserve_authority_support import (
    NativeCareerConfig,
    Q16DocumentOptions,
    advance_to_draw_week,
    build_analogous_q16_document,
    create_native_career,
    snapshot_sqlite_state,
)


def _repair_payload(
    *,
    edition_id: str,
    withdrawn_player_id: str,
    main_window: int = 3,
    q_window: int | None = 3,
    unavailable: tuple[str, ...] = (),
    repair_seed: int | None = None,
) -> dict[str, Any]:
    data: dict[str, Any] = {
        "schema_version": POST_DRAW_SCHEMA,
        "stage": POST_DRAW_STAGE,
        "edition_id": edition_id,
        "withdrawn_player_id": withdrawn_player_id,
        "unavailable_player_ids": list(unavailable),
        "main_process_window_ordinal": main_window,
        "reason_category": "injury",
    }
    if q_window is not None:
        data["qualification_process_window_ordinal"] = q_window
    if repair_seed is not None:
        data["repair_draw_seed"] = repair_seed
    return data


def _play_edition_weeks(tour, *, start_week: int, end_week: int, prefix: str) -> None:
    for week in range(start_week, end_week + 1):
        while tour.view()["next_slot"] is not None:
            slot_num = tour.view()["next_slot"]["number"]
            tour.step("next-slot", f"{prefix}-w{week}-s{slot_num}")
            tour.save()
        if week < end_week:
            tour.step("transition", f"{prefix}-open-w{week + 1}")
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


@pytest.mark.pr_critical
def test_l5_post_draw_rwc_q_bye_and_multi_withdrawal_play_fork_restore_audit(tmp_path: Path):
    """Real L5 HTTP/SQLite E2E: 2 sequential withdrawals in one window (Q-RWC Q-BYE + WC-release pre-Q Q-BYE), play, Fork, Restore, reopen, audit."""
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
    career = create_native_career(
        tmp_path,
        doc,
        "l5-rwc-qbye",
        config=NativeCareerConfig(players=42),
    )

    with career.serve() as tour:
        advance_to_draw_week(tour, draw_week=8)
        due = tour.view()["pending_auto_entry"]
        draw_res = tour.step("resolve-live-entry", due["command_id"], data=due["data"])
        assert draw_res["entry"]["outcome"] == "drawn"
        wc_ids = [
            slot["active_player_id"]
            for slot in draw_res["initial_wild_card_authority"]["slots"]
        ]
        below_cut = tuple(
            sorted(draw_res["initial_qualification_wild_card_authority"]["below_cut_player_ids"])
        )
        assert len(wc_ids) == 2
        edition_id = draw_res["entry"]["edition_id"]
        tour.save()

        # 1st withdrawal (Main WC #1) in process window 3 with below-cut pool exhausted -> Q-RWC Q-BYE v4!
        rep1 = tour.step(
            "resolve-live-entry",
            "repair-w1-rwc-qbye",
            data=_repair_payload(
                edition_id=edition_id,
                withdrawn_player_id=wc_ids[0],
                main_window=3,
                q_window=3,
                unavailable=below_cut,
            ),
        )
        assert rep1["entry"]["outcome"] == "repaired"
        assert rep1["entry"]["repair_kinds"] == ["frozen_wild_card_repair"]
        rev1 = rep1["post_draw_repair"]["revisions"][0]
        assert rev1["wild_card_repair_authority"]["schema_version"] == "tournament_post_draw_wild_card_repair.v4"
        assert rev1["qualification_repair_action"] == "frozen_rwc_q_bye"
        assert rev1["successor_draw_input"]["schema_version"] == "tournament_draw_input_authority.q_wc_repair.v1"
        after_first_head = tour.save()["saved_head_revision_id"]

        # 2nd withdrawal (Main WC #2) in the SAME process window 3 -> RWC exhausted -> WC release + pre-Q Q-BYE!
        rep2_data = _repair_payload(
            edition_id=edition_id,
            withdrawn_player_id=wc_ids[1],
            main_window=3,
            q_window=3,
            unavailable=below_cut,
        )
        rep2 = tour.step("resolve-live-entry", "repair-w1-wc-release-qbye", data=rep2_data)
        assert rep2["entry"]["outcome"] == "repaired"
        assert rep2["entry"]["repair_kinds"] == ["source_bound_pre_q_promotion"]
        rev2 = rep2["post_draw_repair"]["revisions"][0]
        assert len(rev2["successor_draw_input"]["qualification_player_ids"]) == 14
        assert sum(len(b["bye_slot_indexes"]) for b in rev2["successor_draw"]["qualification_sections"]) == 2
        after_second_head = tour.save()["saved_head_revision_id"]

    # Fork after both repairs, play out the entire repaired tournament, confirm result, and audit independently.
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
        evidence = published["edition_evidence"][edition_id]
        result_players = {row["player_id"] for row in evidence["results"]}
        assert wc_ids[0] not in result_players and wc_ids[1] not in result_players
        assert len(result_players) == 34  # 36 - 2 withdrawn players
    assert career.audit(branch="timeline-2")["head"] == published["saved_head_revision_id"]

    # Cold reopen primary, Restore before 2nd repair, replay 2nd repair deterministically, and audit from root.
    with career.serve() as reopened:
        assert reopened.view()["saved_head_revision_id"] == after_second_head
        reopened.restore(after_first_head)
        rep2_replay = reopened.step("resolve-live-entry", "repair-w1-wc-release-qbye", data=rep2_data)
        assert rep2_replay["entry"]["revision_fingerprints"] == rep2["entry"]["revision_fingerprints"]
        final_head = reopened.save()["saved_head_revision_id"]
    assert career.audit()["head"] == final_head


@pytest.mark.pr_critical
def test_l5_post_draw_post_q_lucky_loser_and_late_main_bye_through_finals(tmp_path: Path):
    """Real L5 HTTP/SQLite E2E: post-Q atomic Lucky Loser + late Main BYE, full play, points, Finals, reopen, audit."""
    career = _create_w52_finals_career(tmp_path, "post-q-ll-bye")

    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week + 1}")
            tour.save()

        # In W9, synthetic-portfolio-a plays Q in slots 1..2, Main in slots 3..4 (and b plays in slots 5..8).
        for q_slot in (1, 2):
            assert tour.view()["next_slot"]["number"] == q_slot
            tour.step("next-slot", f"play-a-q-s{q_slot}")
            tour.save()

        view_after_q = tour.view()
        ed_a = next(e for e in view_after_q["state"]["editions"] if e["edition"]["edition_id"] == "synthetic-portfolio-a")
        direct_main = ed_a["canonical_binding"]["draw_input"]["direct_main_player_ids"]
        q_players = ed_a["canonical_binding"]["draw_input"]["qualification_player_ids"]
        assert len(direct_main) >= 2

        # 1) Direct Main withdrawal after Q completes -> atomic Lucky Loser vacancy + fill!
        ll_res = tour.step(
            "resolve-live-entry",
            "repair-a-post-q-ll",
            data=_repair_payload(
                edition_id="synthetic-portfolio-a",
                withdrawn_player_id=direct_main[0],
                main_window=3,
                q_window=None,
            ),
        )
        assert ll_res["entry"]["outcome"] == "repaired"
        assert ll_res["entry"]["repair_kinds"] == ["lucky_loser_vacancy", "lucky_loser_fill"]
        fill_rev = ll_res["post_draw_repair"]["revisions"][1]
        ll_player = fill_rev["lucky_loser_fill_authority"]["selected_candidate"]["player_id"]
        assert ll_player in q_players
        tour.save()

        # 2) Second Direct Main withdrawal with all remaining Q players unavailable -> late Main BYE!
        remaining_q_unavail = tuple(sorted(p for p in q_players if p != direct_main[1]))
        bye_res = tour.step(
            "resolve-live-entry",
            "repair-a-late-main-bye",
            data=_repair_payload(
                edition_id="synthetic-portfolio-a",
                withdrawn_player_id=direct_main[1],
                main_window=3,
                q_window=None,
                unavailable=remaining_q_unavail,
            ),
        )
        assert bye_res["entry"]["outcome"] == "repaired"
        assert bye_res["entry"]["repair_kinds"] == ["frozen_ordinary_fallback"]
        bye_rev = bye_res["post_draw_repair"]["revisions"][0]
        assert bye_rev["main_repair_action"] == "frozen_source_bye"
        assert bye_rev["successor_draw_input"]["late_bye_count"] == 1
        tour.save()

        # Play out the remaining slots of synthetic-portfolio-a and synthetic-portfolio-b and confirm both.
        while tour.view()["next_slot"] is not None:
            s_num = tour.view()["next_slot"]["number"]
            tour.step("next-slot", f"play-w9-s{s_num}")
            tour.save()
        tour.step("confirm-result", "confirm-a", edition_id="synthetic-portfolio-a")
        tour.save()
        tour.step("confirm-result", "confirm-b", edition_id="synthetic-portfolio-b")
        tour.save()

        # Advance to Finals cutoff W10 -> Finals admission + draw must authenticate the repaired edition!
        tour.step("transition", "open-w10-finals-cutoff")
        published = tour.save()
        ed_a_results = {row["player_id"]: row for row in published["edition_evidence"]["synthetic-portfolio-a"]["results"]}
        assert direct_main[0] not in ed_a_results and direct_main[1] not in ed_a_results
        assert ll_player in ed_a_results and ed_a_results[ll_player]["main_points"] > 0

        due_adm = tour.view()["pending_auto_entry"]
        assert due_adm["stage"] == "finals-admission"
        tour.step("resolve-live-entry", due_adm["command_id"], data=due_adm["data"])
        tour.save()
        due_draw = tour.view()["pending_auto_entry"]
        assert due_draw["stage"] == "finals-draw"
        tour.step("resolve-live-entry", due_draw["command_id"], data=due_draw["data"])
        final_head = tour.save()["saved_head_revision_id"]

    with career.serve() as reopened:
        assert reopened.view()["saved_head_revision_id"] == final_head
    assert career.audit()["head"] == final_head


def test_l5_post_draw_repair_rejects_played_cutoff_invalid_inputs_and_stale_head(tmp_path: Path):
    """Real L5 HTTP/SQLite negative guards: closed cutoff, unknown player, invalid payload, stale head, post-confirm."""
    career = _create_w52_finals_career(tmp_path, "negative-guards")

    with career.serve() as tour:
        for week in range(1, 9):
            finish_due(tour, week)
            tour.step("transition", f"open-w{week + 1}")
            tour.save()

        view_before = tour.view()
        db_before = snapshot_sqlite_state(career)
        ed_a = next(e for e in view_before["state"]["editions"] if e["edition"]["edition_id"] == "synthetic-portfolio-a")
        dm_player = ed_a["canonical_binding"]["draw_input"]["direct_main_player_ids"][0]

        # 1) Unknown edition / unknown player / duplicate unavailable -> 409, zero SQLite mutation.
        for cid, payload in (
            ("bad-ed", _repair_payload(edition_id="no-such-ed", withdrawn_player_id=dm_player)),
            ("bad-player", _repair_payload(edition_id="synthetic-portfolio-a", withdrawn_player_id="ghost-999")),
            (
                "bad-self-unavail",
                _repair_payload(
                    edition_id="synthetic-portfolio-a",
                    withdrawn_player_id=dm_player,
                    unavailable=(dm_player,),
                ),
            ),
        ):
            tour.review("resolve-live-entry", cid, data=payload, expected=409)
        assert snapshot_sqlite_state(career) == db_before

        # 2) Stale expected_saved_head on direct /preview -> 409, zero SQLite mutation.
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
            "data": _repair_payload(edition_id="synthetic-portfolio-a", withdrawn_player_id=dm_player),
        }
        call("POST", tour.url + "/preview", 409, stale_cmd)
        assert snapshot_sqlite_state(career) == db_before

        # 3) Play Q slots + Main R1 slot (slot 3) -> replacement cutoff for Main players is now CLOSED!
        for s_num in (1, 2, 3):
            tour.step("next-slot", f"play-a-s{s_num}")
            tour.save()
        db_after_r1 = snapshot_sqlite_state(career)
        err_cutoff = tour.review(
            "resolve-live-entry",
            "repair-after-main-match",
            data=_repair_payload(
                edition_id="synthetic-portfolio-a",
                withdrawn_player_id=dm_player,
                main_window=3,
                q_window=None,
            ),
            expected=409,
        )
        assert "cutoff" in str(err_cutoff).lower() or "played" in str(err_cutoff).lower()
        assert snapshot_sqlite_state(career) == db_after_r1

        # 4) Finish remaining slot and confirm -> post-confirm repair is rejected!
        tour.step("next-slot", "play-a-s4")
        tour.save()
        tour.step("confirm-result", "confirm-a-neg", edition_id="synthetic-portfolio-a")
        tour.save()
        db_confirmed = snapshot_sqlite_state(career)
        tour.review(
            "resolve-live-entry",
            "repair-after-confirm",
            data=_repair_payload(
                edition_id="synthetic-portfolio-a",
                withdrawn_player_id=dm_player,
                main_window=3,
                q_window=None,
            ),
            expected=409,
        )
        assert snapshot_sqlite_state(career) == db_confirmed
        final_head = tour.view()["saved_head_revision_id"]

    assert career.audit()["head"] == final_head
