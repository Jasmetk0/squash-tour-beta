"""The Admin profile reads an authenticated native fork's Saved identities."""
from urllib.parse import quote, urlencode

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_calendar_native_birth_week_execution import sign_prospects
from tests.api.test_calendar_tour_flow import setup
from tests.api.test_native_fork_public_continuation import Tour, fork
from tests.api.test_saved_player_profile_api import url
from tests.api.test_saved_revision_history_api import ApiServer, _request


BORN = "born-native-15"
UNKNOWN = "player-outside-this-run"


def profile(server, branch, player):
    status, body = _request("GET", url(server, "run", branch, player))
    assert status == 200, body
    return body


def identities(server, branch, initial):
    query = urlencode({"player_ids": ",".join((BORN, initial, UNKNOWN))})
    path = f"/admin/runs/run/branches/{quote(branch, safe='')}/home-player-identities"
    status, body = _request("GET", f"{server.base_url}{path}?{query}")
    assert status == 200, body
    assert body["branch_id"] == branch
    assert body["requested_ids"] == [BORN, initial, UNKNOWN]
    return body


def assert_saved_birth(batch, *, head, initial, born):
    assert batch["saved_revision_id"] == head
    assert batch["status"] == "partial"
    assert batch["players"] == [born, initial]
    assert batch["unresolved_ids"] == [UNKNOWN]


@pytest.mark.pr_critical
def test_native_fork_saved_names_survive_birth_nested_fork_and_restart(tmp_path):
    db = f"sqlite:///{tmp_path / 'saved-native-identities.sqlite'}"
    clock = RunCalendar(7, 1, 2030, 3)
    with ApiServer(database_url=db) as server:
        repo, _ = setup(server, clock, 4)
        signed_source = sign_prospects(server, repo, clock)
        seeded = repo.get_initial_world(run_id="run", branch_id="branch").players[0]
        initial_id = seeded.player_id
        initial_identity = profile(server, "branch", initial_id)["identity"]
        assert initial_identity == {
            "player_id": initial_id,
            "display_name": seeded.name,
            "country_code": seeded.country_code,
            "identity_source": "initial_world",
        }

        created = fork(server, signed_source["revision_id"], name="Named fork")
        branch = created["branch_id"]
        target = Tour(server, branch)
        initial_profile = profile(server, branch, initial_id)
        assert initial_profile["identity"] == initial_identity
        assert initial_profile["saved_revision_id"] == created["saved_head_revision_id"]
        before = identities(server, branch, initial_id)
        assert before["players"] == [initial_identity]
        assert before["unresolved_ids"] == [BORN, UNKNOWN]
        assert profile(server, branch, BORN)["identity"] is None

        birth, _ = target.execute("transition", "save-new-player-identity")
        assert birth["impact"]["admitted_player_ids"] == [BORN]
        assert identities(server, branch, initial_id) == before
        saved = target.save()
        born = profile(server, branch, BORN)["identity"]
        assert born["identity_source"] == "run_prospect"
        code, career = _request("GET", target.url + f"/players/{BORN}/career")
        assert code == 200, career
        assert (born["display_name"], born["country_code"]) == (
            career["player"]["name"], career["player"]["country_code"],
        )
        assert_saved_birth(
            identities(server, branch, initial_id), head=saved["revision_id"],
            initial=initial_identity, born=born,
        )

        nested = fork(server, saved["revision_id"], branch=branch, name="Nested named fork")
        nested_id, nested_head = nested["branch_id"], nested["saved_head_revision_id"]
        assert_saved_birth(
            identities(server, nested_id, initial_id), head=nested_head,
            initial=initial_identity, born=born,
        )
        assert profile(server, nested_id, UNKNOWN)["identity"] is None
        assert _request("GET", url(server, "foreign-run", nested_id, initial_id))[0] == 404

    with ApiServer(database_url=db) as restarted:
        assert profile(restarted, nested_id, initial_id)["identity"] == initial_identity
        assert_saved_birth(
            identities(restarted, nested_id, initial_id), head=nested_head,
            initial=initial_identity, born=born,
        )
