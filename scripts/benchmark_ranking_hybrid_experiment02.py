"""Round 7: full ranking plus new fingerprint; compare full/batch/hybrid."""
import argparse
import hashlib
import json
import resource
import time
import tracemalloc
import types

from benchmark_ranking_week_memo_experiment02 import load, fixture


def expanded_fixture(module, scale):
    generate = types.FunctionType(fixture.__code__, fixture.__globals__ | vars(module))
    kw = generate()
    if scale == 1:
        return kw
    players, results, zeros = kw['players'], kw['results'], kw['disciplinary_zeros']
    kw['players'] = tuple(p.model_copy(update={'player_id': f'{p.player_id}-{i}',
        'tie_break_token': f'{p.tie_break_token}-{i}'}) for i in range(scale) for p in players)
    kw['results'] = tuple(r.model_copy(update={'player_id': f'{r.player_id}-{i}',
        'edition_id': f'{r.edition_id}-{i}'}) for i in range(scale) for r in results)
    kw['disciplinary_zeros'] = tuple(z.model_copy(update={'player_id': f'{z.player_id}-{i}',
        'zero_id': f'{z.zero_id}-{i}'}) for i in range(scale) for z in zeros)
    prev_week = kw['previous'].week
    prev_results = tuple(r for r in kw['results'] if
        (r.first_publication_week.season_index, r.first_publication_week.week) <=
        (prev_week.season_index, prev_week.week))
    kw['previous'] = module.calculate_calendar_official_ranking(**(kw | {
        'week': prev_week, 'results': prev_results, 'previous': None}))
    return kw


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--ref')
    source.add_argument('--source')
    parser.add_argument('--scale', type=int, choices=(1, 3), required=True)
    parser.add_argument('--memory', action='store_true', help='trace output hash only')
    args = parser.parse_args()
    module, blob = load(args)
    kw = expanded_fixture(module, args.scale)
    c = time.process_time()
    t = time.perf_counter()
    snapshot = module.calculate_calendar_official_ranking(**kw)
    calc_wall = time.perf_counter() - t
    calc_cpu = time.process_time() - c
    if args.memory:
        tracemalloc.start()
    c = time.process_time()
    t = time.perf_counter()
    digest = snapshot.fingerprint
    hash_wall = time.perf_counter() - t
    hash_cpu = time.process_time() - c
    peak = tracemalloc.get_traced_memory()[1] if args.memory else None
    if args.memory:
        tracemalloc.stop()
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    assert digest == module._hash(snapshot.model_dump(mode='json'))
    assert module.load_calendar_official_ranking_candidate(snapshot.model_dump_json(),
        expected_fingerprint=digest, run_id=snapshot.run_id, branch_id=snapshot.branch_id,
        week=snapshot.week, run_calendar=kw['run_calendar']) == snapshot
    print(json.dumps(dict(blob=blob, scale=args.scale, memory=args.memory,
        players=len(kw['players']), results=len(kw['results']), rows=len(snapshot.rows),
        counted=sum(len(r.counted_results) for r in snapshot.rows),
        calc_wall_s=calc_wall, calc_cpu_s=calc_cpu, hash_wall_s=hash_wall, hash_cpu_s=hash_cpu,
        total_wall_s=calc_wall+hash_wall, total_cpu_s=calc_cpu+hash_cpu,
        peak_rss_kib=rss, traced_hash_peak_bytes=peak, fingerprint=digest,
        previous_fingerprint=snapshot.previous_fingerprint, input_fingerprint=snapshot.input_fingerprint,
        payload_sha256=hashlib.sha256(snapshot.model_dump_json().encode()).hexdigest())))


if __name__ == '__main__':
    main()
