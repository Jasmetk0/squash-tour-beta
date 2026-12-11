"""Reproduce the two native ATP Earth W52 adoption barriers using real HTTP and SQLite."""

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_calendar_tour_flow import command, inspect, setup, tour_url
from tests.api.test_native_canonical_knockout import authored_source, fax_source
from tests.api.test_native_canonical_knockout_turn_pro_v87 import _v87
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer, _request


@pytest.mark.pr_critical
@pytest.mark.parametrize(
    ("ranked", "end_week", "expected_error"),
    [
        pytest.param(True, 5, "Canonical Ranked awards require the existing 61-week ranking clock",
                     id="ranked-same-week"),
        pytest.param(False, 6, "multi-week execution is not yet supported",
                     id="qualification-W05-main-W06"),
    ],
)
def test_current_w52_adoption_barriers_keep_saved_draw_unchanged(
    tmp_path, fax_source, monkeypatch, ranked, end_week, expected_error,
):
    # Keep the second source unranked to reach its scheduling guard independently.
    _v87(monkeypatch, min_age=26, max_age=30)
    path = tmp_path / "w52-canonical.sqlite3"
    database_url = f"sqlite:///{path}"
    with ApiServer(database_url=database_url) as server:
        repo, _ = setup(server, RunCalendar(52, 1, 2000, 3), count=40)
        plan = authored_source(
            server, repo, fax_source, 24, ranked=ranked, play_week=5, end_week=end_week,
        )
        event = plan.source.source_event
        assert (event.start_season_week, event.end_season_week) == (5, end_week)
        assert plan.calendar.weeks_per_year == 52
        head = plan.source_saved_revision_id
        assert repo.verify_branch_saved_revision_hash(revision_id=head)
        source_fingerprint = plan.source_fingerprint

    with ApiServer(database_url=database_url) as server:
        view = inspect(server)
        assert view["saved"] and view["saved_head_revision_id"] == head
        assert view["run_calendar"]["weeks_per_year"] == 52
        before = _dump(path)
        status, response = _request(
            "POST", tour_url(server) + "/preview",
            command(
                view, "adopt-saved-draw", name="w52-canonical-preview",
                data={
                    "season": "2000/2001",
                    "event_id": plan.source.draw.event_id,
                    "source_plan_fingerprint": plan.fingerprint,
                    "schedule": {"qualification": [1, 2], "main": [4, 5, 6, 7, 8]},
                },
            ),
        )
        assert status == 409, response
        assert expected_error in response["detail"]["message"], response
        assert inspect(server) == view
        assert _dump(path) == before
        # The exact rejection and source are visible in the diagnostic CI log.
        print(f"W52 saved_head={head} source={source_fingerprint} {response['detail']['message']}")
