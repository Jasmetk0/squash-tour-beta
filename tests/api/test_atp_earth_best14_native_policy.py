"""A scoped ATP Earth policy trial using the existing native Tour command."""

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
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup
from tests.api.test_saved_revision_history_api import ApiServer, _request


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


@pytest.mark.pr_critical
def test_atp_earth_w52_best14_native_policy_survives_explicit_save_and_restart(tmp_path):
    database_url = f"sqlite:///{tmp_path / 'atp-earth-best14.db'}"
    clock = RunCalendar.earth_default(start_year=1990, season_count=3)
    with ApiServer(database_url=database_url) as server:
        _, sporting_saved = setup(
            server, clock, count=4, initialize=False,
            prepare_population=_prepare_atp_population,
        )
        sporting_saved_head = sporting_saved["revision_id"]
        view = inspect(server)
        assert view["saved_head_revision_id"] == sporting_saved_head
        assert view["can_initialize"] is True
        status, population = _request("GET", root(server) + "/calendar-adoption")
        assert status == 200, population
        assert population["state"]["schema_version"] == "initial_world_state.v2"
        assert population["state"]["world_package_id"] == ATP_EARTH_ID
        assert population["state"]["run_id"] == view["run_id"]
        assert population["state"]["branch_id"] == view["branch_id"]
        assert population["state"]["run_calendar"] == view["run_calendar"] == clock.to_metadata()
        execute(
            server,
            command(view, "initialize", name="atp-earth-best14", data={"best_n": 14}),
        )
        staged = inspect(server)
        assert staged["saved"] is False
        assert staged["saved_head_revision_id"] == sporting_saved_head
        assert staged["state"]["policies"][0]["ranking"]["best_n"] == 14
        assert staged["state"]["rankings"][-1]["policy"]["best_n"] == 14

        saved = save_tour(server)
        saved_view = inspect(server)
        assert saved["revision_id"] != sporting_saved_head
        assert saved_view["saved_head_revision_id"] == saved["revision_id"]
        assert saved_view["state"] == staged["state"]

    with ApiServer(database_url=database_url) as reopened:
        current = inspect(reopened)
        assert current["saved"] is True
        assert current["saved_head_revision_id"] == saved["revision_id"]
        assert current["tour_fingerprint"] == saved_view["tour_fingerprint"]
        assert current["state"] == saved_view["state"]
        assert current["state"]["week"]["calendar"] == clock.to_metadata()
        assert reopened.app.state.runtime.repository.verify_branch_saved_revision_hash(
            revision_id=saved["revision_id"]
        )
