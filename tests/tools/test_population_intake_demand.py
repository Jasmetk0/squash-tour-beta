"""Capacity tests on synthetic populations, independent of Entry and draws."""

import json
from collections import Counter
from itertools import product

import pytest

from beta_engine.domain.calendar.run_calendar import RunCalendar
from tools.population_intake.demand import Demand, analyse, read_demands

CLOCK = RunCalendar(61, 37, 2030, 2)
ROW = {"season_index": 0, "week": 1, "tournament": "A", "category": "sample", "places": 2}


def _read(tmp_path, rows):
    path = tmp_path / "demand.json"
    path.write_text(json.dumps(rows), encoding="utf-8")
    return read_demands(path, CLOCK)


def test_same_tournament_can_recur_at_season_boundary(tmp_path):
    previous = {**ROW, "week": 61}
    following = {**ROW, "season_index": 1}
    events = _read(tmp_path, [following, previous])
    assert events == (Demand(**previous), Demand(**following))
    with pytest.raises(ValueError, match="one simultaneous week"):
        analyse(events, Counter())
    with pytest.raises(ValueError, match="Duplicate tournament"):
        _read(tmp_path, [ROW, {**ROW, "category": "other"}])


@pytest.mark.parametrize("change", [
    {"season_index": -1}, {"season_index": 2}, {"week": 0}, {"week": 62},
    {"places": True}, {"places": 0}, {"week": "1"}, {"min_age": -1},
    {"min_age": 18, "max_age": 17}, {"category": ""}, {"tournament": " A"},
    {"region": " "}, {"region": 12}, {"extra": True},
])
def test_invalid_demand_rejected(tmp_path, change):
    with pytest.raises(ValueError):
        _read(tmp_path, [{**ROW, **change}])


def test_malformed_input(tmp_path):
    with pytest.raises(TypeError, match="JSON list"):
        _read(tmp_path, ROW)
    path = tmp_path / "duplicate.json"
    path.write_text('[{"places":2,"places":3}]', encoding="utf-8")
    with pytest.raises(ValueError, match="Duplicate field"):
        read_demands(path, CLOCK)


def test_empty_and_invalid_supply(tmp_path):
    assert analyse(_read(tmp_path, []), Counter()) == {
        "events": [], "categories": [], "joint": {"places": 0, "fillable": 0, "shortfall": 0},
    }
    assert analyse([Demand(**ROW)], Counter())["joint"]["shortfall"] == 2
    with pytest.raises(ValueError, match="nonnegative"):
        analyse([Demand(**ROW)], Counter({(17, "west"): -1}))


def test_overlapping_age_and_region_shortages_are_joint_not_additive(tmp_path):
    events = _read(tmp_path, [
        {**ROW, "min_age": 15, "max_age": 18},
        {**ROW, "tournament": "B", "region": "west"},
        {**ROW, "tournament": "C", "category": "other", "max_age": 15},
    ])
    supply = Counter({(15, "west"): 2, (18, "east"): 1, (19, "east"): 100})
    report = analyse(events, supply)
    assert [row["shortfall"] for row in report["events"]] == [0, 0, 0]
    assert report["categories"] == [
        {"category": "other", "places": 2, "fillable": 2, "shortfall": 0},
        {"category": "sample", "places": 4, "fillable": 3, "shortfall": 1},
    ]
    assert report["joint"] == {"places": 6, "fillable": 3, "shortfall": 3}
    assert json.loads(json.dumps(report)) == report
    assert analyse(reversed(events), Counter(dict(reversed(supply.items())))) == report


def test_flexible_event_can_release_a_group_to_a_restricted_event():
    events = [Demand(**ROW), Demand(**{**ROW, "tournament": "B"}, region="west")]
    supply = Counter({(15, "west"): 2, (15, "east"): 2})
    assert analyse(events, supply)["joint"]["fillable"] == 4
    assert supply == {(15, "west"): 2, (15, "east"): 2}


def test_joint_capacity_matches_exhaustive_distinct_assignments():
    events = [
        Demand(**ROW, max_age=17),
        Demand(**{**ROW, "tournament": "B"}, region="west"),
        Demand(**{**ROW, "tournament": "C", "places": 1}, min_age=18),
    ]
    eligible = {
        (15, "west"): (None, "A", "B"),
        (15, "east"): (None, "A"),
        (18, "west"): (None, "B", "C"),
        (18, "east"): (None, "C"),
    }
    for counts in product(range(3), repeat=len(eligible)):
        supply = Counter(dict(zip(eligible, counts)))
        assignments = product(*(eligible[group] for group in supply.elements()))
        expected = max(
            len(row) - row.count(None) for row in assignments
            if row.count("A") <= 2 and row.count("B") <= 2 and row.count("C") <= 1
        )
        assert analyse(events, supply)["joint"]["fillable"] == expected
