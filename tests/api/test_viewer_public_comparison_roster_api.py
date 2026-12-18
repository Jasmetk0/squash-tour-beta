"""Proven HTTP/SQLite Saved revision and public-only projection for comparisons."""

from copy import deepcopy
from urllib.parse import quote, urlencode

import pytest

from beta_engine.infrastructure.db.player_lifecycle_state import load_saved_lifecycle
from beta_engine.infrastructure.db.player_sporting_state import load_saved_sporting
from beta_engine.infrastructure.db.viewer_initial_clock import saved_initial_population_clock
from beta_engine.domain.calendar.run_calendar import RunCalendar

from tests.api.test_initial_world_ranking_integration import _create_saved_world
from tests.api.test_saved_revision_history_api import ApiServer, _request
from tests.api.test_player_generation_calendar_gate import _dump


@pytest.mark.pr_critical
def test_bound_comparison_roster_withholds_ovr_and_rejects_stale_actual_saved_revision(
    tmp_path,
):
    db = tmp_path / "viewer-public-comparison.sqlite"
    url = f"sqlite:///{db}"
    with ApiServer(database_url=url) as server:
        run, branch, revision, _ = _create_saved_world(
            server, tmp_path, suffix="viewer-public-comparison", with_ranking=True
        )
        before_viewer = _dump(db)
        escaped_run = quote(run, safe="")
        viewer = f"{server.base_url}/viewer/runs/{escaped_run}"
        status, context = _request("GET", viewer + "/official-context")
        assert status == 200 and context["saved_head_revision_id"] == revision, context
        assert context["official_branch_id"] == branch
        assert context["resolution_version"] == "viewer_saved_revision_v2"
        # The reviewed initial world and two coherent bootstrap components
        # are the Saved W1 source, even before an authoritative ranking
        # transition world has been installed.
        assert (context["current_season"], context["current_week"]) == (2000, 1)
        assert context["current_event_id"] is None

        # Default Viewer has no reveal mode. The unbound directory may still
        # navigate the current Saved branch without transmitting internal OVR.
        status, unbound = _request("GET", viewer + "/players")
        assert status == 200 and unbound["player_count"] == 4, unbound
        assert all(player["current_ovr"] is None for player in unbound["players"])

        status, countries = _request("GET", viewer + "/countries")
        assert status == 200, countries
        assert sum(country["player_count"] for country in countries["countries"]) == 4
        assert sum(country["active_player_count"] for country in countries["countries"]) == unbound["active_player_count"]
        assert all(
            country[field] is None
            for country in countries["countries"]
            for field in ("average_current_ovr", "top_player_id", "top_player_name", "top_player_current_ovr")
        )

        def trusted_read(revision_id):
            return _request(
                "GET",
                viewer + "/public-comparison-players?" + urlencode({
                    "expected_saved_revision_id": revision_id,
                }),
            )

        status, redacted = trusted_read(revision)
        assert status == 200, redacted
        assert redacted == unbound
        assert all(
            player[key] is None
            for player in redacted["players"]
            for key in ("potential_ovr", "current_form", "match_sharpness", "long_term_fatigue")
        )

        history_url = (
            f"{server.base_url}/run-containers/{escaped_run}/branches/"
            f"{quote(branch, safe='')}/saved-revisions"
        )
        status, history = _request("GET", history_url)
        assert status == 200, history
        revision_ids = [row["revision_id"] for row in history["saved_revisions"]]
        assert revision_ids[-1] == revision and len(revision_ids) >= 3
        status, latest = _request("GET", f"{history_url}/{revision}")
        assert status == 200, latest
        sporting = load_saved_sporting(latest["payload"], run_id=run, branch_id=branch)
        assert sporting and all(player.ovr > 0 for player in sporting[-1].players)
        assert saved_initial_population_clock(
            latest["payload"], run_id=run, branch_id=branch
        ) == (2000, 1)
        # The resolver consumes only an already authenticated Saved payload.
        # These direct negative probes cannot manufacture a signed revision.
        for key in ("initial_world", "player_lifecycle", "player_sporting_state"):
            incomplete = deepcopy(latest["payload"])
            del incomplete["content"][key]
            assert saved_initial_population_clock(
                incomplete, run_id=run, branch_id=branch
            ) is None
        foreign_calendar = deepcopy(latest["payload"])
        foreign_calendar["run"]["run_calendar"] = RunCalendar(52, 1, 2000, 2).to_metadata()
        assert saved_initial_population_clock(
            foreign_calendar, run_id=run, branch_id=branch
        ) is None
        with pytest.raises(ValueError):
            saved_initial_population_clock(
                latest["payload"], run_id=run, branch_id="foreign-branch"
            )

        prior_revision = revision_ids[-2]
        status, prior = _request("GET", f"{history_url}/{prior_revision}")
        assert status == 200, prior
        prior_clock = load_saved_lifecycle(prior["payload"], run_id=run, branch_id=branch)[-1].week
        assert (prior_clock.season_index, prior_clock.week) == (
            redacted["season_index"], redacted["week"]
        )
        status, conflict = trusted_read(prior_revision)
        assert status == 409, conflict
        assert conflict["detail"]["code"] == "viewer_players_unavailable"
        assert "revision changed" in conflict["detail"]["message"]
        assert "players" not in conflict

        assert _request("GET", viewer + "/public-comparison-players")[0] == 422
        assert _request("GET", viewer + "/players")[1] == unbound
        assert _dump(db) == before_viewer

    with ApiServer(database_url=url) as reopened:
        again = f"{reopened.base_url}/viewer/runs/{escaped_run}/public-comparison-players?" + urlencode({
            "expected_saved_revision_id": revision,
        })
        assert _request("GET", again) == (200, redacted)
        context_url = f"{reopened.base_url}/viewer/runs/{escaped_run}/official-context"
        assert _request("GET", context_url) == (200, context)


def test_public_comparison_wire_ignores_future_internal_roster_and_player_fields(monkeypatch):
    import asyncio
    import json

    from fastapi import FastAPI

    from beta_engine.api.routers import viewer_people
    from beta_engine.application.viewer_people_read_model import ViewerPlayer, ViewerPlayers

    class FuturePlayer(ViewerPlayer):
        training_diagnosis: str

    class FutureRoster(ViewerPlayers):
        players: tuple[FuturePlayer, ...]
        internal_batch_reference: str

    future = FutureRoster(
        product_run_id="probe",
        viewer_branch_id="saved-view",
        season_index=2,
        week=4,
        player_count=1,
        active_player_count=1,
        retired_player_count=0,
        players=(
            FuturePlayer(
                player_id="p1",
                name="Synthetic Player",
                country_code="CZE",
                age=20,
                status="active",
                identity_source="initial_world",
                current_ovr=130,
                potential_ovr=170,
                current_form=132,
                match_sharpness=77,
                long_term_fatigue=23,
                training_diagnosis="internal-value-1",
            ),
        ),
        internal_batch_reference="internal-value-2",
    )
    observed = []

    def fixture(**kwargs):
        observed.append((kwargs["product_run_id"], kwargs["expected_saved_revision_id"]))
        return future

    app = FastAPI()
    app.include_router(viewer_people.router)
    app.dependency_overrides[viewer_people.get_runtime] = lambda: None
    monkeypatch.setattr(viewer_people, "_resolve_people", fixture)
    # Exercise FastAPI's registered response model without adding an HTTPX
    # dependency to the locked backend environment.
    async def request_public_roster():
        messages = []

        async def receive():
            return {"type": "http.request", "body": b"", "more_body": False}

        async def send(message):
            messages.append(message)

        await app(
            {
                "type": "http",
                "method": "GET",
                "path": "/viewer/runs/probe/public-comparison-players",
                "query_string": b"expected_saved_revision_id=signed-42",
                "headers": [],
                "scheme": "http",
                "http_version": "1.1",
            },
            receive,
            send,
        )
        return messages

    start, body = asyncio.run(request_public_roster())
    assert start["status"] == 200
    assert observed == [("probe", "signed-42")]
    assert json.loads(body["body"]) == {
        "schema_version": "viewer_players.v1",
        "product_run_id": "probe",
        "viewer_branch_id": "saved-view",
        "season_index": 2,
        "week": 4,
        "player_count": 1,
        "active_player_count": 1,
        "retired_player_count": 0,
        "players": [{
            "player_id": "p1",
            "name": "Synthetic Player",
            "country_code": "CZE",
            "age": 20,
            "status": "active",
            "identity_source": "initial_world",
            "tour_entry_season_index": None,
            "tour_entry_week": None,
            "current_ovr": None,
            "potential_ovr": None,
            "current_form": None,
            "match_sharpness": None,
            "long_term_fatigue": None,
        }],
    }


@pytest.mark.parametrize("route", ["players", "public-comparison-players", "countries"])
@pytest.mark.parametrize("error,expected", [(ValueError, 409), (KeyError, 404)])
def test_public_people_errors_do_not_echo_internal_saved_values(monkeypatch, route, error, expected):
    from fastapi import HTTPException

    from beta_engine.api.routers import viewer_people

    def invalid_saved_value(**_kwargs):
        raise error("not-public/synthetic-saved-field-value")

    monkeypatch.setattr(viewer_people, "_resolve_people", invalid_saved_value)
    endpoint, args = {
        "players": (viewer_people.get_viewer_players, ("probe", None)),
        "public-comparison-players": (
            viewer_people.get_viewer_public_comparison_players, ("probe", None, "revision"),
        ),
        "countries": (viewer_people.get_viewer_countries, ("probe", None)),
    }[route]
    with pytest.raises(HTTPException) as exc:
        endpoint(*args)
    assert exc.value.status_code == expected
    assert exc.value.detail["code"] == (
        "viewer_countries_unavailable" if route == "countries" else "viewer_players_unavailable"
    )
    assert "not-public" not in exc.value.detail["message"]
