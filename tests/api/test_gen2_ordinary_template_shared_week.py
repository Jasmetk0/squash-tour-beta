"""An ordinary template keeps Q to Main feeder order inside one native week."""
import pytest

from beta_engine.domain.tournaments.knockout_run_schedule import KnockoutRoundPosition, KnockoutRunSchedule
from tests.api.test_gen2_ordinary_template_package import (
    CLOCK, EVENT, SMALL, _create, _draw, _entry, _inspect, _play, _published_results,
    _request, _selection, _source,
)

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize("split_q", [False, True], ids=("one-week", "q-closes-on-main-week"))
def test_native_template_plays_qualification_before_main_in_shared_week(tmp_path, split_q):
    source = _source(CLOCK, SMALL)
    q1, q2 = source.schedule.qualification
    week = source.schedule.main[0].week if split_q else q1.week
    q2 = KnockoutRoundPosition(week=week, slot=1 if split_q else 2)
    schedule = KnockoutRunSchedule(
        calendar=CLOCK, qualification=(q1, q2),
        main=tuple(KnockoutRoundPosition(week=week, slot=q2.slot + n) for n in range(1, 4)),
    )
    request = _request(_selection(source.model_copy(update={"schedule": schedule})))
    career = _create(tmp_path, request)
    with career.serve() as tour:
        _entry(tour)
        drawn = _draw(tour)
        tour.step("transition", "open-qualification")
        tour.save()
        qual = _play(tour, (q1,))
        if split_q:
            tour.step("transition", "open-shared-week")
            tour.save()
        qual.extend(_play(tour, (q2,)))
        between = tour.view()
        assert between["next_slot"]["number"] == schedule.main[0].slot
    with career.serve() as tour:
        assert tour.view()["saved_head_revision_id"] == between["saved_head_revision_id"]
        main = _play(tour, schedule.main)
        tour.step("confirm-result", "confirm-open", edition_id=EVENT)
        tour.save()
        tour.step("transition", "publish-open")
        published = tour.save()
    assert [len(r) for r in qual] == [4, 2]
    assert len({mid for round_matches in qual + main for mid in round_matches}) == 11
    rallies = _published_results(published, main)
    assert career.audit()["head"] == published["saved_head_revision_id"]
    row, = drawn["state"]["editions"]
    _inspect(career, career.source, request, published, row["canonical_binding"])
    print(f"W52 rounds Q=W{q1.week.week}/W{q2.week.week} Main=W{week.week} "
          f"matches=11 rallies={rallies} replay=1")
