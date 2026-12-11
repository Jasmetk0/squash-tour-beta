"""Real HTTP/SQLite history for saved player sporting attributes."""

from urllib.parse import quote

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_calendar_population_sporting_checkpoint import play, prepare, restore, save
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_player_profile_api import url
from tests.api.test_saved_revision_history_api import ApiServer, _create_run, _request


def history_url(server, run, branch, revision, player="P1"):
    return (
        f"{server.base_url}/admin/runs/{quote(run, safe='')}/branches/{quote(branch, safe='')}"
        f"/saved-revisions/{quote(revision, safe='')}/player-profiles/{quote(player, safe='')}/attributes"
    )


@pytest.mark.pr_critical
def test_player_attributes_stay_pinned_as_saved_head_changes_and_after_restart(tmp_path):
    path = tmp_path / "historical-player.db"
    db = f"sqlite:///{path}"
    with ApiServer(database_url=db) as server:
        _, initial = prepare(server, RunCalendar(52, 35, 2030, 3))
        receipt, command = play(server, initial)
        player = command["entrant_ids"][0]
        initial_url = history_url(server, "run", "branch", initial, player)
        before_history = _dump(path)
        code, initial_profile = _request("GET", initial_url)
        assert code == 200 and initial_profile["sporting"] is None, initial_profile
        assert _dump(path) == before_history

        saved = save(server, receipt)["revision_id"]
        saved_url = history_url(server, "run", "branch", saved, player)
        current_url = url(server, "run", "branch", player) + "/attributes"
        code, current = _request("GET", current_url + f"?expected_saved_head={saved}")
        assert code == 200 and current["sporting"] is not None, current
        expected = {**current, "revision_branch_id": "branch"}
        assert _request("GET", saved_url) == (200, expected)

        restored = restore(server, initial)["revision_id"]
        assert restored not in {initial, saved}
        assert _request("GET", current_url + f"?expected_saved_head={saved}")[0] == 409
        code, newer = _request("GET", current_url + f"?expected_saved_head={restored}")
        assert code == 200 and newer["sporting"] is None, newer

        before_history = _dump(path)
        assert _request("GET", initial_url) == (200, initial_profile)
        assert _request("GET", saved_url) == (200, expected)
        assert _dump(path) == before_history

    with ApiServer(database_url=db) as reopened:
        assert _request("GET", history_url(reopened, "run", "branch", saved, player)) == (200, expected)


@pytest.mark.pr_critical
def test_player_attributes_accept_shared_ancestor_and_reject_unreachable_revisions(tmp_path):
    db = f"sqlite:///{tmp_path / 'historical-branch.db'}"
    with ApiServer(database_url=db) as server:
        run, branch, shared = _create_run(server, display_name="Historical attributes")
        other_run, other_branch, foreign_revision = _create_run(server, display_name="Another Run")
        code, created = _request("POST", f"{server.base_url}/run-containers/{run}/branches", {
            "source_branch_id": branch, "source_saved_revision_id": shared,
        })
        assert code == 201, created
        fork_id = created["branch_id"]
        draft_url = f"{server.base_url}/run-containers/{run}/branches/{fork_id}/working-draft"
        code, draft = _request("PUT", draft_url + "/viewer-branch", {
            "viewer_branch_id": fork_id, "expected_draft_version": 0,
        })
        assert code == 200, draft
        code, saved = _request("POST", draft_url + "/save", {
            "expected_draft_version": draft["draft_version"],
        })
        assert code == 201, saved
        fork_only = saved["saved_revision"]["revision_id"]

        code, ancestor = _request("GET", history_url(server, run, fork_id, shared))
        assert code == 200, ancestor
        assert ancestor["branch_id"] == fork_id
        assert ancestor["revision_branch_id"] == branch
        assert ancestor["saved_revision_id"] == shared
        assert ancestor["sporting"] is None
        assert _request("GET", history_url(server, run, branch, fork_only))[0] == 404
        assert _request("GET", history_url(server, run, fork_id, foreign_revision))[0] == 404
        assert _request("GET", history_url(server, run, other_branch, foreign_revision))[0] == 404
        assert _request("GET", history_url(server, other_run, other_branch, shared))[0] == 404
