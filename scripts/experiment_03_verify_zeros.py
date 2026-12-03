"""Deterministic zero-index semantic and rejection checks for A/B."""
import hashlib,json
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (CalendarRankingPlayer,CalendarRankingWeek,CalendarRankingResult,CalendarDisciplinaryZero,calculate_calendar_official_ranking)
from beta_engine.domain.rankings.official import OfficialRankingPolicy

def main():
    clock=RunCalendar(8,4,2030,3)
    def at(n): return CalendarRankingWeek(season_index=n//8,week=n%8+1)
    players=tuple(CalendarRankingPlayer(player_id=p,tie_break_token=p,tour_entry_week=at(8 if p=='new' else 0),retired=p=='ret') for p in ('a','b','ret','new'))
    results=tuple(CalendarRankingResult(edition_id=f'e{i}',player_id=p,source_fingerprint=f'{p}-{i}',completed_week=at(i),first_publication_week=at(i+1),main_points=100-i,validity_weeks=8) for p in ('a','b','ret') for i in (0,1,2,3))
    def zero(zid,p='a',effective=8,duration=2,**extra):
        return CalendarDisciplinaryZero(**dict(dict(zero_id=zid,player_id=p,run_id='r',branch_id='b',source_fingerprint=zid,effective_week=at(effective),duration_weeks=duration),**extra))
    common=dict(run_id='r',branch_id='b',run_calendar=clock,week=at(8),policy=OfficialRankingPolicy(policy_id='p',best_n=2),players=players,results=results)
    z1=zero('z1');z2=zero('z2');exp=zero('expired',effective=6,duration=2);active=zero('last',effective=7,duration=2)
    valid=[(),(z1,),(z2,z1),(exp,), (active,), (zero('ret',p='ret'),zero('new',p='new')), (zero('b',p='b'),z2,z1,exp), (zero('third'),z1,z2)]
    snapshots=[]
    for i,zs in enumerate(valid):
        snap=calculate_calendar_official_ranking(**common,disciplinary_zeros=zs)
        reverse=calculate_calendar_official_ranking(**{**common,'players':players[::-1],'results':results[::-1]},disciplinary_zeros=zs[::-1])
        assert snap.model_dump_json()==reverse.model_dump_json()
        rows={r.player_id:r for r in snap.rows};assert set(rows)=={'a','b'}
        assert rows['a'].points == [199,100,0,199,100,199,0,0][i],(i,rows['a'].points)
        assert tuple(z.zero_id for z in rows['a'].disciplinary_zeros)==tuple(sorted(z.zero_id for z in zs if z.player_id=='a' and 8-(z.effective_week.season_index*8+z.effective_week.week-1)<z.duration_weeks))
        snapshots.append((hashlib.sha256(snap.model_dump_json().encode()).hexdigest(),snap.fingerprint))
    invalid=[(z1,z1),(zero('foreign',branch_id='x'),),(zero('foreign-run',run_id='x'),),(zero('unknown',p='absent'),),(zero('future',effective=9),),(zero('future-ret',p='ret',effective=9),),(zero('future-new',p='new',effective=9),),(zero('out-of-horizon',effective=24),),(z1,zero('future',effective=9)),(zero('future',effective=9),zero('out-of-horizon',effective=24))]
    errors=[]
    for zs in invalid:
        try: calculate_calendar_official_ranking(**common,disciplinary_zeros=zs)
        except ValueError as exc: errors.append(str(exc))
        else: raise AssertionError(zs)
    empty=calculate_calendar_official_ranking(**{**common,'players':(),'results':()})
    assert empty.rows==()
    try: calculate_calendar_official_ranking(**{**common,'players':(),'results':()},disciplinary_zeros=(z1,))
    except ValueError as exc: errors.append(str(exc))
    else: raise AssertionError('zero with no roster accepted')
    print(json.dumps(dict(snapshots=snapshots,errors=errors,empty=empty.fingerprint),sort_keys=True))
if __name__=='__main__':main()
