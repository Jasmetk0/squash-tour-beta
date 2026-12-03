"""Round 5 fingerprint A/B: isolated helper and ranking+helper component."""
import argparse
import hashlib
import json
import resource
import time
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parent))
from beta_engine.domain.rankings.calendar_official import (
    CalendarRankingResult, CalendarRankingWeek, calculate_calendar_official_ranking,
)
from beta_engine.domain.players.calendar_native_ranking_bridge import result_source_fingerprints
from beta_engine.domain.replay_scope import replay_value_scope, active_memo
from beta_engine.domain.run_packages import canonical_hash


def make(n):
    return tuple(CalendarRankingResult(
        edition_id=f'édition-{i//16}', player_id=f'p{i%1040:04}',
        source_fingerprint=f'{i:064x}',
        completed_week=CalendarRankingWeek(season_index=i//(16*52), week=(i//16)%52+1),
        first_publication_week=CalendarRankingWeek(season_index=(i//16+1)//52, week=(i//16+1)%52+1),
        main_points=i%13*10, qualification_points=i%7, ranked=i%11!=0,
        validity_weeks=52 if i%3 else None,
    ) for i in range(n))


def workload(n, mode):
    r = make(n)
    if mode in ('cold', 'repeat'):
        return [r]*5
    if mode == 'prefix':
        return [r[:n-(4-i)*64] for i in range(5)]
    if mode == 'rebuild':
        return [tuple(CalendarRankingResult.model_validate_json(x.model_dump_json()) for x in r) for _ in range(5)]
    raise ValueError(mode)


def verify(expect_candidate):
    r = make(300)
    def reference(values):
        return tuple(sorted(canonical_hash(x.model_dump(mode='json')) for x in values))
    expected = reference(r)
    key = 'ranking_source_fingerprints_last'
    checks = 0
    def check(values):
        nonlocal checks
        assert result_source_fingerprints(values) == reference(values)
        checks += 1
    check(r)
    assert active_memo() is None
    with replay_value_scope():
        check(r)
        first = result_source_fingerprints(r)
        if expect_candidate:
            assert active_memo()[key][0] is r
            assert result_source_fingerprints(r) is first
            with replay_value_scope():
                assert result_source_fingerprints(r) is first
        check(r[:200]); check(r); check(r[::-1]); check(r)
        for i, updates in [(0, {'main_points':77}), (1, {'source_fingerprint':'changed'}),
                           (2, {'validity_weeks':1}), (3, {'ranked':False}),
                           (4, {'first_publication_week':r[5].first_publication_week.model_copy(update={'week':4})})]:
            rr = r[:i]+(r[i].model_copy(update=updates),)+r[i+1:]
            assert result_source_fingerprints(rr) != expected
            check(rr); check(r)
        check(r+(r[0],)); check(list(r)); check(())
        class Custom(CalendarRankingResult):
            def model_dump(self, *a, **kw):
                return dict(super().model_dump(*a, **kw), extra='custom')
        check((Custom.model_validate(r[0].model_dump()),))
        assert key not in active_memo()
        class Broken(CalendarRankingResult):
            def model_dump(self,*a,**kw):
                raise ValueError('bad source')
        for _ in range(2):
            try:
                result_source_fingerprints((Broken.model_validate(r[0].model_dump()),))
            except ValueError as exc:
                assert str(exc) == 'bad source'
                checks += 1
            else:
                raise AssertionError('failure cached')
        limit = make(8192)
        check(limit)
        if expect_candidate:
            assert len(active_memo()[key][0]) == 8192
        check(limit+(limit[0],))
        assert key not in active_memo()
    assert active_memo() is None
    with replay_value_scope():
        assert key not in active_memo()
        check(r)
        assert result_source_fingerprints(r) is not first
    print(json.dumps(dict(checks=checks, scope_isolation=True, bound=8192, changed_sources=5)))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--n',type=int,default=4000)
    p.add_argument('--mode',choices=['cold','repeat','prefix','rebuild'],default='repeat')
    p.add_argument('--editions',type=int,default=0,help='Run full ranking+helper instead')
    p.add_argument('--scope',choices=['fresh','shared'],default='shared')
    p.add_argument('--verify',action='store_true')
    p.add_argument('--candidate',action='store_true')
    a = p.parse_args()
    if a.verify:
        verify(a.candidate)
        return
    if a.editions:
        from experiment_03_ranking_ordinal import fixture
        kw = fixture(52,1040,a.editions,0,1983)
        seq = [kw['results']]*4
        fresh = a.scope == 'fresh'
        def one(results):
            return calculate_calendar_official_ranking(**kw).fingerprint, result_source_fingerprints(results)
    else:
        seq = workload(a.n,a.mode)
        fresh = a.mode == 'cold'
        def one(results):
            return '', result_source_fingerprints(results)
    outputs = []
    wall,cpu = time.perf_counter(),time.process_time()
    if fresh:
        for r in seq:
            with replay_value_scope():
                outputs.append(one(r))
    else:
        with replay_value_scope():
            for r in seq:
                outputs.append(one(r))
    wall,cpu = time.perf_counter()-wall,time.process_time()-cpu
    h = hashlib.sha256()
    for fp, hashes in outputs:
        h.update(fp.encode())
        for x in hashes:
            h.update(x.encode())
    print(json.dumps(dict(n=a.n,mode=a.mode,editions=a.editions,scope=a.scope,
        wall=wall,cpu=cpu,rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        digest=h.hexdigest(),calls=len(seq))))


if __name__ == '__main__':
    main()
