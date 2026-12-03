"""Full calendar ranking domain candidate A/B, synthetic inputs (not native Save)."""
import argparse
import hashlib
import importlib
import json
import random
import resource
import time
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.official import OfficialRankingPolicy

def fixture(co, n, players, W, seed, zeros):
    rng=random.Random(seed)
    def w(i): return co.CalendarRankingWeek(season_index=i//W,week=i%W+1)
    # Week W of season 2, then season 3 week 1.
    clock=RunCalendar(W,1 if W==52 else 37,2000,4)
    target=2*W-1
    ps=[co.CalendarRankingPlayer(player_id=f'p{i:05}ž"😀',tie_break_token=f't{i:05}',tour_entry_week=w(0),retired=i%17==0) for i in range(players)]
    rs=[]
    for i in range(n):
        j=rng.randrange(1,target+1)
        rs.append(co.CalendarRankingResult(edition_id=f'e{i//players:05}',player_id=ps[i%players].player_id,source_fingerprint=f'{i:064x}',completed_week=w(j-1),first_publication_week=w(j),main_points=rng.randrange(1000),qualification_points=rng.randrange(10),validity_weeks=None if i%2 else W,ranked=i%13!=0,terminal_status='abandoned' if i%29==0 else 'completed'))
    zs=[co.CalendarDisciplinaryZero(zero_id=f'z{i}',run_id='r',branch_id='b',player_id=ps[i%players].player_id,source_fingerprint='zero',effective_week=w(target-1),duration_weeks=2 if i%2 else 3) for i in range(zeros)]
    rng.shuffle(ps);rng.shuffle(rs);rng.shuffle(zs)
    kwargs=dict(run_id='r',branch_id='b',run_calendar=clock,policy=OfficialRankingPolicy(policy_id='best15',best_n=15),players=tuple(ps),results=tuple(rs),disciplinary_zeros=tuple(zs))
    return kwargs,w(target),w(target+1)

def run(co,n,players,W,seed,zeros):
    st=time.perf_counter();cpu=time.process_time();kw,w1,w2=fixture(co,n,players,W,seed,zeros);prep=time.perf_counter()-st;prep_cpu=time.process_time()-cpu
    st=time.perf_counter();cpu=time.process_time();a=co.calculate_calendar_official_ranking(week=w1,**kw);af=a.fingerprint;b=co.calculate_calendar_official_ranking(week=w2,previous=a,**kw);bf=b.fingerprint;wall=time.perf_counter()-st;cpu=time.process_time()-cpu
    rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    assert b.previous_fingerprint==af
    st=time.perf_counter()
    for snap,fp,week in [(a,af,w1),(b,bf,w2)]:
        loaded=co.load_calendar_official_ranking_candidate(snap.model_dump_json(),expected_fingerprint=fp,run_id='r',branch_id='b',week=week,run_calendar=kw['run_calendar'])
        assert loaded==snap
    load=time.perf_counter()-st
    return dict(n=n,players=players,W=W,seed=seed,zeros=zeros,wall=wall,cpu=cpu,prep=prep,prep_cpu=prep_cpu,rss=rss,load=load,rows=len(b.rows),counted=sum(len(r.counted_results) for r in b.rows),fingerprints=[a.input_fingerprint,af,b.input_fingerprint,bf],payload_sha=hashlib.sha256((a.model_dump_json()+'\n'+b.model_dump_json()).encode()).hexdigest())

def main():
    p=argparse.ArgumentParser();p.add_argument('--module',default='beta_engine.domain.rankings.calendar_official');p.add_argument('--n',type=int,default=10000);p.add_argument('--players',type=int,default=1000);p.add_argument('--W',type=int,default=61);p.add_argument('--seed',type=int,default=1986);p.add_argument('--zeros',type=int,default=20);p.add_argument('--verify',action='store_true');a=p.parse_args();co=importlib.import_module(a.module)
    if a.verify:
        out=[]
        for W in (52,61,80):
            for n in (0,1,127,128,129,257):
                for z in (0,3):
                    r=run(co,n,17,W,1986,z);out.append((r['fingerprints'],r['payload_sha']))
        print(json.dumps(dict(cases=len(out),snapshots=2*len(out),digest=hashlib.sha256(json.dumps(out).encode()).hexdigest())))
    else: print(json.dumps(run(co,a.n,a.players,a.W,a.seed,a.zeros)))
if __name__=='__main__':main()
