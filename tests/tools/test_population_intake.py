"""Cross-check the reduced experiment against native plans, dates and lifecycle boundaries."""

import json
from collections import Counter

import pytest

from beta_engine.core.numerics_v3 import VERSION as MATH
from beta_engine.core.sport_arithmetic import selected
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.players.sport_rng_v3 import VERSION, world_stream
from beta_engine.domain.saved_run_package_component import load_saved_run_package_state
from beta_engine.experiment_gen2 import native_cohorts, native_creation
from tools.population_intake.__main__ import main
from tools.population_intake.demand import Demand
from tools.population_intake.projection import Population, project
from tools.population_intake.schedule import Schedule, countries


def _request(seed=3136, **kwargs):
    return native_creation.RunCalendarInitialPoolPreviewRequest(
        world_package_id="official_fax_world", target_pool_size=24, seed=seed, **kwargs,
    )


@pytest.mark.parametrize("width, offset, seed, target", [
    (52, 1, 3136, 200), (61, 37, 5267, 200), (80, 80, 34, 20), (1, 1, 99, 2),
])
def test_every_fast_identity_matches_native_plan_including_week_one(width, offset, seed, target):
    clock = RunCalendar(width, offset, 2030, 2)
    opening, _ = native_creation._prepare("Control", clock, _request(seed), None,
                                          weekly_rng=VERSION, numerics=MATH)
    world = opening.world
    packages = load_saved_run_package_state(opening.payload, run_id=world.run_id, branch_id=world.branch_id)
    with selected(world_stream(world)):
        plan = Schedule(opening, countries(opening), target)
        full = native_cohorts._builder(world, packages, target)
        seen = {p.player_id for p in world.players}
        for season in range(clock.season_count):
            annual = full(clock=clock, season_index=season)
            assert plan.volumes(season) == annual.week_counts
            fast = Counter()
            for week, volume in enumerate(plan.volumes(season), 1):
                pos = clock.season_to_calendar(season, week)
                for row in plan.arrivals(season, week, volume):
                    assert row.player_id not in seen
                    seen.add(row.player_id)
                    fast[row.player_id, row.country, pos.calendar_year - 15, pos.year_week] += 1
            assert fast == Counter((r.prospect_id, r.country_code, r.birth_year, r.birth_year_week)
                                   for r in annual.records)


@pytest.mark.parametrize("width, offset, seed, second", [(52, 1, 3136, 6), (61, 37, 5267, 4)])
def test_omission_does_not_shift_births_or_change_later_cohorts(width, offset, seed, second):
    clock = RunCalendar(width, offset, 2030, 2)
    scenario = _request(seed)
    demands = [Demand(season_index=0, week=1, tournament="A", category="Example", places=27)]
    full = project(clock, scenario, target=200, demands=demands)
    old = project(clock, scenario, target=200, skip_opening=True, demands=demands)
    assert full["initial"] == old["initial"]
    assert full["seasons"][0]["weekly"][:2] == [[1, 3, 0, 27], [2, second, 0, 27 + second]]
    assert old["seasons"][0]["weekly"][:2] == [[1, 0, 0, 24], [2, second, 0, 24 + second]]
    for report, gap in ((old, 3), (full, 0)):
        first = report["seasons"][0]
        assert first["omitted_opening"] == first["capacity"][0]["joint"]["shortfall"] == gap
        assert first["planned"] == first["admitted"] + gap
    assert old["seasons"][1]["admitted_sha256"] == full["seasons"][1]["admitted_sha256"]


def test_extinction_without_source_and_retirement_of_opening_cohort():
    clock = RunCalendar(4, 3, 2030, 32)
    generation = _request(min_age=45, max_age=45)
    empty = project(clock, generation)
    assert empty["weekly_rng"] == "logical-week.v2"
    assert empty["seasons"][0]["weekly"][0] == [1, 0, 0, 24]
    assert sum(s["retired"] for s in empty["seasons"][:2]) == 24
    assert all(s["active"] == 0 and not s["admitted"] for s in empty["seasons"][1:])
    report = project(clock, generation, target=12)
    seasons = report["seasons"]
    assert seasons[0]["weekly"][0][1] > 0
    assert seasons[31]["weekly"][0][2] == seasons[0]["weekly"][0][1]
    assert seasons[31]["retired"] == seasons[0]["admitted"]
    for s in seasons:
        assert sum(s["by_age"].values()) == s["active"] == sum(s["by_region"].values())
        assert all(15 <= age < report["automatic_retirement_age"] for age in s["by_age"])
        assert s["before"] + s["admitted"] - s["retired"] == s["active"]
        assert s["weekly"][-1][-1] == s["active"]


def test_retired_id_cannot_be_recycled():
    opening, _ = native_creation._prepare("Control", RunCalendar(3, 2, 2030, 2), _request(), None)
    world = opening.world
    pop = Population(world, {person.country_code: "Example" for person in world.players})
    pop.add("new", world.players[0].country_code, pop.retire_at - 1, 1)
    pop.advance(1)
    with pytest.raises(ValueError, match="Duplicate"):
        pop.add("new", world.players[0].country_code, 15, 2)


def test_cli_reproducibility_and_no_implicit_calibration(tmp_path, capsys):
    args = ["--world", "official_fax_world", "--weeks", "4", "--offset", "3",
            "--start", "2030", "--seasons", "3", "--pool", "24", "--seed", "99"]
    demand = tmp_path / "scenarios.json"
    demand.write_text('[{"season_index":2,"week":4,"category":"X","tournament":"E","places":100}]')
    args += ["--demand", str(demand)]
    for _ in range(2):
        assert main(args) == 0
        data = capsys.readouterr().out
        report = json.loads(data)
        assert report["seasons"][-1]["capacity"][0]["joint"]["shortfall"] >= 76
        if _ == 0:
            previous = data
        else:
            assert previous == data
    for extra in (["--skip-opening"], ["--target", "0"], ["--target", "2001"]):
        with pytest.raises(SystemExit) as exc:
            main(args + extra)
        assert exc.value.code == 2


def test_native_limit_stops_before_first_invalid_season(capsys):
    args = ["--world", "official_fax_world", "--weeks", "4", "--offset", "3",
            "--start", "2030", "--seasons", "200", "--pool", "24", "--seed", "99", "--target", "200"]
    assert main(args) == 2
    result = json.loads(capsys.readouterr().out)
    assert result["status"] == "native_annual_limit_exceeded"
    assert 0 < len(result["seasons"]) == result["first_unmodelled_season_index"] < 200
    assert all(s["planned"] <= 2000 for s in result["seasons"])


def test_unknown_region_is_not_a_shortage():
    with pytest.raises(ValueError, match="Unknown geographic region"):
        project(RunCalendar(4, 3, 2030, 2), _request(), demands=[
            Demand(season_index=0, week=1, tournament="Cup", category="Example", places=1, region="typo")
        ])


def test_offline_report_keeps_data_inert_and_preserves_large_seed():
    from tools.population_intake.report import render

    hostile = "</script><script>unexpected()</script>"
    seed = 2**63 - 1
    data = {"schema": "population_intake.study.v1", "generation": {"seed": seed}, "label": hostile}
    html = render(data)
    assert hostile not in html
    assert "default-src 'none'" in html
    payload = json.loads(html.split('id="study">')[1].split("</script>")[0])
    assert payload["label"] == hostile
    assert payload["generation"]["seed"] == str(seed)
    assert data["generation"]["seed"] == seed
    with pytest.raises(ValueError):
        render({"schema": "other"})
