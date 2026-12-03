"""Disciplinary zero indexing preserves existing validation and ordering."""
import pytest
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingWeek, CalendarRankingPlayer, CalendarDisciplinaryZero,
    calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy


@pytest.mark.parametrize("W", [52, 61, 80])
def test_grouped_zeros_keep_scope_and_order(W):
    def w(i):
        return CalendarRankingWeek(season_index=i//W, week=i%W+1)
    players = tuple(CalendarRankingPlayer(player_id=pid, tie_break_token=pid,
                                         tour_entry_week=w(0), retired=pid=="c")
                    for pid in ("a", "b", "c"))
    def z(i, pid, effective, duration):
        return CalendarDisciplinaryZero(zero_id=i, player_id=pid, run_id="r",
                                       branch_id="b", source_fingerprint="src",
                                       effective_week=w(effective), duration_weeks=duration)
    zeros = (z("z2", "a", W-1, 2), z("z1", "a", W-2, 4),
             z("expired", "b", W-3, 1), z("retired", "c", W-2, 4))
    kw = dict(run_id="r", branch_id="b", run_calendar=RunCalendar(W, 1, 2000, 3),
              policy=OfficialRankingPolicy(policy_id="best", best_n=15),
              players=players, results=(), week=w(W))
    a = calculate_calendar_official_ranking(**kw, disciplinary_zeros=zeros)
    b = calculate_calendar_official_ranking(**kw, disciplinary_zeros=zeros[::-1])
    assert a.model_dump_json() == b.model_dump_json()
    assert [x.zero_id for x in a.rows[0].disciplinary_zeros] == ["z1", "z2"]
    assert a.rows[1].disciplinary_zeros == ()
    assert [x.player_id for x in a.rows] == ["a", "b"]
    with pytest.raises(ValueError, match="Future disciplinary zero"):
        calculate_calendar_official_ranking(**kw, disciplinary_zeros=(z("future", "c", W+1, 1),))
    with pytest.raises(ValueError, match="Duplicate disciplinary zero"):
        calculate_calendar_official_ranking(**kw, disciplinary_zeros=(zeros[0], zeros[0]))
    with pytest.raises(ValueError, match="foreign scope or unknown player"):
        calculate_calendar_official_ranking(**kw, disciplinary_zeros=(z("unknown", "x", W+1, 1),))
