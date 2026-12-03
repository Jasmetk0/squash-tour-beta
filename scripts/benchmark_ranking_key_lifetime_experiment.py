"""Round 19: duplicate-check object lifetime through canonical input hashing.

This models only validation and hash assembly, not ranking arithmetic or replay.
Run with baseline domain models on PYTHONPATH; A/B differ only in deleting keys.
"""
import hashlib
import itertools
import json
import random
import resource
import sys
import time
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingWeek, CalendarRankingPlayer, CalendarRankingResult,
)


def _hash(data: object) -> str:
    return hashlib.sha256(
        json.dumps(data, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def fixture(n, seed):
    rng = random.Random(seed)
    players = tuple(CalendarRankingPlayer(player_id=f'p{i:04}', tie_break_token=f't{i:04}',
                    tour_entry_week=CalendarRankingWeek(season_index=0, week=1))
                    for i in range(1000))
    completed = CalendarRankingWeek(season_index=0, week=2)
    published = CalendarRankingWeek(season_index=0, week=3)
    results = tuple(CalendarRankingResult(edition_id=f'e{i//1000:05}',
                    player_id=players[i%1000].player_id, source_fingerprint=f'{i:064x}',
                    completed_week=completed, first_publication_week=published,
                    qualification_points=rng.randrange(20), main_points=rng.randrange(300),
                    ranked=i%7!=0) for i in range(n))
    return players, results


def kernel(players, results, clock, variant, census=False):
    ids = [p.player_id for p in players]
    if len(ids) != len(set(ids)):
        raise ValueError("Duplicate ranking player identity")
    tokens = [p.tie_break_token for p in players]
    if len(tokens) != len(set(tokens)):
        raise ValueError("Duplicate ranking tie-break token")
    known = set(ids)
    keys = [(r.edition_id, r.player_id) for r in results]
    if len(keys) != len(set(keys)):
        raise ValueError("One resolved result per Edition/player required")
    if variant == 'B':
        del keys
    if any(r.player_id not in known for r in results):
        raise ValueError("Unknown ranking result player")
    live_bytes = (sys.getsizeof(keys)+sum(sys.getsizeof(k) for k in keys)) if census and variant=='A' else 0
    return _hash({
        "players": [p.model_dump(mode="json") for p in sorted(players, key=lambda x: x.player_id)],
        "results": [r.model_dump(mode="json") for r in sorted(results, key=lambda x: (x.edition_id, x.player_id))],
        "run_calendar": clock,
    }), live_bytes


CLOCK = dict(schema_version='run_calendar.v1', weeks_per_year=61, season_start_year_week=37,
             start_year=2000, season_count=50)


def outcome(p, r, v):
    try:
        return ('ok', kernel(p, r, CLOCK, v)[0])
    except Exception as e:
        return (type(e).__name__, str(e))


def verify():
    count = 0
    for n, seed in itertools.product((0, 1, 7, 128, 1000, 3000), range(1986, 1989)):
        p, r = fixture(n, seed)
        variants = [(p,r), (p,r[::-1]), (p+(p[0],),r),
                    (p+(p[0].model_copy(update={'player_id':'new'}),),r)]
        if r:
            variants.extend([(p,r+(r[0],)),
                             (p,(r[0].model_copy(update={'player_id':'unknown'}),)+r[1:]),
                             (p,(r[0].model_copy(update={'player_id':'unknown'}),)*2+r[1:])])
        for pp, rr in variants:
            assert outcome(pp,rr,'A') == outcome(pp,rr,'B')
            count += 1
    print('parity', count)


def run(n, v):
    p, r = fixture(n, 1986)
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    st, c = time.perf_counter(), time.process_time()
    h, _ = kernel(p,r,CLOCK,v)
    wall, cpu = time.perf_counter()-st, time.process_time()-c
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss/1024
    _, live = kernel(p,r,CLOCK,v,True)
    print(json.dumps(dict(n=n,v=v,wall=wall,cpu=cpu,prep_peak=before,peak=peak,
                          live_bytes=live,digest=h)))


if __name__ == '__main__':
    if len(sys.argv)==1:
        verify()
    else:
        run(int(sys.argv[1]),sys.argv[2])
