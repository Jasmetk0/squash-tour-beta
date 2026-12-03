"""Round 6: component only. Prebuilt award DTOs, not MatchEngine/terminal validation."""
import argparse
import hashlib
import json
import platform
import resource
import time
from types import SimpleNamespace

from beta_engine.domain.tournaments.calendar_tour import (
    CalendarTourEdition as Edition, edition_results as fn,
)
from beta_engine.domain.tournaments.point_award_authority import (
    TournamentPlayerPointAwardAuthority as Award,
)
from beta_engine.domain.calendar.run_week_position import RunWeekPosition as Week
from beta_engine.domain.calendar.run_calendar import RunCalendar as Calendar


def fixture(n, *, ranked=True, week=61):
    clock = Calendar(61, 37, 2030, 3)
    played = Week(calendar=clock, season_index=0, week=week)
    announced = Week(calendar=clock, season_index=0, week=week-1)
    # Isolate the actual Edition serializer and conversion loop; no claim
    # that these synthetic DTOs form an authenticated tournament authority.
    edition = Edition.model_construct(
        schema_version='calendar_tournament_edition.v4', edition_id='edition-01',
        name='Édition test', week=played, announcement_week=announced,
        start_slot=1, main_entrant_count=min(128, max(2, n)), ranked=ranked,
        point_table={'qualification_round_1':5,'qualification_round_2':10,
                     'round_1':20,'champion':1000} if ranked else {},
        validity_weeks=61,
    )
    awards = tuple(Award(
        player_id=f'p{i:04}',
        reached_stage='qualification_round_2' if i%3==0 else 'main_round_1',
        qualification_points_awarded=5 if i%3==1 else None,
        ranking_points_awarded=0 if i%7==0 and i%3!=1 else 20+i%9,
        race_points_awarded=20+i%9,
        source_player_result_fingerprint=f'{i+123:064x}',
        award_fingerprint=f'{i+543:064x}',
    ) for i in range(n)) if ranked else ()
    authority = SimpleNamespace(edition=edition, tournament_fingerprint='played',
        execution_fingerprint='execution', canonical_binding='binding', draw='draw')
    event = SimpleNamespace(fingerprint='played',
        schema_version='native_canonical_tournament_result.v2' if ranked else 'native_canonical_tournament_result.v1',
        edition_authority_fingerprint='execution', binding='binding', draw='draw',
        week=played, prepared_awards=(), ranking_awards=awards,
        tournament_id=edition.edition_id, actual_terminal=lambda:None)
    return authority, event


def output(rows):
    return hashlib.sha256(json.dumps([r.model_dump(mode='json') for r in rows],
        sort_keys=True,separators=(',',':')).encode()).hexdigest()


def check(expect_candidate=False):
    cases=0
    rejected=0
    data=[]
    old_property=Edition.fingerprint
    calls=[0]
    def counted(self):
        calls[0]+=1
        return old_property.fget(self)
    Edition.fingerprint=property(counted)
    try:
        for n in (0,1,16,64,128):
            a,e=fixture(n)
            before=calls[0]
            rows=fn(a,e)
            num=calls[0]-before
            assert len(rows)==n
            assert num==(min(1,n) if expect_candidate else n)
            for row,award in zip(rows,e.ranking_awards):
                q=award.ranking_points_awarded if award.reached_stage.startswith('qualification_') else award.qualification_points_awarded or 0
                assert (row.qualification_points,row.main_points)==(q,award.ranking_points_awarded-q)
                assert (row.completed_week.season_index,row.completed_week.week)==(0,61)
                assert (row.first_publication_week.season_index,row.first_publication_week.week)==(1,1)
                assert row.validity_weeks==61
            data.append((n,num,output(rows)))
            cases+=1
            if n:
                a.edition=a.edition.model_copy(update={'name':'changed'})
                assert output(fn(a,e))!=output(rows)
                cases+=1
        a,e=fixture(16,ranked=False)
        before=calls[0]
        assert fn(a,e)==() and calls[0]==before
        cases+=1
        for key,val in [
            ('schema_version','wrong'),('fingerprint','wrong'),
            ('edition_authority_fingerprint','wrong'),('binding','wrong'),
            ('draw','wrong'),('prepared_awards',('x',)),
            ('week',Week(calendar=e.week.calendar,season_index=0,week=59)),
        ]:
            a,e=fixture(16)
            setattr(e,key,val)
            before=calls[0]
            try:
                fn(a,e)
            except ValueError as exc:
                assert str(exc)=='Canonical result differs from its exact terminal source'
                assert calls[0]==before
                rejected+=1
            else:
                raise AssertionError(key)
        a,e=fixture(16)
        def fail():
            raise ValueError('terminal rejected')
        e.actual_terminal=fail
        before=calls[0]
        try:
            fn(a,e)
        except ValueError as exc:
            assert str(exc)=='terminal rejected'
            assert calls[0]==before
            rejected+=1
        else:
            raise AssertionError('terminal gate')
    finally:
        Edition.fingerprint=old_property
    print(json.dumps(dict(valid=cases,rejected=rejected,results=data)))


def main():
    p=argparse.ArgumentParser()
    p.add_argument('--n',type=int,default=64)
    p.add_argument('--repeat',type=int,default=160)
    p.add_argument('--verify',action='store_true')
    p.add_argument('--candidate',action='store_true')
    a=p.parse_args()
    if a.verify:
        return check(a.candidate)
    auth,event=fixture(a.n)
    fn(auth,event)
    start,cpu=time.perf_counter(),time.process_time()
    for _ in range(a.repeat):
        rows=fn(auth,event)
    elapsed,ct=time.perf_counter()-start,time.process_time()-cpu
    print(json.dumps(dict(n=a.n,repeat=a.repeat,wall=elapsed,cpu=ct,
        rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        digest=output(rows),python=platform.python_version())))


if __name__=='__main__':
    main()
