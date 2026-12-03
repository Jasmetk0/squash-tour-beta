"""Synthetic ranking component A/B. All source modules loaded normally."""
import argparse
import cProfile
import hashlib
import json
import platform
import pstats
import resource
import time
from random import Random
from beta_engine.domain.calendar.run_calendar import RunCalendar
from beta_engine.domain.rankings.calendar_official import (
    CalendarDisciplinaryZero, CalendarRankingPlayer, CalendarRankingResult,
    CalendarRankingWeek, calculate_calendar_official_ranking,
)
from beta_engine.domain.rankings.official import OfficialRankingPolicy
from beta_engine.domain.replay_scope import replay_value_scope


def fixture(width, players, editions, zeros, seed):
    rng = Random(seed)
    clock = RunCalendar(width, max(1, width//2), 2030, 12)
    target = width*8 + 5
    def at(n):
        return CalendarRankingWeek(season_index=n//width, week=n%width+1)
    ids = [f'p{i:05d}' for i in range(players)]
    entrants = tuple(CalendarRankingPlayer(player_id=pid, tie_break_token=f't{i:05d}',
        tour_entry_week=at(target if i%43==0 else 0), retired=i%37==0) for i,pid in enumerate(ids))
    eligible = [i for i in range(players) if i%43 != 0]
    results = []
    for e in range(editions):
        completed = rng.randrange(1,target)
        for place, i in enumerate(rng.sample(eligible, 8)):
            results.append(CalendarRankingResult(edition_id=f'e{e:06d}', player_id=ids[i],
                source_fingerprint=f'{e:06d}-{i}', completed_week=at(completed-1),
                first_publication_week=at(completed), main_points=(1000>>place) if e%11 else 0,
                validity_weeks=None if e%3 else width//2, ranked=e%17!=0))
    rng.shuffle(results)
    penalties = tuple(CalendarDisciplinaryZero(zero_id=f'z{i}',run_id='r',branch_id='b',
        player_id=ids[eligible[i%len(eligible)]],source_fingerprint=f'zero-{i}',effective_week=at(target-i%(width+1)),
        duration_weeks=width//2) for i in range(zeros))
    common = dict(run_id='r',branch_id='b',run_calendar=clock,policy=OfficialRankingPolicy(policy_id='p',best_n=15))
    new_ids = {ids[i] for i in range(0,players,43)}
    previous = calculate_calendar_official_ranking(**common,week=at(target-1),
        players=tuple(p for p in entrants if p.tour_entry_week!=at(target)),results=tuple(r for r in results if r.player_id not in new_ids),
        disciplinary_zeros=tuple(z for z in penalties if z.effective_week!=at(target) and z.player_id not in new_ids))
    return dict(**common,week=at(target),players=entrants,results=tuple(results),previous=previous,disciplinary_zeros=penalties)


def digest(snapshot):
    return hashlib.sha256(snapshot.model_dump_json().encode()).hexdigest()


def measure(args):
    kw=fixture(args.width,args.players,args.editions,args.zeros,args.seed)
    # Fresh scope for each calculation; initial prior snapshot generation excluded.
    pr=cProfile.Profile() if args.profile else None
    if pr: pr.enable()
    wall,cpu=time.perf_counter(),time.process_time()
    for _ in range(args.repeat):
        with replay_value_scope():
            snapshot=calculate_calendar_official_ranking(**kw)
            fingerprint=snapshot.fingerprint
    wall,cpu=time.perf_counter()-wall,time.process_time()-cpu
    if pr:
        pr.disable();pstats.Stats(pr).sort_stats('cumulative').print_stats(18)
    assert snapshot.previous_fingerprint == kw['previous'].fingerprint
    # Input order cannot affect snapshot, including previous and zero order.
    reordered=calculate_calendar_official_ranking(**{**kw,'players':kw['players'][::-1],
        'results':kw['results'][::-1],'disciplinary_zeros':kw['disciplinary_zeros'][::-1]})
    assert digest(reordered)==digest(snapshot)
    print(json.dumps(dict(width=args.width,players=args.players,editions=args.editions,zeros=args.zeros,
        results=len(kw['results']),rows=len(snapshot.rows),counted=sum(len(r.counted_results) for r in snapshot.rows),
        repeat=args.repeat,wall_s=wall,cpu_s=cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        snapshot_digest=digest(snapshot),fingerprint=fingerprint,previous_digest=digest(kw['previous']),
        python=platform.python_version())))


def main():
    p=argparse.ArgumentParser();p.add_argument('--width',type=int,default=52);p.add_argument('--players',type=int,default=1000)
    p.add_argument('--editions',type=int,default=500);p.add_argument('--zeros',type=int,default=0)
    p.add_argument('--seed',type=int,default=1983);p.add_argument('--repeat',type=int,default=3);p.add_argument('--profile',action='store_true')
    measure(p.parse_args())
if __name__=='__main__':main()
