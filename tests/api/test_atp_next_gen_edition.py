"""Four Saved ATP group profiles, manual entrants, real HTTP and SQLite."""

import pytest

from beta_engine.application.atp_next_gen_edition import NEXT_GEN_2025_ID
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.infrastructure.db.calendar_sporting_checkpoint import load_checkpoint
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup, tour_url
from tests.api.test_saved_revision_history_api import ApiServer, _request


def _save_atp_source(server):
    packages = server.base_url + "/admin/runs/run/branches/branch/packages/source-atp-reference-calendar"
    code, review = _request("POST", packages + "/preview", {})
    assert code == 200, review
    code, applied = _request("POST", packages + "/confirm", {
        "command_id": "apply-atp-source",
        "expected_head_revision_id": review["saved_head_revision_id"],
        "expected_draft_version": review["draft_version"],
        "expected_state_fingerprint": review["current_state_fingerprint"],
        "expected_preview_fingerprint": review["preview_fingerprint"],
        "conflict_resolutions": {},
    })
    assert code == 200, applied
    code, saved = _request(
        "POST", server.base_url + "/run-containers/run/branches/branch/working-draft/save",
        {"expected_draft_version": applied["draft_version"]},
    )
    assert code == 201, saved


def _preview_request(view, occurrence_id):
    return {
        "command_id": f"import-{occurrence_id}",
        "expected_saved_head": view["saved_head_revision_id"],
        "expected_checkpoint_fingerprint": view["checkpoint_fingerprint"],
        "expected_tour_fingerprint": view["tour_fingerprint"],
        "start_slot": 1,
        "seed": 891,
        "operator_label": "Admin",
        "audit_reason": "Review the Saved ATP group source",
    }


@pytest.mark.parametrize("occurrence_id, ranked, offset", [
    pytest.param("atp_2024_next_gen_atp_finals", False, 48, marks=pytest.mark.smoke),
    pytest.param("atp_2024_atp_finals", True, 43, marks=pytest.mark.smoke),
    # Keep the original fast selection. Exercise both additional 2024 profiles locally.
    pytest.param(NEXT_GEN_2025_ID, False, 48, marks=pytest.mark.pr_critical),
    pytest.param("atp_2025_atp_finals", True, 43, marks=pytest.mark.pr_critical),
])
def test_saved_atp_import_plays_fifteen_squash_matches_and_reopens(tmp_path, occurrence_id, ranked, offset):
    database = f"sqlite:///{tmp_path / 'atp-next-gen.db'}"
    with ApiServer(database_url=database) as server:
        # Map the complete Finals week to S1 W4 for this short test only.
        year = int(occurrence_id.split("_")[1])
        repo, _ = setup(server, RunCalendar(52, offset, year, 2), count=8)
        legacy = occurrence_id == NEXT_GEN_2025_ID
        url = tour_url(server) + ("/atp-next-gen-2025/preview" if legacy else f"/atp-source-editions/{occurrence_id}/preview")
        missing_source = _preview_request(inspect(server), occurrence_id)
        code, error = _request("POST", url, missing_source)
        assert code == 409, error
        assert ("Saved ATP Calendar Package" if legacy else "ATP sporting profiles Package") in error["detail"]["message"]

        _save_atp_source(server)
        before = inspect(server)
        code, error = _request("POST", url, missing_source)
        assert code == 409, error
        assert "source changed" in error["detail"]["message"]

        code, review = _request("POST", url, _preview_request(before, occurrence_id))
        assert code == 200, review
        assert inspect(server) == before
        edition = review["command"]["data"]
        assert edition["edition_id"] == occurrence_id
        assert edition["week"]["calendar"]["start_year"] == year
        assert edition["week"]["week"] == 4
        assert edition["announcement_week"]["week"] == 3
        assert edition["main_entrant_count"] == 8
        assert edition["group_configuration"]["groups"]["group_count"] == 2
        assert edition["group_configuration"]["groups"]["group_size"] == 4
        assert edition["ranked"] is ranked
        assert edition["point_table"] == ({"champion": 900, "finalist": 400, "semifinal": 0} if ranked else {})
        assert edition["group_configuration"]["played_group_win_points"] == (200 if ranked else 0)

        code, result = _request("POST", tour_url(server) + "/execute", {
            "command": review["command"],
            "expected_preview_fingerprint": review["preview_fingerprint"],
            "explicit_confirmation": True,
        })
        assert code == 201, result
        assert not inspect(server)["saved"]
        save_tour(server)
        for week in (3, 4):
            execute(server, command(inspect(server), "transition", name=f"next-gen-week-{week}"))
            save_tour(server)

        current = inspect(server)
        entrants = [player["player_id"] for player in current["players"]]
        assert len(entrants) == 8
        execute(server, command(
            current, "submit", edition_id=occurrence_id,
            data={"player_ids": entrants},
        ))
        for action in ("approve", "draw"):
            execute(server, command(inspect(server), action, edition_id=occurrence_id))
        save_tour(server)

        for slot in range(5):
            execute(server, command(inspect(server), "next-slot", name=f"next-gen-slot-{slot}"))
            save_tour(server)
        current = inspect(server)
        evidence = current["edition_evidence"][occurrence_id]
        assert len(evidence["matches"]) == 15
        groups = current["groups"][occurrence_id]
        assert [len(group["rows"]) for group in groups["standings"]["groups"]] == [4, 4]
        assert len(groups["bracket"]["matches"]) == 3
        assert current["next_slot"] is None
        with repo._session_factory() as session:
            checkpoint = load_checkpoint(session, run_id="run", branch_id="branch")
        tournament = next(t for t in checkpoint.tournaments if t.tournament_id == occurrence_id)
        assert len(tournament.matches) == 15
        assert len({match.match_id for match in tournament.matches}) == 15
        assert all(match.result.rally_log.events for match in tournament.matches)
        assert all(match.input_context.best_of == 5 for match in tournament.matches)
        assert tournament.winner_player_id == tournament.matches[-1].result.winner_player_id
        execute(server, command(inspect(server), "confirm-result", edition_id=occurrence_id))
        save_tour(server)
        execute(server, command(inspect(server), "transition", name="next-gen-close-week"))
        save_tour(server)
        finished = inspect(server)
        expected_points = dict.fromkeys(entrants, 0)
        if ranked:
            for match, points in zip(tournament.matches, [200] * 12 + [400, 400, 500], strict=True):
                expected_points[match.result.winner_player_id] += points
        assert {row["player_id"]: row["points"] for row in finished["state"]["rankings"][-1]["rows"]} == expected_points
        if not ranked:
            assert all(not row["counted_results"] for row in finished["state"]["rankings"][-1]["rows"])

    with ApiServer(database_url=database) as server:
        restored = inspect(server)
        assert restored["edition_evidence"][occurrence_id] == finished["edition_evidence"][occurrence_id]
        assert restored["state"]["rankings"][-1] == finished["state"]["rankings"][-1]
