"""Round 10: isolate the input hash and compare sizes on the round 8 history fixture."""
import argparse
import cProfile
import hashlib
import inspect
import json
from pathlib import Path
import pstats
import resource
import time
import tracemalloc

from benchmark_ranking_hybrid_experiment02 import expanded_fixture
from beta_engine.domain.rankings import calendar_official as ranking


def full_hash(players, results, verified_zeros, run_calendar):
    # The canonical expression from the round 3 calculation, unchanged.
    return ranking._hash({
        **({'disciplinary_zeros': [
            z.model_dump(mode='json') for z in sorted(verified_zeros, key=lambda x: x.zero_id)
        ]} if verified_zeros else {}),
        'players': [p.model_dump(mode='json') for p in sorted(players, key=lambda x: x.player_id)],
        'results': [r.model_dump(mode='json') for r in sorted(results, key=lambda x: (x.edition_id, x.player_id))],
        'run_calendar': run_calendar.to_metadata(),
    })


def select(size):
    if size == 0:
        return full_hash
    source = inspect.getsource(ranking._ranking_input_fingerprint)
    assert source.count('128') == 2, 'expected round 5 input batching source'
    ns = vars(ranking).copy()
    exec(compile(source.replace('128', str(size)), '<experiment-batch>', 'exec'), ns)
    return ns['_ranking_input_fingerprint']


def history_fixture():
    kw = expanded_fixture(ranking, 1)
    old = tuple(r for r in kw['results'] if r.first_publication_week.season_index == 0
                and r.first_publication_week.week <= 40)
    kw['results'] += tuple(r.model_copy(update={'edition_id': f'old-{i}-{r.edition_id}'})
                           for i in range(1, 8) for r in old)
    kw['previous'] = ranking.calculate_calendar_official_ranking(**(kw | {
        'week': kw['previous'].week, 'previous': None,
        'results': tuple(r for r in kw['results'] if
            (r.first_publication_week.season_index, r.first_publication_week.week) <=
            (kw['previous'].week.season_index, kw['previous'].week.week))}))
    return kw


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--size', type=int, choices=(0, 128, 512, 2048), required=True)
    p.add_argument('--mode', choices=('hash', 'ranking'), required=True)
    p.add_argument('--memory', action='store_true')
    p.add_argument('--profile', action='store_true')
    args = p.parse_args()
    if args.memory and args.profile:
        p.error('profile separately from memory tracing')
    # Identical fixture preparation with the unmodified round 6 code for all arms.
    kw = history_fixture()
    selected = select(args.size)
    hash_args = (kw['players'], kw['results'], kw['disciplinary_zeros'], kw['run_calendar'])
    if args.mode == 'ranking':
        ranking._ranking_input_fingerprint = selected
        def run():
            snapshot = ranking.calculate_calendar_official_ranking(**kw)
            return snapshot, snapshot.fingerprint
    else:
        def run():
            return None, selected(*hash_args)
    if args.memory:
        tracemalloc.start()
    if args.profile:
        profile = cProfile.Profile(timer=time.process_time)
        profile.enable()
    c = time.process_time()
    t = time.perf_counter()
    snapshot, digest = run()
    wall = time.perf_counter() - t
    cpu = time.process_time() - c
    if args.profile:
        profile.disable()
        pstats.Stats(profile).sort_stats('cumulative').print_stats(20)
    peak = tracemalloc.get_traced_memory()[1] if args.memory else None
    if args.memory:
        tracemalloc.stop()
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    expected = full_hash(*hash_args)
    if snapshot is None:
        assert digest == expected
    else:
        assert snapshot.input_fingerprint == expected
        assert digest == ranking._hash(snapshot.model_dump(mode='json'))
        assert ranking.load_calendar_official_ranking_candidate(snapshot.model_dump_json(),
            expected_fingerprint=digest, run_id=snapshot.run_id, branch_id=snapshot.branch_id,
            week=snapshot.week, run_calendar=kw['run_calendar']) == snapshot
    raw = Path(ranking.__file__).read_bytes()
    print(json.dumps(dict(size=args.size, mode=args.mode, memory=args.memory, profile=args.profile,
        ranking_blob=hashlib.sha1(f'blob {len(raw)}\0'.encode() + raw).hexdigest(),
        players=len(kw['players']), results=len(kw['results']), wall_s=wall, cpu_s=cpu,
        peak_rss_kib=rss, traced_peak_bytes=peak, fingerprint=digest, input_fingerprint=expected,
        payload_sha256=hashlib.sha256(snapshot.model_dump_json().encode()).hexdigest() if snapshot else None)))


if __name__ == '__main__':
    main()
