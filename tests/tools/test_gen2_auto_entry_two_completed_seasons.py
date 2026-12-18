import json

from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.experiment_gen2.native_entry_portfolio import (
    CONCRETE_AVAILABILITY, SCOPE, EntryPortfolio, PortfolioEdition,
)
from tests.support.gen2_native import NativeScenario
from tools.gen2_controlled_bench.auto_entry_two_completed_seasons import HORIZON, WIDTH, cases, only_editions


def test_two_completed_seasons_use_stamped_approved_calendar_and_disjoint_shared_slots():
    clock = RunCalendar.from_metadata(NativeScenario(seasons=HORIZON).calendar)
    plans = cases()
    editions = []
    assert len(plans) == len(only_editions(plans)) == 8
    for case in plans:
        fields = case.product_spec(clock).model_dump(mode="json")
        fields.update(schema_version=SCOPE, decision_slots_per_week=2, site_id="generated-common-site",
                      availability_policy=CONCRETE_AVAILABILITY)
        edition = PortfolioEdition.model_validate_json(json.dumps(fields))
        editions.append(edition)
        assert clock.season_count == 3
        assert edition.week.ordinal == WIDTH * case.season_index + case.play_week - 1
        assert edition.dates()["main_close"].ordinal == WIDTH * case.season_index + case.main_open
        assert edition.dates()["final_commitment"].ordinal == WIDTH * case.season_index + case.main_open + 1
        assert edition.forecast_policy is None
    portfolio = EntryPortfolio(tuple(editions))
    assert len(portfolio.editions) == 8
    for season in range(2):
        for week in (9, 52):
            pair = [x for x in plans if (x.season_index, x.play_week) == (season, week)]
            assert len(pair) == 2 and set(pair[0].slots).isdisjoint(pair[1].slots)
            assert set(pair[0].slots + pair[1].slots) == set(range(1, 9))
            assert sum(sum(x.rounds) for x in pair) == 15


def test_large_horizon_is_supported_exactly_at_existing_portfolio_limit():
    from tools.gen2_controlled_bench.auto_entry_two_completed_seasons import CONCRETE

    clock = RunCalendar.from_metadata(NativeScenario(seasons=HORIZON).calendar)
    plans = cases(24)
    editions = []
    assert len(plans) == len(only_editions(plans)) == 24
    for case in plans:
        payload = case.product_spec(clock).model_dump(mode="json")
        payload.update(schema_version=SCOPE, decision_slots_per_week=2, site_id="generated-common-site",
                       availability_policy=CONCRETE)
        editions.append(PortfolioEdition.model_validate_json(json.dumps(payload)))
    assert len(EntryPortfolio(tuple(editions)).editions) == 24
    assert sum(sum(plan.rounds) for plan in plans) == 180
    assert {(plan.season_index, plan.play_week) for plan in plans} == {
        (season, week) for season in range(2) for week in (9, 16, 23, 30, 41, 52)
    }
