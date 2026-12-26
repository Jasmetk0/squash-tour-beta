"""Real production HTTP/SQLite E2E tests for WC reserve authority v1 vs v2."""

from __future__ import annotations

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2.native_initial_wild_cards import (
    FIELD_POSITION_SOURCE_POLICY_V2,
)
from tests.support.gen2_http import call
from tests.support.wc_reserve_authority_support import (
    Q16DocumentOptions,
    advance_to_draw_week,
    build_analogous_q16_document,
    build_concurrent_q16_pair_document,
    create_native_career,
    snapshot_sqlite_state,
)


def _draw_command(view: dict, due: dict, *, reason: str = "Reviewed actual configured native Tour operation") -> dict:
    return {
        "action": "resolve-live-entry",
        "command_id": due["command_id"],
        "edition_id": None,
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "seed": 231,
        "operator_label": "Admin",
        "audit_reason": reason,
        "data": due["data"],
    }


def _preview_and_execute_draw(tour):
    before = tour.view()
    due = before["pending_auto_entry"]
    assert due["stage"] == "draw"
    cmd = _draw_command(before, due)
    preview = call("POST", tour.url + "/preview", 200, cmd)
    assert tour.view() == before
    impact = preview["impact"]
    assert impact["entry"]["outcome"] == "drawn"
    executed = tour.execute(
        {
            "command": cmd,
            "expected_preview_fingerprint": preview["preview_fingerprint"],
            "explicit_confirmation": True,
        }
    )
    assert executed["entry"]["outcome"] == "drawn"
    return due, impact, executed


@pytest.mark.pr_critical
def test_v2_short_reserves_preview_execute_save_reopen_fork_restore_replay_audit(tmp_path):
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    doc = build_analogous_q16_document(
        clock,
        Q16DocumentOptions(
            q_reserve_order=tuple(range(17, 65)),  # 48 candidate reserves > 64-player adjusted Q pool
            main_reserve_order=tuple(range(21, 53)),
            version="v2",
            max_q_reserves=48,
            max_main_reserves=32,
        ),
    )
    career = create_native_career(tmp_path, doc, "v2-short-e2e", players=64, seed=802)

    with career.serve() as tour:
        advance_to_draw_week(tour, draw_week=8)
        pre_draw_head = tour.view()["saved_head_revision_id"]
        _, impact, executed = _preview_and_execute_draw(tour)

        q_ev = executed["initial_qualification_wc_reserve_evidence"]
        m_ev = executed["initial_main_wc_reserve_evidence"]
        assert impact["initial_qualification_wc_reserve_evidence"] == q_ev
        assert q_ev["max_reserve_count"] == 48
        assert q_ev["shortfall_count"] > 0
        assert q_ev["materialized_reserve_count"] == len(
            executed["initial_qualification_wild_card_authority"]["reserve_player_ids"]
        )
        assert executed["initial_wild_card_authority"]["selection_policy_id"] == FIELD_POSITION_SOURCE_POLICY_V2
        assert m_ev["max_reserve_count"] == 32
        saved_draw = tour.save()
        post_draw_head = saved_draw["saved_head_revision_id"]
        post_draw_checkpoint = saved_draw["checkpoint_fingerprint"]
        post_draw_tour_fp = saved_draw["tour_fingerprint"]
        binding_fp = saved_draw["state"]["editions"][0]["canonical_binding"]["draw_input"][
            "qualification_wild_card_authority_fingerprint"
        ]

    # Fork from Saved Draw HEAD into independent timeline-2 and verify separate-process Replay/Audit.
    forked = career.fork(branch="timeline-2", revision="fork-after-v2-draw")
    assert forked["revision_id"] == "fork-after-v2-draw"
    with career.serve(branch="timeline-2") as fork_tour:
        assert fork_tour.view()["saved_head_revision_id"] == "fork-after-v2-draw"
        fork_tour.step("transition", "fork-open-play-v2")
        fork_saved = fork_tour.save()
    fork_audit = career.audit(branch="timeline-2")
    assert fork_audit["head"] == fork_saved["saved_head_revision_id"]

    # Cold OS reopen on primary verifies exact persisted head, bindings, advances, then restores.
    with career.serve() as tour:
        reopened = tour.view()
        assert reopened["saved_head_revision_id"] == post_draw_head
        assert reopened["checkpoint_fingerprint"] == post_draw_checkpoint
        assert reopened["tour_fingerprint"] == post_draw_tour_fp
        assert (
            reopened["state"]["editions"][0]["canonical_binding"]["draw_input"][
                "qualification_wild_card_authority_fingerprint"
            ]
            == binding_fp
        )
        tour.step("transition", "open-play-after-v2")
        tour.save()
        tour.restore(pre_draw_head)
        _, _, replayed_exec = _preview_and_execute_draw(tour)
        assert replayed_exec["initial_qualification_wc_reserve_evidence"] == q_ev
        assert (
            replayed_exec["initial_qualification_wild_card_authority"]["reserve_player_ids"]
            == executed["initial_qualification_wild_card_authority"]["reserve_player_ids"]
        )
        final_saved = tour.save()
    primary_audit = career.audit()
    assert primary_audit["head"] == final_saved["saved_head_revision_id"]


def test_v1_strict_rejection_preserves_sqlite_blobs_and_v2_zero_reserves_reopens(tmp_path):
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)

    # Part A: Historical v1 rejects tail reserve positions without mutating SQLite or blobs.
    v1_doc = build_analogous_q16_document(
        clock, Q16DocumentOptions(q_reserve_order=tuple(range(17, 81)), version="v1"),
    )
    v1_career = create_native_career(tmp_path, v1_doc, "v1-strict-e2e", players=64, seed=802)
    with v1_career.serve() as tour:
        advance_to_draw_week(tour, draw_week=8)
        before_view = tour.view()
        before_db = snapshot_sqlite_state(v1_career)
        due = before_view["pending_auto_entry"]
        cmd = _draw_command(before_view, due, reason="Verify v1 rejection preserves SQLite")

        preview_err = call("POST", tour.url + "/preview", 409, cmd)
        assert "outside the actual frozen field" in preview_err["detail"]["message"]
        direct_exec_err = call(
            "POST",
            tour.url + "/execute",
            409,
            {
                "command": cmd,
                "expected_preview_fingerprint": "0" * 64,
                "explicit_confirmation": True,
            },
        )
        assert "outside the actual frozen field" in direct_exec_err["detail"]["message"]
        assert snapshot_sqlite_state(v1_career) == before_db
        assert before_db.drafts == ()

    with v1_career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == before_view["saved_head_revision_id"]
    assert v1_career.audit()["head"] == before_view["saved_head_revision_id"]

    # Part B: Opt-in v2 explicit zero reserves draws, saves, reopens, and passes anchor-free audit.
    v2_zero_doc = build_analogous_q16_document(
        clock,
        Q16DocumentOptions(
            q_reserve_order=(),
            main_reserve_order=(),
            version="v2",
            max_q_reserves=0,
            max_main_reserves=0,
        ),
    )
    v2_career = create_native_career(tmp_path, v2_zero_doc, "v2-zero-e2e", players=64, seed=802)
    with v2_career.serve() as tour:
        advance_to_draw_week(tour, draw_week=8)
        _, _, executed = _preview_and_execute_draw(tour)
        assert executed["initial_qualification_wild_card_authority"]["reserve_player_ids"] == []
        assert executed["initial_wild_card_authority"]["reserve_wild_card_player_ids"] == []
        assert executed["initial_qualification_wc_reserve_evidence"]["materialized_reserve_count"] == 0
        assert executed["initial_qualification_wc_reserve_evidence"]["shortfall_count"] == 0
        saved = tour.save()
    with v2_career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == saved["saved_head_revision_id"]
    assert v2_career.audit()["head"] == saved["saved_head_revision_id"]


def test_v2_concurrent_same_week_tournaments_real_http_sqlite(tmp_path):
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    pair_doc = build_concurrent_q16_pair_document(
        clock,
        Q16DocumentOptions(q_reserve_order=tuple(range(17, 81)), version="v2", max_q_reserves=64),
    )
    career = create_native_career(tmp_path, pair_doc, "v2-concurrent-e2e", players=96, seed=802)

    with career.serve() as tour:
        advance_to_draw_week(tour, draw_week=8)
        drawn_ids = []
        for _ in range(2):
            due, _, executed = _preview_and_execute_draw(tour)
            drawn_ids.append(due["data"]["edition_id"])
            ev = executed["initial_qualification_wc_reserve_evidence"]
            assert ev["max_reserve_count"] == 64
            assert ev["shortfall_count"] > 0
            tour.save()
        assert sorted(drawn_ids) == ["synthetic-concurrent-a", "synthetic-concurrent-b"]
        final_head = tour.view()["saved_head_revision_id"]

    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == final_head
    assert career.audit()["head"] == final_head


def test_v1_historical_successful_career_replay_and_audit_unchanged(tmp_path):
    clock = RunCalendar.fax_default(start_year=2030, season_count=2)
    v1_ok_doc = build_analogous_q16_document(
        clock, Q16DocumentOptions(q_reserve_order=(17, 18, 19, 20), version="v1"),
    )
    career = create_native_career(tmp_path, v1_ok_doc, "v1-ok-replay", players=64, seed=802)

    with career.serve() as tour:
        advance_to_draw_week(tour, draw_week=8)
        _, _, executed = _preview_and_execute_draw(tour)
        assert "initial_main_wc_reserve_evidence" not in executed
        assert "initial_qualification_wc_reserve_evidence" not in executed
        assert executed["initial_wild_card_authority"]["selection_policy_id"] == (
            "explicit-reviewed-frozen-field-positions.v1"
        )
        assert len(executed["initial_qualification_wild_card_authority"]["reserve_player_ids"]) == 4
        saved = tour.save()

    with career.serve() as tour:
        reopened = tour.view()
        assert reopened["saved_head_revision_id"] == saved["saved_head_revision_id"]
        assert reopened["checkpoint_fingerprint"] == saved["checkpoint_fingerprint"]
    assert career.audit()["head"] == saved["saved_head_revision_id"]

