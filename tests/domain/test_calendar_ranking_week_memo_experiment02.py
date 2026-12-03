"""Local week memo must never bypass exact clock validation or cross calls."""
import pytest
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingWeek, _ordinal_lookup, calculate_calendar_official_ranking,
)
from test_calendar_ranking_zeros_experiment02 import inputs, week

pytestmark = pytest.mark.pr_critical


@pytest.mark.parametrize('bad', [True, False, 1.0, '1', None, [], -1])
def test_primed_memo_rejects_malformed_week(bad):
    clock = RunCalendar(7, 3, 2030, 2)
    ordinal = _ordinal_lookup(clock)
    assert ordinal(week(1)) == 0
    invalid = CalendarRankingWeek.model_construct(season_index=0, week=bad)
    with pytest.raises(ValueError) as original:
        clock.ordinal(0, bad)
    with pytest.raises(ValueError) as cached:
        ordinal(invalid)
    assert str(original.value) == str(cached.value)


def test_scope_and_horizon_are_not_shared():
    a = _ordinal_lookup(RunCalendar(7, 3, 2030, 2))
    b = _ordinal_lookup(RunCalendar(52, 1, 2030, 2))
    c = _ordinal_lookup(RunCalendar(7, 3, 2030, 1))
    target = CalendarRankingWeek(season_index=1, week=1)
    assert a(target) == 7
    assert b(target) == 52
    with pytest.raises(ValueError, match='outside the Run horizon'):
        c(target)


def test_cache_cap_and_no_failure_memo(monkeypatch):
    clock = RunCalendar(52, 1, 2030, 100)
    original = RunCalendar.ordinal
    calls = []
    def counted(self, season, number):
        calls.append((season, number))
        return original(self, season, number)
    monkeypatch.setattr(RunCalendar, 'ordinal', counted)
    ordinal = _ordinal_lookup(clock)
    for i in range(4097):
        assert ordinal(CalendarRankingWeek(season_index=i // 52, week=i % 52 + 1)) == i
    assert len(calls) == 4097
    assert ordinal(week(1)) == 0
    assert len(calls) == 4097
    assert ordinal(CalendarRankingWeek(season_index=4096 // 52, week=4096 % 52 + 1)) == 4096
    assert len(calls) == 4098
    for _ in range(2):
        with pytest.raises(ValueError):
            ordinal(week(53))
    assert len(calls) == 4100


def test_previous_corruption_still_rejected():
    kw = inputs()
    snapshot = calculate_calendar_official_ranking(**kw)
    row = snapshot.rows[0].model_copy(update={'points': 999999})
    corrupt = snapshot.model_copy(update={'rows': (row, *snapshot.rows[1:])})
    with pytest.raises(ValueError, match='points do not equal counted results'):
        calculate_calendar_official_ranking(**(kw | {'week': week(6), 'previous': corrupt}))
