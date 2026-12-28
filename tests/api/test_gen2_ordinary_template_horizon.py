"""A 27-season parentless native career can own a complete template roster."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_gen2_ordinary_template_best_n import _assert_best_fifteen, _play_segment, _replay_from_root
from tests.api.test_gen2_ordinary_template_package import (
    EVENT, SMALL, _create, _draw, _entry, _inspect, _play, _published_results,
    _request, _selection, _source,
)
from tests.domain.test_ordinary_edition_template import award_template
from tests.support.gen2_http import call

pytestmark = pytest.mark.smoke
HORIZON = RunCalendar.earth_default(start_year=2030, season_count=27)


def _roster():
    original = award_template(SMALL)
    champion, *remaining = original.main_awards
    revised = original.model_copy(update={
        "revision": 2, "main_awards": (champion.model_copy(update={"points": 111}), *remaining),
    })
    episodes = []
    for season in range(HORIZON.season_count):
        for order, week in enumerate((9, 17), 1):
            eid = EVENT if (season, order) == (0, 1) else f"synthetic-template-year-{season+1:02}-{order}"
            source = _source(HORIZON, SMALL, event=eid, season=season, week=week)
            episodes.append(_selection(source, award_template=original if season < 14 else revised))
    return _request(*episodes, clock=HORIZON)


def test_native_w52_27_season_roster_can_create_restart_and_play_without_early_entry(tmp_path):
    request = _roster()
    career = _create(tmp_path, request)
    assert career.opening["calendar"] == HORIZON.to_metadata()
    compiled = career.opening["edition_package"]["editions"]
    assert [row["edition_id"] for row in compiled] == [e.source.edition_id for e in request.editions]
    assert len({row["edition_fingerprint"] for row in compiled}) == 54

    schedule = request.editions[0].source.schedule
    with career.serve() as tour:
        _entry(tour)
        assert [row["edition_id"] for row in tour.view()["entry_portfolio"]["edition_lists"]] == [EVENT]
        drawn = _draw(tour)
        native = drawn["state"]["editions"]
        assert len(native) == 54
        active, = [e for e in native if e.get("canonical_binding") is not None]
        assert active["edition"]["edition_id"] == EVENT
        future, = [e for e in native if e["edition"]["edition_id"] == "synthetic-template-year-27-2"]
        assert future["edition"]["week"]["season_index"] == 26
        assert future["edition"]["point_table"]["champion"] == 111
        assert future.get("draw") is None
        tour.step("transition", "open-q")
        tour.save()
        _play(tour, schedule.qualification)
        tour.step("transition", "open-main")
        middle = tour.save()
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == middle["saved_head_revision_id"]
        main = _play(tour, schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        past = tour.save()
    rallies = _published_results(past, main)
    assert career.audit()["head"] == past["saved_head_revision_id"]
    _inspect(career, career.source, request, past, active["canonical_binding"], edition_ids=(EVENT,))
    print(f"W52 synthetic horizon=27 scheduled_editions=54 played_editions=1 "
          f"matches=11 rallies={rallies} saved_selection=54 replay=1")


def _check_second_season_ranking(view, scheduled, matches):
    cut, counted = _assert_best_fifteen(view, scheduled, matches, clock=HORIZON, target=104)
    assert not cut
    assert counted == {item.source.edition_id for serial, item in scheduled.items() if 52 < serial <= 104}


def _check_unopened_editions(view, completed):
    future = [row for row in view["state"]["editions"] if row["edition"]["edition_id"] not in completed]
    assert len(future) == 50 and all(row.get("canonical_binding") is None for row in future)
    last, = [row["edition"] for row in future if row["edition"]["edition_id"] == "synthetic-template-year-27-2"]
    assert last["week"]["season_index"] == 26 and last["point_table"]["champion"] == 111


def _check_completed_entry_lists(tour, view, completed):
    portfolio = view["entry_portfolio"]
    assert portfolio["edition_lists"] == [] and portfolio["past_editions"] == len(completed)
    revision = view["saved_head_revision_id"]
    page = call("GET", f"{tour.url}/entry-lists?expected_revision_id={revision}", 200)
    assert page["saved_head_revision_id"] == revision and page["next_before_edition_id"] is None
    assert page["total_count"] == len(page["editions"]) == len(completed)
    assert {row["edition_id"] for row in page["editions"]} == completed
    assert all(row["draw_outcome"] == "drawn" for row in page["editions"])


def test_native_w52_27_season_roster_retains_future_editions_after_two_full_seasons(tmp_path):
    request = _roster()
    career = _create(tmp_path, request)
    assert career.opening["calendar"] == HORIZON.to_metadata()
    scheduled = {
        item.source.schedule.main[-1].week.ordinal + 1: item for item in request.editions
    }
    assert len(scheduled) == 54

    first = _play_segment(career, request, 1, 53, career.root)
    second = _play_segment(career, request, 53, 105, first["saved_head_revision_id"])
    matches = set(first["matches"]) | set(second["matches"])
    assert len(first["matches"]) == len(second["matches"]) == 22
    assert len(matches) == 44
    completed = {item.source.edition_id for serial, item in scheduled.items() if serial <= 104}
    with career.serve() as tour:
        view = tour.view()
        assert view["saved_head_revision_id"] == second["saved_head_revision_id"]
        assert view["tour_fingerprint"] == second["tour_fingerprint"]
        assert not view.get("pending_auto_entry")
        _check_completed_entry_lists(tour, view, completed)
        _check_second_season_ranking(view, scheduled, matches)
        _check_unopened_editions(view, completed)
    _replay_from_root(career, second)
    print("W52 synthetic horizon=27 scheduled_editions=54 seasons_completed=2 opened=S3W1 "
          "played_editions=4 matches=44 unopened_editions=50 replay=1")
