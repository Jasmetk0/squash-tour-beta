"""Current buuk reproduction of the first cold ATP Earth Inspect in W01 1991."""

import faulthandler
from time import perf_counter

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.world_packages import ATP_EARTH_ID
from tests.api.test_calendar_initial_world_adoption import (
    _generation,
    _world,
    confirm,
    request,
    review,
    root,
)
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


def _prepare_atp_population(server, clock, count):
    repository, _ = _world(server, clock, world_id=ATP_EARTH_ID)
    payload = request(
        server,
        generation=_generation(world_package_id=ATP_EARTH_ID, target_pool_size=count),
    )
    reviewed = review(server, payload)
    assert reviewed["pool_preview"]["run_calendar"] == clock.to_metadata()
    code, adopted = confirm(server, payload, reviewed)
    assert code == 201, adopted
    assert adopted["state"]["world_package_id"] == ATP_EARTH_ID
    assert len(adopted["state"]["players"]) == count
    code, saved = _request(
        "POST",
        root(server) + "/save",
        {
            "expected_draft_version": payload["expected_draft_version"],
            "expected_initial_world_fingerprint": adopted["fingerprint"],
        },
    )
    assert code == 201, saved
    return repository, saved["saved_revision"]["revision_id"]


def viewer_ranking(server):
    code, response = _request("GET", server.base_url + "/viewer/runs/run/calendar-tour")
    assert code == 200, response
    return response["official_ranking"]


def test_atp_earth_w52_best14_first_inspect_after_rollover(tmp_path):
    database = tmp_path / 'atp-earth-w52.sqlite'
    database_url = f"sqlite:///{database}"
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
        save_started = perf_counter()
        saved_head = save_tour(server)["revision_id"]
        saved = inspect(server)
        print(f"W01 1991 manual Save and warm Inspect: {perf_counter() - save_started:.3f}s", flush=True)
        assert saved_head != terminal_head
        assert repo.verify_branch_saved_revision_hash(revision_id=terminal_head)
        assert repo.verify_branch_saved_revision_hash(revision_id=saved_head)

    assert not server.thread.is_alive(), "The original API server did not stop"
    print(f"Closed original API server at W01 1991, SQLite bytes={database.stat().st_size}", flush=True)
    startup = perf_counter()
    with ApiServer(database_url=database_url) as reopened:
        print(f"Reopened API server and health ready: {perf_counter() - startup:.3f}s", flush=True)
        started = perf_counter()
        # A stack sample before the real 120s client timeout locates the
        # active server code without extending the deadline or retrying.
        faulthandler.dump_traceback_later(110)
        try:
            current = inspect(reopened)
        except TimeoutError:
            print(f"First cold HTTP Inspect timed out after {perf_counter() - started:.3f}s", flush=True)
            raise
        finally:
            faulthandler.cancel_dump_traceback_later()
        print(f"First cold HTTP Inspect returned HTTP 200 in {perf_counter() - started:.3f}s", flush=True)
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
