"""An explicit points conflict, independent W4 replays and a two-Edition season."""

import json
from contextlib import closing
from http.client import HTTPConnection
from time import perf_counter

import pytest

from beta_engine.domain.run_packages import canonical_hash
from tests.api.test_calendar_tour_flow import tour_url
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer
from tests.support.synthetic_squash_packages import CLOCK, PLAN, edition_request, season_setup
from tests.support.synthetic_squash_season import (
    PACKAGES, apply_package, package_confirmation, post, saved_packages, transition,
)
from tests.support.synthetic_squash_updates import (
    EARLY, archive_proof, award, finish_calendar, play_spring, second_setup, upgrade,
)


@pytest.mark.pr_critical
@pytest.mark.parametrize(("choice", "points"), [("keep_run", 110), ("use_source", 120)])
def test_reviewed_version_survives_restart(tmp_path, choice, points):
    path = tmp_path / "upgrade.sqlite"
    db = f"sqlite:///{path}"
    with ApiServer(database_url=db) as server:
        head = upgrade(server, path, choice)
        before = saved_packages(server, head)
    with ApiServer(database_url=db) as reopened:
        state = saved_packages(reopened, head)
        assert before.fingerprint == state.fingerprint
        clock = CLOCK.to_metadata()
        reviewed = None
        if choice == "keep_run":
            with pytest.raises(ValueError, match="Unreviewed local content"):
                edition_request(state, clock)
            with pytest.raises(ValueError, match="Unreviewed local content"):
                edition_request(state, clock, reviewed_points=award(state).source_baseline_fingerprint)
            reviewed = award(before).content_fingerprint
        for plan, week in ((EARLY, 4), (PLAN, 52)):
            data = edition_request(state, clock, plan_key=plan, reviewed_points=reviewed)
            assert data["point_table"]["champion"] == points
            assert data["week"]["week"] == week
            assert data["edition_id"] == plan.key


@pytest.mark.pr_critical
def test_unknown_setup_parent_blocks_the_whole_update(tmp_path):
    path = tmp_path / "ancestry.sqlite"
    with ApiServer(database_url=f"sqlite:///{path}") as server:
        source = season_setup()
        head = apply_package(server, source)
        before = _dump(path)
        doc = second_setup(source).model_dump(mode="json")
        doc["parent_source_fingerprint"] = "0" * 64
        candidate = {"document": doc}
        url = server.base_url + PACKAGES
        preview = post(url + "/preview", candidate, 200)
        assert preview["conflicts"] == ["sample_season@2:divergent_ancestry"]
        request = package_confirmation(candidate, preview, "unrelated-update")
        assert "hard conflict" in post(url + "/confirm", request, 409)["detail"]
        assert _dump(path) == before
        assert award(saved_packages(server, head)).payload["point_table"]["champion"] == 100


def _independent_replay(path, original):
    with ApiServer(database_url=f"sqlite:///{path}") as other:
        replay = play_spring(other, path)
    assert original["setup"] == replay["setup"]
    assert original["source"] != replay["source"]
    assert original["event"] != replay["event"]
    assert set(original["anchors"]).isdisjoint(replay["anchors"])
    assert original["evidence"] != replay["evidence"]
    assert len(original["sources"]) == len(replay["sources"]) == 4
    assert set(original["sources"]).isdisjoint(replay["sources"])
    assert original["sport"] == replay["sport"]


def _cold_inspect(server, phase):
    # Only the first GET after reopening this two-Edition W52 database needs
    # a diagnostic budget above the shared HTTP helper's 120 seconds.
    path = tour_url(server).removeprefix(server.base_url)
    started = perf_counter()
    with closing(HTTPConnection("127.0.0.1", server.port, timeout=600)) as client:
        client.request("GET", path, headers={"Content-Type": "application/json"})
        response = client.getresponse()
        view = json.loads(response.read())
    print("SAMPLE_COLD_INSPECT", phase, round(perf_counter() - started, 3), flush=True)
    assert response.status == 200, view
    return view


@pytest.mark.smoke
@pytest.mark.long_season
def test_two_editions_and_independent_spring_replay(tmp_path):
    path = tmp_path / "season.sqlite"
    db = f"sqlite:///{path}"
    with ApiServer(database_url=db) as first:
        spring = play_spring(first, path)
    _independent_replay(tmp_path / "replay.sqlite", spring)
    with ApiServer(database_url=db) as second:
        evidence = finish_calendar(second, spring)
    with ApiServer(database_url=db) as third:
        view = _cold_inspect(third, "S1-W52")
        assert view["saved"] and view["state"]["week"]["week"] == 52
        assert canonical_hash(view["edition_evidence"]) == evidence
        published = transition(third, view, 1, 1)
        signed = archive_proof(third, published, evidence)
        assert signed["package"] == spring["setup"]
    with ApiServer(database_url=db) as fourth:
        reopened = _cold_inspect(fourth, "S2-W1")
        assert archive_proof(fourth, reopened, evidence) == signed
    print("SAMPLE_TWO_EDITIONS_PASS", signed, flush=True)
