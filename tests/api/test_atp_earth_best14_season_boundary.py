"""ATP Earth Best 14 across real W52 boundaries and points expiration."""

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_atp_earth_best14_native_policy import _prepare_atp_population
from tests.api.test_calendar_tour_flow import (
    command,
    create_edition,
    edition,
    execute,
    inspect,
    save_tour,
    setup,
    tour_url,
)
from tests.api.test_saved_revision_history_api import ApiServer, _request

pytestmark = pytest.mark.smoke


def viewer_ranking(server, *, week_ordinal=None):
    url = server.base_url + "/viewer/runs/run/calendar-tour"
    if week_ordinal is not None:
        url += f"?week_ordinal={week_ordinal}"
    code, response = _request("GET", url)
    assert code == 200, response
    return response["official_ranking"]


@pytest.mark.parametrize("continue_to_1992", [False, True], ids=["first-boundary", "two-seasons"])
def test_atp_earth_w52_best14_points_publish_and_survive_season_transition(
    tmp_path, continue_to_1992,
):
    database_url = f"sqlite:///{tmp_path / 'atp-earth-w52.sqlite'}"
    clock = RunCalendar.earth_default(start_year=1990, season_count=3)
    edition_id = "best14-boundary-test-cup"

    with ApiServer(database_url=database_url) as server:
        repo, _ = setup(
            server, clock, count=4, initialize=False,
            prepare_population=_prepare_atp_population,
        )
        execute(
            server,
            command(inspect(server), "initialize", data={"best_n": 14}),
        )
        save_tour(server)
        # One synthetic four-player edition in W51 gives the W52 ranking
        # actual MatchEngine awards to carry across the boundary.
        create_edition(server, edition_id, size=4, offset=49)
        for week in range(2, 52):
            view = inspect(server)
            position = view["state"]["week"]
            assert (position["season_index"], position["week"]) == (0, week)
            if week == 51:
                edition(server, edition_id, size=4)
                view = inspect(server)
                evidence = view["edition_evidence"][edition_id]
                assert len(evidence["matches"]) == 3
                assert all(match["rally_count"] > 0 for match in evidence["matches"])
                assert sorted(result["main_points"] for result in evidence["results"]) == [
                    30, 30, 60, 100,
                ]
            execute(server, command(view, "transition", name=f"close-1990-w{week:02d}"))
            save_tour(server)
            if week % 5 == 0 or week == 51:
                print(f"Saved ATP Earth 1990/W{week + 1:02d}", flush=True)

        terminal = inspect(server)
        terminal_head = terminal["saved_head_revision_id"]
        assert terminal["saved"]
        assert terminal["season_transition_blockers"] == []
        assert terminal["transition_blockers"] == ["season_transition_required"]
        before = viewer_ranking(server)
        assert (before["week"]["season_index"], before["week"]["week"]) == (0, 52)
        assert before["policy"]["best_n"] == 14
        points = {row["player_id"]: row["points"] for row in before["rows"]}
        assert sorted(points.values()) == [30, 30, 60, 100]

        season_command = command(terminal, "season-transition", name="open-1991")
        code, review = _request("POST", tour_url(server) + "/preview", season_command)
        assert code == 200, review
        impact = review["impact"]
        target = impact["target_week"]
        assert (target["season_index"], target["week"]) == (1, 1)
        assert clock.season_to_calendar(1, 1).calendar_year == 1991
        assert impact["ranking"]["policy"]["best_n"] == 14
        assert {row["player_id"]: row["points"] for row in impact["ranking"]["rows"]} == points
        code, executed = _request(
            "POST",
            tour_url(server) + "/execute",
            {
                "command": season_command,
                "expected_preview_fingerprint": review["preview_fingerprint"],
                "explicit_confirmation": True,
            },
        )
        assert code == 201, executed
        staged = inspect(server)
        assert not staged["saved"]
        assert staged["saved_head_revision_id"] == terminal_head
        assert viewer_ranking(server) == before
        saved_head = save_tour(server)["revision_id"]
        saved = inspect(server)
        assert saved_head != terminal_head
        assert repo.verify_branch_saved_revision_hash(revision_id=terminal_head)
        assert repo.verify_branch_saved_revision_hash(revision_id=saved_head)

    with ApiServer(database_url=database_url) as reopened:
        current = inspect(reopened)
        assert current["saved"]
        assert current["saved_head_revision_id"] == saved_head
        assert current["tour_fingerprint"] == saved["tour_fingerprint"]
        state = current["state"]
        assert state["week"]["calendar"] == clock.to_metadata()
        assert (state["week"]["season_index"], state["week"]["week"]) == (1, 1)
        assert len(state["transitions"]) == 51
        assert state["transitions"][-1]["public_event"]["kind"] == "season_transition_completed"
        after = viewer_ranking(reopened)
        assert (after["week"]["season_index"], after["week"]["week"]) == (1, 1)
        assert after["policy"] == before["policy"]
        assert {row["player_id"]: row["points"] for row in after["rows"]} == points
        assert all(
            [result["edition_id"] for result in row["counted_results"]] == [edition_id]
            for row in after["rows"]
        )
        assert reopened.app.state.runtime.repository.verify_branch_saved_revision_hash(
            revision_id=saved_head
        )
        print(f"Restored ATP Earth 1991/W01: Best 14, awards {sorted(points.values())}, Saved {saved_head}", flush=True)

        if continue_to_1992:
            final_head, final_ranking = _continue_through_1991(
                reopened, clock, edition_id, before, points,
            )

    if continue_to_1992:
        with ApiServer(database_url=database_url) as reopened:
            restored = inspect(reopened)
            assert restored["saved"]
            assert restored["saved_head_revision_id"] == final_head
            assert len(restored["state"]["transitions"]) == 103
            assert restored["state"]["transitions"][-1]["public_event"]["kind"] == (
                "season_transition_completed"
            )
            assert viewer_ranking(reopened) == final_ranking
            assert viewer_ranking(reopened, week_ordinal=clock.ordinal(0, 52)) == before
            assert reopened.app.state.runtime.repository.verify_branch_saved_revision_hash(
                revision_id=final_head
            )
            print(f"Restored ATP Earth 1992/W01: Best 14, Saved {final_head}", flush=True)


def _continue_through_1991(server, clock, old_edition_id, initial_ranking, old_awards):
    # Play a younger edition to distinguish targeted expiry from clearing
    # every result at the calendar or season boundary.
    new_edition_id = "best14-1991-expiry-control-cup"
    create_edition(server, new_edition_id, size=4, offset=49, factor=2)
    for week in range(1, 52):
        view = inspect(server)
        position = view["state"]["week"]
        assert (position["season_index"], position["week"]) == (1, week)
        if week == 50:
            edition(server, new_edition_id, size=4)
            view = inspect(server)
            evidence = view["edition_evidence"][new_edition_id]
            assert len(evidence["matches"]) == 3
            assert all(match["rally_count"] > 0 for match in evidence["matches"])
            new_awards = {
                result["player_id"]: result["main_points"] for result in evidence["results"]
            }
            assert sorted(new_awards.values()) == [60, 60, 120, 200]
        execute(server, command(view, "transition", name=f"close-1991-w{week:02d}"))
        if week == 51:
            last_eligible = viewer_ranking(server)
            _assert_counted_awards(
                last_eligible, (1, 51), {old_edition_id: old_awards, new_edition_id: new_awards},
            )
        save_tour(server)
        if week % 5 == 0 or week == 51:
            print(f"Saved ATP Earth 1991/W{week + 1:02d}", flush=True)

    # The 1990 award first published in W52. It is retained at age 51
    # and expires at age 52, both before the 1991 season closes.
    expired = viewer_ranking(server)
    _assert_counted_awards(expired, (1, 52), {new_edition_id: new_awards})
    assert expired["policy"] == initial_ranking["policy"]
    terminal = inspect(server)
    assert terminal["saved"] and terminal["season_transition_blockers"] == []
    execute(server, command(terminal, "season-transition", name="open-1992"))
    assert viewer_ranking(server) == expired
    final_head = save_tour(server)["revision_id"]
    assert final_head != terminal["saved_head_revision_id"]
    final = viewer_ranking(server)
    assert clock.season_to_calendar(2, 1).calendar_year == 1992
    assert final["policy"] == initial_ranking["policy"]
    _assert_counted_awards(final, (2, 1), {new_edition_id: new_awards})
    return final_head, final


def _assert_counted_awards(ranking, week, awards_by_edition):
    position = ranking["week"]
    assert (position["season_index"], position["week"]) == week
    assert ranking["policy"]["best_n"] == 14
    by_edition = {edition_id: {} for edition_id in awards_by_edition}
    for row in ranking["rows"]:
        assert row["points"] == sum(result["main_points"] for result in row["counted_results"])
        for result in row["counted_results"]:
            by_edition[result["edition_id"]][row["player_id"]] = result["main_points"]
    assert by_edition == awards_by_edition
