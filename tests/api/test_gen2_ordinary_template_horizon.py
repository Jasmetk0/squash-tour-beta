"""A 27-season parentless native career can own a complete template roster."""
import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tests.api.test_gen2_ordinary_template_package import (
    EVENT, SMALL, _create, _draw, _entry, _inspect, _play, _published_results,
    _request, _selection, _source,
)
from tests.domain.test_ordinary_edition_template import award_template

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
