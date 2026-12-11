"""Real SQLite evidence for same-week W52 awards and the cross-week adoption boundary."""

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_calendar_tour_flow import command, execute, inspect, save_tour, setup, tour_url
from tests.api.test_native_canonical_knockout import authored_source, fax_source
from tests.api.test_native_canonical_knockout_turn_pro_v87 import _v87
from tests.api.test_player_generation_calendar_gate import _dump
from tests.api.test_saved_revision_history_api import ApiServer, _request


def saved_draw(database_url, fax_source, monkeypatch, *, end_week):
    _v87(monkeypatch, min_age=26, max_age=30)
    with ApiServer(database_url=database_url) as server:
        repo, _ = setup(server, RunCalendar(52, 1, 2000, 3), count=40)
        plan = authored_source(
            server, repo, fax_source, 24, ranked=True, play_week=5, end_week=end_week,
        )
        event = plan.source.source_event
        assert (event.start_season_week, event.end_season_week) == (5, end_week)
        assert plan.calendar.weeks_per_year == 52
        assert repo.verify_branch_saved_revision_hash(revision_id=plan.source_saved_revision_id)
        return plan


def adopt(view, plan):
    assert view["saved"] and view["saved_head_revision_id"] == plan.source_saved_revision_id
    assert view["run_calendar"]["weeks_per_year"] == 52
    return command(
        view, "adopt-saved-draw", name="w52-canonical-adoption",
        data={
            "season": "2000/2001",
            "event_id": plan.source.draw.event_id,
            "source_plan_fingerprint": plan.fingerprint,
            "schedule": {"qualification": [1, 2], "main": [4, 5, 6, 7, 8]},
        },
    )


def play_to_ranking(server, plan):
    edition = plan.source.draw.event_id
    execute(server, adopt(inspect(server), plan))
    save_tour(server)
    for week in (3, 4, 5):
        execute(server, command(inspect(server), "transition", name=f"w52-advance-{week}"))
        save_tour(server)
    assert inspect(server)["state"]["week"]["week"] == 5
    for slot in (1, 2, 4, 5, 6, 7, 8):
        view = inspect(server)
        assert view["next_slot"]["number"] == slot, view["next_slot"]
        execute(server, command(view, "next-slot", name=f"w52-slot-{slot}"))
        save_tour(server)

    view = inspect(server)
    assert view["next_slot"] is None
    evidence = view["edition_evidence"][edition]
    assert len({match["match_id"] for match in evidence["matches"]}) == 35
    table = plan.source.source_event.ranking_points_table
    assert sum(row["qualification_points"] == table["qualification_winner"]
               for row in evidence["results"]) == 4
    assert max(row["main_points"] for row in evidence["results"]) == table["champion"]
    points = {row["player_id"]: (row["main_points"], row["qualification_points"])
              for row in evidence["results"]}
    assert len(points) == 36

    prior = view["state"]["rankings"][-1]
    assert all(not row["counted_results"] for row in prior["rows"])
    execute(server, command(view, "confirm-result", name="w52-confirm", edition_id=edition))
    assert inspect(server)["state"]["rankings"][-1] == prior
    save_tour(server)
    execute(server, command(inspect(server), "transition", name="w52-publish"))
    saved = save_tour(server)
    view = inspect(server)
    assert view["state"]["week"]["week"] == 6
    rows = {row["player_id"]: row for row in view["state"]["rankings"][-1]["rows"]}
    assert points.keys() <= rows.keys()
    for player, (main, qualification) in points.items():
        row = rows[player]
        [counted] = row["counted_results"]
        assert counted["edition_id"] == edition
        assert (counted["main_points"], counted["qualification_points"]) == (main, qualification)
        assert counted["completed_week"] == {"season_index": 0, "week": 5}
        assert counted["first_publication_week"] == {"season_index": 0, "week": 6}
        assert counted["validity_weeks"] == 52
        assert row["points"] == main + qualification
    return saved["revision_id"], view


@pytest.mark.pr_critical
def test_same_week_ranked_q_main_publishes_once_on_w52_after_restart(tmp_path, fax_source, monkeypatch):
    database_url = f"sqlite:///{tmp_path / 'w52-ranked.sqlite3'}"
    plan = saved_draw(database_url, fax_source, monkeypatch, end_week=5)
    edition = plan.source.draw.event_id
    with ApiServer(database_url=database_url) as server:
        head, published = play_to_ranking(server, plan)
        repo = server.app.state.runtime.repository
        assert repo.verify_branch_saved_revision_hash(revision_id=head)
        print(f"W52 source={plan.source_fingerprint} source_head={plan.source_saved_revision_id} "
              f"published_head={head} actual_match_count=35")
    with ApiServer(database_url=database_url) as server:
        view = inspect(server)
        assert view["saved"] and view["saved_head_revision_id"] == head
        assert view["state"]["rankings"] == published["state"]["rankings"]
        assert view["edition_evidence"][edition] == published["edition_evidence"][edition]
        execute(server, command(view, "transition", name="w52-after-publication"))
        save_tour(server)
        subsequent = inspect(server)["state"]["rankings"][-1]["rows"]
        already_counted = {row["player_id"] for row in published["state"]["rankings"][-1]["rows"]
                           if row["counted_results"]}
        for row in subsequent:
            assert sum(r["edition_id"] == edition for r in row["counted_results"]) == (
                1 if row["player_id"] in already_counted else 0
            )


@pytest.mark.pr_critical
def test_w52_ranked_q_week5_main_week6_is_rejected_without_state_change(
    tmp_path, fax_source, monkeypatch,
):
    path = tmp_path / "w52-cross-week.sqlite3"
    database_url = f"sqlite:///{path}"
    plan = saved_draw(database_url, fax_source, monkeypatch, end_week=6)
    with ApiServer(database_url=database_url) as server:
        view = inspect(server)
        before = _dump(path)
        status, response = _request(
            "POST", tour_url(server) + "/preview", adopt(view, plan),
        )
        assert status == 409, response
        assert "multi-week execution is not yet supported" in response["detail"]["message"]
        assert inspect(server) == view
        assert _dump(path) == before
