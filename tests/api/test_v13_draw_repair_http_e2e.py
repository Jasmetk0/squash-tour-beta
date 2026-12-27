"""Real HTTP/SQLite E2E coverage for v13/v14 Q-WC post-draw withdrawals, Save, Restore, and Replay."""

from __future__ import annotations

from dataclasses import dataclass

import pytest

from beta_engine.infrastructure.db.tournament_draw_authority import (
    TournamentDrawAuthorityStore,
)
from beta_engine.infrastructure.db.tournament_draw_input_authority import (
    TournamentDrawInputAuthorityStore,
)
from beta_engine.infrastructure.db.tournament_draw_revision import (
    TournamentDrawRevisionStore,
)
from tests.api.test_saved_revision_history_api import ApiServer, _create_run, _request
from tests.support.v13_draw_repair_support import (
    V13EventRef,
    V13ScenarioSpec,
    configure_draw_process,
    install_completed_qualification_matches,
    install_v13_sqlite_prerequisites,
)


@dataclass(frozen=True, slots=True)
class _ReplacementCmd:
    command_id: str
    withdrawn: str
    unavailable: tuple[str, ...] = ()
    q_window: int | None = 3


def _draw_root(server, target: V13EventRef) -> str:
    return (
        f"{server.base_url}/admin/runs/{target.run_id}/branches/{target.branch_id}"
        f"/tournaments/{target.event_id}/draw"
    )


def _commit_and_generate_v13(server, target: V13EventRef, *, field_fp: str):
    root = _draw_root(server, target)
    status, committed = _request(
        "POST",
        root + "/commit-input",
        {
            "schema_version": "canonical_tournament_draw_input_commit_command.v1",
            "command_id": "cmd-commit-v13",
            "run_id": target.run_id,
            "branch_id": target.branch_id,
            "event_id": target.event_id,
            "expected_field_fingerprint": field_fp,
            "draw_seed": 424242,
        },
    )
    assert status == 200, committed
    status, generated = _request(
        "POST",
        root + "/generate",
        {
            "schema_version": "canonical_tournament_draw_generate_command.v1",
            "command_id": "cmd-generate-v13",
            "run_id": target.run_id,
            "branch_id": target.branch_id,
            "event_id": target.event_id,
            "expected_draw_input_fingerprint": committed["draw_input_fingerprint"],
        },
    )
    assert status == 200, generated
    configure_draw_process(server, target)
    return root, committed, generated


def _preview_and_commit_replacement(root: str, cmd: _ReplacementCmd):
    canonical_unavailable = sorted(set(cmd.unavailable))
    status, preview = _request(
        "POST",
        root + "/frozen-main-replacement/preview",
        {"withdrawn_player_id": cmd.withdrawn, "unavailable_player_ids": canonical_unavailable},
    )
    assert status == 200, preview
    body = {
        "command_id": cmd.command_id,
        "withdrawn_player_id": cmd.withdrawn,
        "unavailable_player_ids": canonical_unavailable,
        "expected_source_fingerprint": preview["source_authority_fingerprint"],
        "main_process_window_ordinal": 3,
        "qualification_process_window_ordinal": cmd.q_window,
        "repair_draw_seed": None,
    }
    status, result = _request("POST", root + "/frozen-main-replacement/commit", body)
    assert status == 201, result
    return preview, result, body


def _save_branch_via_viewer_toggle(server, target: V13EventRef, *, viewer_branch_id: str):
    draft_url = (
        f"{server.base_url}/run-containers/{target.run_id}"
        f"/branches/{target.branch_id}/working-draft"
    )
    status, draft = _request("GET", draft_url)
    assert status == 200, draft
    status, staged = _request(
        "PUT",
        f"{draft_url}/viewer-branch",
        {"viewer_branch_id": viewer_branch_id, "expected_draft_version": draft["draft_version"]},
    )
    assert status == 200, staged
    status, saved = _request(
        "POST", f"{draft_url}/save", {"expected_draft_version": staged["draft_version"]}
    )
    assert status == 201, saved
    return saved


def _q_wc_players_from_http(draw_payload: dict) -> set[str]:
    brackets = draw_payload.get("qualification_sections") or (
        [draw_payload["qualification"]] if draw_payload.get("qualification") else []
    )
    return {
        slot["player_id"]
        for bracket in brackets
        for slot in bracket["slots"]
        if slot["player_id"] is not None and slot.get("entry_status") == "wild_card"
    }


def _main_players_from_http(draw_payload: dict) -> dict[str, dict]:
    return {
        slot["player_id"]: slot
        for slot in draw_payload["main"]["slots"]
        if slot["player_id"] is not None
    }


def _verify_reopen_replay_and_restore(
    db_url: str, target: V13EventRef, *, q_wc_fp: str, restore_meta: dict
) -> None:
    with ApiServer(database_url=db_url) as reopened:
        root = _draw_root(reopened, target)
        status, rev_history = _request("GET", root + "/revisions")
        assert status == 200 and len(rev_history["revisions"]) == 2
        with reopened.app.state.runtime.repository._session_factory() as session:
            replayed = TournamentDrawRevisionStore(session).history(
                run_id=target.run_id, branch_id=target.branch_id, event_id=target.event_id
            )
            assert len(replayed) == 2
            last = replayed[-1]
            assert last.successor_draw_input.schema_version == "tournament_draw_input_authority.q_wc_repair.v1"
            assert last.wild_card_repair_authority.qualification_backfill_player_id == "P13"
            assert last.successor_draw_input.qualification_wild_card_authority_fingerprint == q_wc_fp

        history_url = (
            f"{reopened.base_url}/run-containers/{target.run_id}"
            f"/branches/{target.branch_id}/saved-revisions"
        )
        pre_rev_id = restore_meta["pre_rev_id"]
        status, preflight = _request("GET", f"{history_url}/{pre_rev_id}/restore-preflight")
        assert status == 200 and preflight["can_restore"] is True, preflight
        status, restored = _request(
            "POST",
            f"{history_url}/{pre_rev_id}/restore",
            {
                "expected_head_saved_revision_id": restore_meta["post_head_id"],
                "expected_draft_version": restore_meta["post_draft_version"],
                "expected_current_viewer_branch_id": target.branch_id,
                "explicit_confirmation": True,
            },
        )
        assert status == 201, restored

    with ApiServer(database_url=db_url) as after_restore:
        root = _draw_root(after_restore, target)
        assert _request("GET", root + "/revisions")[1]["revisions"] == []
        status, effective = _request("GET", root + "/effective-authority")
        assert status == 200
        assert {"P05", "P06"} <= set(_main_players_from_http(effective))
        assert _q_wc_players_from_http(effective) == {"P15", "P16"}


@pytest.mark.pr_critical
def test_v13_rwc_external_and_q_promotion_save_restore_reopen_replay_over_http(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'v13-rwc-http.sqlite'}"
    with ApiServer(database_url=db_url) as server:
        run_id, branch_id, initial_rev_id = _create_run(server, display_name="V13 RWC HTTP")
        target = V13EventRef(run_id=run_id, branch_id=branch_id, event_id="event-v13-rwc")
        status, fork = _request(
            "POST",
            f"{server.base_url}/run-containers/{run_id}/branches",
            {"source_branch_id": branch_id, "source_saved_revision_id": initial_rev_id},
        )
        assert status == 201, fork
        field, _, q_wc = install_v13_sqlite_prerequisites(server, target)
        root, _, _ = _commit_and_generate_v13(server, target, field_fp=field.fingerprint)
        with server.app.state.runtime.repository._session_factory() as session:
            stored = TournamentDrawInputAuthorityStore(session).get(
                run_id=run_id, branch_id=branch_id, event_id=target.event_id
            )
            assert stored is not None and stored.schema_version == "tournament_draw_input_authority.v13"

        pre_saved = _save_branch_via_viewer_toggle(server, target, viewer_branch_id=fork["branch_id"])
        p1, r1, body1 = _preview_and_commit_replacement(
            root, _ReplacementCmd("cmd-w1", "P05", q_window=None)
        )
        assert p1["source"] == "reserve_wild_card" and p1["selected_player_id"] == "P17"
        assert _request("POST", root + "/frozen-main-replacement/commit", body1) == (201, r1)
        assert _request(
            "POST", root + "/frozen-main-replacement/commit", body1 | {"expected_source_fingerprint": "0" * 64}
        )[0] == 409

        p2, r2, _ = _preview_and_commit_replacement(root, _ReplacementCmd("cmd-w2", "P06", q_window=3))
        assert p2["source"] == "reserve_wild_card" and p2["selected_player_id"] == "P08"
        assert r2["draw_revision_sequences"] == [2]

        status, effective = _request("GET", root + "/effective-authority")
        assert status == 200
        main_players = _main_players_from_http(effective)
        assert main_players["P17"]["entry_status"] == "wild_card"
        assert main_players["P08"]["entry_status"] == "wild_card"
        assert _q_wc_players_from_http(effective) == {"P15", "P16"}
        post_saved = _save_branch_via_viewer_toggle(server, target, viewer_branch_id=branch_id)

    _verify_reopen_replay_and_restore(
        db_url,
        target,
        q_wc_fp=q_wc.fingerprint,
        restore_meta={
            "pre_rev_id": pre_saved["saved_revision"]["revision_id"],
            "post_head_id": post_saved["saved_revision"]["revision_id"],
            "post_draft_version": post_saved["working_draft"]["draft_version"],
        },
    )


def test_v13_reserve_exhaustion_pre_q_promotion_and_zero_backfill_bye_over_http(tmp_path):
    db_url = f"sqlite:///{tmp_path / 'v13-preq-exhaustion.sqlite'}"
    spec = V13ScenarioSpec(player_count=15, main_rwcs=("P07",), q_wcs=("P14", "P15"), q_rwcs=())
    with ApiServer(database_url=db_url) as server:
        run_id, branch_id, _ = _create_run(server, display_name="V13 Pre-Q Exhaustion")
        target = V13EventRef(run_id=run_id, branch_id=branch_id, event_id="event-v13-preq")
        field, _, q_wc = install_v13_sqlite_prerequisites(server, target, spec=spec)
        assert q_wc.below_cut_player_ids == ("P13",)
        root, _, _ = _commit_and_generate_v13(server, target, field_fp=field.fingerprint)

        p1, _, _ = _preview_and_commit_replacement(
            root, _ReplacementCmd("cmd-preq-1", "P05", unavailable=("P07",), q_window=3)
        )
        assert p1["source"] == "qualification_promotion" and p1["selected_player_id"] == "P08"
        p2, _, _ = _preview_and_commit_replacement(
            root, _ReplacementCmd("cmd-preq-2", "P01", unavailable=("P07",), q_window=3)
        )
        assert p2["source"] == "qualification_promotion" and p2["selected_player_id"] == "P09"

    with (
        ApiServer(database_url=db_url) as reopened,
        reopened.app.state.runtime.repository._session_factory() as session,
    ):
        replayed = TournamentDrawRevisionStore(session).history(
            run_id=target.run_id, branch_id=target.branch_id, event_id=target.event_id
        )
        assert len(replayed) == 2
        last_input = replayed[-1].successor_draw_input
        assert last_input.schema_version == "tournament_draw_input_authority.q_wc_repair.v1"
        assert last_input.released_wild_card_slot_ordinals == (1,)
        assert len(last_input.qualification_player_ids) == 7
        assert sum(len(b.bye_slot_indexes) for b in replayed[-1].successor_draw.qualification_brackets) == 1


def test_v13_post_q_lucky_loser_vacancy_fill_exhaustion_and_bye_fallback_over_http(tmp_path, monkeypatch):
    db_url = f"sqlite:///{tmp_path / 'v13-postq-ll.sqlite'}"
    with ApiServer(database_url=db_url) as server:
        run_id, branch_id, _ = _create_run(server, display_name="V13 Post-Q LL")
        target = V13EventRef(run_id=run_id, branch_id=branch_id, event_id="event-v13-ll")
        field, _, q_wc = install_v13_sqlite_prerequisites(server, target)
        root, _, _ = _commit_and_generate_v13(server, target, field_fp=field.fingerprint)
        with server.app.state.runtime.repository._session_factory() as session:
            initial_draw = TournamentDrawAuthorityStore(session).get_initial(
                run_id=run_id, branch_id=branch_id, event_id=target.event_id
            )
            assert initial_draw is not None
        ll_losers = install_completed_qualification_matches(server, monkeypatch, draw=initial_draw)

        p_ll, r_ll, _ = _preview_and_commit_replacement(
            root, _ReplacementCmd("cmd-ll-1", "P05", unavailable=("P08", "P17"), q_window=None)
        )
        assert p_ll["source"] == "lucky_loser" and r_ll["draw_revision_sequences"] == [1, 2]

        p_ext, r_ext, _ = _preview_and_commit_replacement(
            root, _ReplacementCmd("cmd-ext-1", "P01", unavailable=ll_losers, q_window=None)
        )
        assert p_ext["source"] == "external_reserve" and p_ext["selected_player_id"] == q_wc.below_cut_player_ids[0]
        assert r_ext["draw_revision_sequences"] == [3]

        all_exhausted = tuple(sorted(set(ll_losers) | set(q_wc.below_cut_player_ids)))
        p_bye, r_bye, _ = _preview_and_commit_replacement(
            root, _ReplacementCmd("cmd-bye-1", "P02", unavailable=all_exhausted, q_window=None)
        )
        assert p_bye["source"] == "bye" and r_bye["draw_revision_sequences"] == [4]

        status, effective = _request("GET", root + "/effective-authority")
        assert status == 200 and len(effective["main"]["bye_slot_indexes"]) == 1
        assert _q_wc_players_from_http(effective) == {"P15", "P16"}

        with server.app.state.runtime.repository._session_factory() as session:
            replayed = TournamentDrawRevisionStore(session).history(
                run_id=run_id, branch_id=branch_id, event_id=target.event_id
            )
            assert [rev.repair_kind for rev in replayed] == [
                "lucky_loser_vacancy", "lucky_loser_fill", "frozen_ordinary_fallback", "frozen_ordinary_fallback",
            ]
            assert replayed[-1].successor_draw_input.schema_version == "tournament_draw_input_authority.q_wc_repair.v1"
            assert replayed[-1].successor_draw_input.late_bye_count == 1
            assert replayed[-1].successor_draw_input.released_wild_card_slot_ordinals == (1,)
