"""Native Admin profiles follow Saved confirmation and ranking publication."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_calendar_native_birth_week_execution import sign_prospects
from tests.api.test_calendar_tour_flow import setup
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_player_profile_api import url
from tests.api.test_saved_player_sporting_history_api import history_url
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


def saved_attributes(server, branch, player, head):
    attributes = url(server, "run", branch, player) + "/attributes"
    status, body = _request("GET", attributes + f"?expected_saved_head={head}")
    assert status == 200 and body["sporting"] is not None, body
    assert (body["run_id"], body["branch_id"], body["player_id"], body["saved_revision_id"]) == (
        "run", branch, player, head,
    )
    return body


def attribute_value(profile, name):
    return next(
        value
        for group in profile["sporting"]["groups"]
        for attribute, value in group["attributes"]
        if attribute == name
    )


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

        attributes_before = saved_attributes(server, nested_id, winner, nested_head)
        value = 0 if attribute_value(attributes_before, "Footwork") else 200
        editable_fork = Tour(server, nested_id)
        staged, _ = editable_fork.execute(
            "set-player-attribute", "profile-attribute-set",
            data={"player_id": winner, "attribute": "Footwork", "value": value},
        )
        assert staged["manual_save_required"]
        assert profile(server, nested_id, winner) == inherited
        assert saved_attributes(server, nested_id, winner, nested_head) == attributes_before

        edited_head = editable_fork.save()["revision_id"]
        saved_edit = check_published_profile(server, nested_id, champion, edited_head)
        assert saved_edit == inherited | {"saved_revision_id": edited_head}
        attributes_after = saved_attributes(server, nested_id, winner, edited_head)
        assert attribute_value(attributes_after, "Footwork") == value
        roster = _read(server, "run", nested_id, search=winner)
        row = next(item for item in roster["players"] if item["player_id"] == winner)
        assert roster["saved_revision_id"] == edited_head
        assert row["ovr"] == attributes_after["sporting"]["ovr"]

        history = history_url(server, "run", nested_id, nested_head, winner)
        status, historical = _request("GET", history)
        assert status == 200, historical
        assert historical["saved_revision_id"] == nested_head
        assert historical["sporting"] == attributes_before["sporting"]
        assert profile(server, branch, winner) == winner_profile

    with ApiServer(database_url=db) as reopened:
        assert profile(reopened, nested_id, winner) == saved_edit
        assert saved_attributes(reopened, nested_id, winner, edited_head) == attributes_after
        assert _request("GET", history_url(reopened, "run", nested_id, nested_head, winner)) == (
            200, historical,
        )
