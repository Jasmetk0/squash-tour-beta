"""Real HTTP/SQLite immutable saved player profile boundary and restart."""
from urllib.parse import quote

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.attribute_catalog import ATTRIBUTE_GROUPS
from beta_engine.infrastructure.db.initial_world_state import put_initial_world
from tests.api.test_calendar_population_sporting_checkpoint import play, prepare, save
from tests.api.test_saved_revision_history_api import ApiServer, _create_run, _request
from tests.application.test_viewer_people_read_model import _world


def url(server, run, branch, player="P1"):
    return (f"{server.base_url}/admin/runs/{quote(run, safe='')}/branches/"
            f"{quote(branch, safe='')}/player-profiles/{quote(player, safe='')}")


@pytest.mark.pr_critical
def test_saved_player_profile_excludes_live_state_and_foreign_branches_after_restart(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'player-profile.sqlite'}"
    with ApiServer(database_url=database_url) as server:
        run, branch, _ = _create_run(server, display_name="Player profile")
        other, foreign_branch, _ = _create_run(server, display_name="Other player profile")
        status, empty = _request("GET", url(server, run, branch))
        assert status == 200, empty
        assert empty["identity"] is None
        assert empty["ranking_status"] == "identity_unavailable"
        assert empty["final_appearances"] == 0

        repo = server.app.state.runtime.repository
        with repo._session_factory.begin() as session:
            put_initial_world(session, _world().model_copy(update={"run_id": run, "branch_id": branch}))
        assert _request("GET", url(server, run, branch))[1] == empty

        save_root = (f"{server.base_url}/admin/players/runs/{quote(run, safe='')}"
                     f"/branches/{quote(branch, safe='')}/initial-world/save")
        status, preview = _request("GET", save_root + "/preview")
        assert status == 200 and preview["can_save"], (status, preview)
        status, _saved = _request("POST", save_root, {
            "expected_draft_version": preview["draft_version"],
            "expected_initial_world_fingerprint": preview["initial_world_fingerprint"],
        })
        assert status == 201, (status, _saved)
        status, saved = _request("GET", url(server, run, branch))
        assert status == 200, saved
        assert saved["identity"]["display_name"] == "Initial One"
        assert saved["ranking_status"] == "unpublished"
        assert saved["rank"] is None and saved["points"] is None
        assert saved["ranking_week_ordinal"] is None
        assert saved["rank"] is None and saved["points"] is None
        assert saved["saved_revision_id"] != empty["saved_revision_id"]
        assert saved["tournament_results"] == []
        assert "current_ability" not in str(saved)
        assert _request("GET", url(server, run, foreign_branch))[0] == 404
        assert _request("GET", url(server, other, branch))[0] == 404

    with ApiServer(database_url=database_url) as reopened:
        assert _request("GET", url(reopened, run, branch))[1] == saved



@pytest.mark.pr_critical
def test_saved_player_attributes_show_only_the_requested_saved_sporting_checkpoint(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'player-attributes.sqlite'}"
    with ApiServer(database_url=database_url) as server:
        repo, original_head = prepare(server, RunCalendar(52, 35, 2030, 3))
        receipt, command = play(server, original_head)
        player_id = command["entrant_ids"][0]
        attributes_url = url(server, "run", "branch", player_id) + "/attributes"
        before_url = attributes_url + f"?expected_saved_head={original_head}"
        status, empty = _request("GET", before_url)
        assert status == 200 and empty["sporting"] is None, empty

        saved = save(server, receipt)
        head = saved["revision_id"]
        saved_url = attributes_url + f"?expected_saved_head={head}"
        status, profile = _request("GET", saved_url)
        assert status == 200, profile
        assert profile["player_id"] == player_id
        assert profile["saved_revision_id"] == head
        assert profile["branch_id"] == "branch"
        sporting = profile["sporting"]
        source = saved["payload"]["content"]["calendar_player_sporting_checkpoint"]["state"]["players"]
        player = next(item for item in source if item["player_id"] == player_id)
        assert sporting["potential_ovr"] == player["potential_ovr"]
        for field in ("current_form", "match_sharpness", "long_term_fatigue"):
            assert sporting[field] == player[field]
        assert [group["name"] for group in sporting["groups"]] == list(ATTRIBUTE_GROUPS)
        attributes = [pair for group in sporting["groups"] for pair in group["attributes"]]
        assert attributes == player["attributes"]
        assert sporting["ovr"] == round(sum(value for _, value in attributes) / len(attributes))
        assert _request("GET", before_url)[0] == 409
        assert _request("GET", saved_url.replace("/runs/run/", "/runs/foreign/"))[0] == 404
        assert repo.verify_branch_saved_revision_hash(revision_id=head)

    with ApiServer(database_url=database_url) as reopened:
        assert _request("GET", saved_url.replace(server.base_url, reopened.base_url)) == (200, profile)


@pytest.mark.pr_critical
def test_saved_player_attributes_accept_a_forks_verified_shared_head(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'shared-player-attributes.sqlite'}"
    with ApiServer(database_url=database_url) as server:
        run, source_branch, head = _create_run(server, display_name="Shared player attributes")
        status, child = _request("POST", f"{server.base_url}/run-containers/{run}/branches", {
            "source_branch_id": source_branch,
            "source_saved_revision_id": head,
        })
        assert status == 201, child
        child_branch = child["branch_id"]
        assert child_branch != source_branch
        assert child["saved_head_revision_id"] == head
        suffix = f"/attributes?expected_saved_head={head}"
        status, source_profile = _request("GET", url(server, run, source_branch) + suffix)
        assert status == 200, source_profile
        status, child_profile = _request("GET", url(server, run, child_branch) + suffix)
        assert status == 200, child_profile
        assert child_profile == {**source_profile, "branch_id": child_branch}
