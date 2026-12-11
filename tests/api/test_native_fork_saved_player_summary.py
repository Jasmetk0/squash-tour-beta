"""Native Admin profiles follow Saved confirmation and ranking publication."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_calendar_native_birth_week_execution import sign_prospects
from tests.api.test_calendar_tour_flow import setup
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_player_profile_api import url
from tests.api.test_saved_players_inventory_api import _read
from tests.api.test_saved_revision_history_api import ApiServer, _request


EDITION = "profile-cup"


def profile(server, branch, player):
    status, body = _request("GET", url(server, "run", branch, player))
    assert status == 200, body
    return body


def check_published_profile(server, branch, award, head):
    player_id = award["player_id"]
    result = profile(server, branch, player_id)
    roster = _read(server, "run", branch, search=player_id)
    row = next(item for item in roster["players"] if item["player_id"] == player_id)
    assert result["saved_revision_id"] == roster["saved_revision_id"] == head
    assert (result["ranking_status"], result["rank"], result["ranking_week_ordinal"]) == (
        row["ranking_status"], row["rank"], roster["ranking_week_ordinal"],
    )
    assert result["points"] == award["main_points"]
    return result


@pytest.mark.pr_critical
def test_saved_fork_profile_separates_results_and_ranking_and_preserves_inherited_history(tmp_path):
    db = f"sqlite:///{tmp_path / 'saved-native-player-summary.sqlite'}"
    clock = RunCalendar(7, 1, 2030, 3)
    with ApiServer(database_url=db) as server:
        repo, _ = setup(server, clock, 4)
        source = sign_prospects(server, repo, clock)
        created = fork(server, source["revision_id"], name="Profile results fork")
        branch = created["branch_id"]
        target = Tour(server, branch)
        target.advance("profile-birth")
        target.configure(EDITION)
        played, _ = target.execute("play", "profile-play", edition_id=EDITION)
        awards = {a["reached_stage"]: a for a in played["played"]["prepared_awards"]}
        champion, finalist = awards["champion"], awards["finalist"]
        winner, runner_up = champion["player_id"], finalist["player_id"]
        target.save()

        before = profile(server, branch, winner)
        assert before["titles"] == before["final_appearances"] == 0
        target.execute("confirm-result", "profile-confirm", edition_id=EDITION)
        assert profile(server, branch, winner) == before

        confirmed = target.save()
        summary = profile(server, branch, winner)
        assert summary["saved_revision_id"] == confirmed["revision_id"]
        assert summary["titles"] == summary["final_appearances"] == 1
        assert summary["tournament_results"] == [{
            "event_id": EDITION, "event_name": EDITION, "season": clock.label(0),
            "week": 5, "finish": "champion",
        }]
        for key in ("ranking_status", "ranking_week_ordinal", "rank", "points"):
            assert summary[key] == before[key]

        published = target.advance("profile-publish-ranking")
        winner_profile = check_published_profile(server, branch, champion, published["revision_id"])
        runner_profile = check_published_profile(server, branch, finalist, published["revision_id"])
        assert winner_profile["rank"] == 1 and runner_profile["rank"] == 2
        assert runner_profile["titles"] == 0 and runner_profile["final_appearances"] == 1
        assert runner_profile["tournament_results"][0]["finish"] == "runner_up"
        assert winner_profile["ranking_week_ordinal"] == 5

        nested = fork(server, published["revision_id"], branch=branch, name="Inherited profile results")
        nested_id, nested_head = nested["branch_id"], nested["saved_head_revision_id"]
        inherited = check_published_profile(server, nested_id, champion, nested_head)
        assert inherited["tournament_results"] == winner_profile["tournament_results"]
        assert inherited["titles"] == 1
        sibling = fork(server, source["revision_id"], name="Untouched profile fork")
        assert profile(server, sibling["branch_id"], winner)["tournament_results"] == []
        assert profile(server, nested_id, "missing-profile")["ranking_status"] == "identity_unavailable"

    with ApiServer(database_url=db) as reopened:
        assert profile(reopened, nested_id, winner) == inherited
