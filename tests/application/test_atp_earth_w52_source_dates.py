"""Original ATP intervals and GS Main days have independent, inclusive boundaries."""
from datetime import date

import pytest

from scripts import atp_earth_w52_source_dates as days
from scripts import check_atp_earth_w52_acceptance as check

pytestmark = pytest.mark.smoke


@pytest.mark.parametrize(("start", "weeks", "expected"), [
    ("2030-01-20", [4], (1, 0, 1, 0)),
    ("2030-01-21", [4], (0, 0, 0, 0)),
    ("2030-01-20", [3, 4], (1, 1, 0, 0)),
    ("2030-01-21", [3], (0, 1, 0, 1)),
])
def test_shared_days_and_weeks_are_distinct(start, weeks, expected):
    rows = [{"year": 2030, "weeks": [2, 3], "id": "a"}, {"year": 2030, "weeks": weeks, "id": "b"}]
    dates = {
        "a": {"start": "2030-01-07", "end": "2030-01-20", "flags": []},
        "b": {"start": start, "end": "2030-01-26", "flags": ["compressed_boundary_iso_week"]},
    }
    result = days._season(rows, dates, 2030)
    assert result["compressed_intervals"] == 1
    assert (result["pairs_sharing_source_days"], result["pairs_sharing_projected_weeks"],
            result["pairs_only_in_source_dates"], result["pairs_only_in_projection"]) == expected


def test_a_two_week_projection_does_not_prove_a_full_fourteen_day_main():
    weeks = {"year": 2030, "weeks": [2, 3]}
    exact = {"id": "a", "start": date.fromisocalendar(2030, 2, 1).isoformat(),
             "end": date.fromisocalendar(2030, 3, 7).isoformat(), "flags": []}
    assert days._complete_main(weeks, exact) == {k: v for k, v in exact.items() if k != "flags"}
    for change in ({"start": "2030-01-08"}, {"end": "2030-01-19"}, {"flags": ["review"]}):
        with pytest.raises(ValueError, match="two projected weeks"):
            days._complete_main(weeks, {**exact, **change})


def test_projected_weeks_do_not_replace_atp_source_dates_and_flags():
    intervals = []
    calendar = check._read(check.ROOT / "calendar.json", check.ATP_SHA)
    rows = list(check._atp_rows(calendar, originals=intervals))
    assert len(rows) == len(intervals) == 130
    days.verify_atp_dates(reversed(intervals))
    boundary, = [r for r in intervals if r["flags"]]
    for change in ({"flags": []}, {"end": boundary["start"]}):
        with pytest.raises(ValueError, match="original ATP dates"):
            days.verify_atp_dates({**r, **change} if r is boundary else r for r in intervals)
    with pytest.raises(ValueError, match="coverage"):
        days.compare_source_days(rows, [*intervals, boundary])
