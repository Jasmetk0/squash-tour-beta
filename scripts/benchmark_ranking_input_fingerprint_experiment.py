"""Synthetic ranking input hash benchmark; no ranking calculation or persistence."""
import argparse
import cProfile
import hashlib
import json
import platform
import random
import resource
import time

from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingWeek, CalendarRankingPlayer, CalendarRankingResult, CalendarDisciplinaryZero,
)
from beta_engine.domain.rankings.input_fingerprint import ranking_input_fingerprint


def baseline(*, players, results, verified_zeros, run_calendar):
    return hashlib.sha256(json.dumps({
        **({"disciplinary_zeros": [z.model_dump(mode="json") for z in sorted(verified_zeros, key=lambda x: x.zero_id)]} if verified_zeros else {}),
        "players": [p.model_dump(mode="json") for p in sorted(players, key=lambda x: x.player_id)],
        "results": [r.model_dump(mode="json") for r in sorted(results, key=lambda x: (x.edition_id, x.player_id))],
        "run_calendar": run_calendar,
    }, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def fixture(n, seed=1986, zeros=True):
    rng = random.Random(seed)
    weeks = [CalendarRankingWeek(season_index=i//61, week=i%61+1) for i in range(3051)]
    players = [CalendarRankingPlayer(player_id=f'p{i:04d}ž"\\😀', tie_break_token=f't{i:04d}', tour_entry_week=weeks[0], retired=i%17==0) for i in range(1000)]
    results = []
    for i in range(n):
        w = rng.randrange(1,3050)
        results.append(CalendarRankingResult(edition_id=f'e{i//1000:05d}', player_id=players[i%1000].player_id, source_fingerprint=f'{i:064x}', completed_week=weeks[w-1], first_publication_week=weeks[w], main_points=rng.randrange(1000), qualification_points=rng.randrange(10), validity_weeks=None if i%2 else 61, ranked=i%13!=0, terminal_status='abandoned' if i%29==0 else 'completed'))
    penalties = [CalendarDisciplinaryZero(zero_id=f'z{i}',run_id='r',branch_id='b',player_id=players[i].player_id,source_fingerprint=f'{i:064x}',effective_week=weeks[1],duration_weeks=3) for i in range(20)] if zeros else []
    rng.shuffle(players); rng.shuffle(results); rng.shuffle(penalties)
    return dict(players=tuple(players),results=tuple(results),verified_zeros=tuple(penalties),run_calendar=dict(schema_version='run_calendar.v1',weeks_per_year=61,season_start_year_week=37,start_year=2000,season_count=50))


def main():
    p=argparse.ArgumentParser(); p.add_argument('variant',choices=['A','B']); p.add_argument('--n',type=int,default=30000);p.add_argument('--seed',type=int,default=1986);p.add_argument('--profile',action='store_true');p.add_argument('--verify',action='store_true');a=p.parse_args()
    if a.verify:
        count=0
        for n in (0,1,127,128,129,255,256,257,1000):
            for z in (False,True):
                f=fixture(n,a.seed,z); assert baseline(**f)==ranking_input_fingerprint(**f);count+=1
        f=fixture(0); f.update(players=(),results=(),verified_zeros=());assert baseline(**f)==ranking_input_fingerprint(**f)
        print(json.dumps({'parity_cases':count+1}));return
    start=time.perf_counter();cpu=time.process_time(); f=fixture(a.n,a.seed); prep=time.perf_counter()-start;prep_cpu=time.process_time()-cpu
    fn=baseline if a.variant=='A' else ranking_input_fingerprint
    start=time.perf_counter(); cpu=time.process_time()
    if a.profile:
        pr=cProfile.Profile(); result=pr.runcall(fn,**f);pr.print_stats(sort='cumulative')
    else: result=fn(**f)
    wall=time.perf_counter()-start; cpu=time.process_time()-cpu
    print(json.dumps(dict(variant=a.variant,n=a.n,seed=a.seed,wall=wall,cpu=cpu,prep=prep,prep_cpu=prep_cpu,peak_mib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024,digest=result,python=platform.python_version())))


if __name__=='__main__':main()
