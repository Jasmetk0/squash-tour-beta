"""Ranking zero index preserves scope, age, ordering, and Best N."""
import pytest
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarDisciplinaryZero, CalendarRankingPlayer, CalendarRankingResult,
    CalendarRankingWeek, calculate_calendar_official_ranking,
    load_calendar_official_ranking_candidate,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy

pytestmark = pytest.mark.pr_critical


def week(n):
    return CalendarRankingWeek(season_index=0, week=n)


def zero(zid, player='a', effective=4, duration=3, **updates):
    data = dict(zero_id=zid, run_id='r', branch_id='b', player_id=player,
                source_fingerprint=zid, effective_week=week(effective), duration_weeks=duration)
    return CalendarDisciplinaryZero(**(data | updates))


def inputs():
    players = tuple(CalendarRankingPlayer(player_id=pid, tie_break_token=pid,
                    tour_entry_week=week(entry), retired=retired)
                    for pid, entry, retired in [('a', 1, False), ('b', 1, False),
                                                ('retired', 1, True), ('new', 5, False)])
    results = tuple(CalendarRankingResult(edition_id=f'e{i}', player_id=pid,
                    source_fingerprint=f'{pid}-{i}', completed_week=week(2),
                    first_publication_week=week(3), main_points=points)
                    for pid in ('a', 'b') for i, points in enumerate((100, 50, 25)))
    return dict(run_id='r', branch_id='b', run_calendar=RunCalendar(7, 3, 2030, 2),
                week=week(5), policy=OfficialRankingPolicy(policy_id='p', best_n=2),
                players=players, results=results)


def test_active_zero_order_and_cap_and_expiry():
    kw = inputs()
    zeros = (zero('z2'), zero('z1', effective=5), zero('expired', effective=3, duration=2),
             zero('ret', player='retired'), zero('new', player='new'))
    snapshot = calculate_calendar_official_ranking(**kw, disciplinary_zeros=zeros)
    assert [(r.player_id, r.points) for r in snapshot.rows] == [('b', 150), ('a', 0)]
    assert [z.zero_id for z in snapshot.rows[1].disciplinary_zeros] == ['z1', 'z2']
    assert snapshot.rows[1].counted_results == ()
    reordered = calculate_calendar_official_ranking(**(kw | {'players': tuple(reversed(kw['players']))}),
                                                     disciplinary_zeros=tuple(reversed(zeros)))
    assert reordered.model_dump_json() == snapshot.model_dump_json()
    recovered = load_calendar_official_ranking_candidate(snapshot.model_dump_json(),
        expected_fingerprint=snapshot.fingerprint, run_id='r', branch_id='b',
        week=kw['week'], run_calendar=kw['run_calendar'])
    assert recovered == snapshot


def test_no_zero_and_one_zero():
    kw = inputs()
    plain = calculate_calendar_official_ranking(**kw)
    assert [r.points for r in plain.rows] == [150, 150]
    one = calculate_calendar_official_ranking(**kw, disciplinary_zeros=(zero('z'),))
    assert [(r.player_id, r.points) for r in one.rows] == [('b', 150), ('a', 100)]


@pytest.mark.parametrize('pid', ['a', 'retired', 'new'])
def test_future_zero_rejected_even_for_unclassified_player(pid):
    with pytest.raises(ValueError, match='Future disciplinary zero'):
        calculate_calendar_official_ranking(**inputs(), disciplinary_zeros=(zero('future', player=pid, effective=6),))


@pytest.mark.parametrize('zeros, message', [
    ((zero('x'), zero('x', player='b')), 'Duplicate disciplinary zero identity'),
    ((zero('x', player='unknown'),), 'foreign scope or unknown player'),
    ((zero('x', run_id='other'),), 'foreign scope or unknown player'),
    ((zero('x', branch_id='other'),), 'foreign scope or unknown player'),
    ((zero('x', effective=8),), 'season_week must be between'),
    ((zero('x', effective_week=CalendarRankingWeek(season_index=2, week=1)),), 'outside the Run horizon'),
])
def test_invalid_zero_rejected(zeros, message):
    with pytest.raises(ValueError, match=message):
        calculate_calendar_official_ranking(**inputs(), disciplinary_zeros=zeros)


def test_empty_population_rejects_nonempty_zeros():
    kw = inputs() | {'players': (), 'results': ()}
    assert calculate_calendar_official_ranking(**kw).rows == ()
    with pytest.raises(ValueError, match='foreign scope or unknown player'):
        calculate_calendar_official_ranking(**kw, disciplinary_zeros=(zero('x'),))
