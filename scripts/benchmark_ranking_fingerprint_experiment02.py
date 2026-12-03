"""Round 5: exact canonical input hash, full domain ranking, synthetic history."""
import argparse
import hashlib
import json
import resource
import time
import tracemalloc
import types

from benchmark_ranking_week_memo_experiment02 import load, fixture


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--ref')
    source.add_argument('--source')
    parser.add_argument('--scale', type=int, default=1)
    parser.add_argument('--memory', action='store_true')
    args = parser.parse_args()
    if args.scale < 1:
        parser.error('--scale must be positive')
    module, blob = load(args)
    generate = types.FunctionType(fixture.__code__, fixture.__globals__ | vars(module))
    kw = generate()
    # Add expired historical results, without changing active Best N or previous.
    old = tuple(r for r in kw['results'] if r.first_publication_week.season_index == 0
                and r.first_publication_week.week <= 40)
    kw['results'] += tuple(r.model_copy(update={'edition_id': f'old-{i}-{r.edition_id}'})
                           for i in range(1, args.scale) for r in old)
    if args.memory:
        tracemalloc.start()
    cpu = time.process_time()
    wall = time.perf_counter()
    snapshot = module.calculate_calendar_official_ranking(**kw)
    wall = time.perf_counter() - wall
    cpu = time.process_time() - cpu
    peak = tracemalloc.get_traced_memory()[1] if args.memory else None
    if args.memory:
        tracemalloc.stop()
    print(json.dumps(dict(blob=blob, results=len(kw['results']), scale=args.scale,
        wall_s=wall, cpu_s=cpu, peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        traced_peak_bytes=peak, fingerprint=snapshot.fingerprint,
        input_fingerprint=snapshot.input_fingerprint, previous_fingerprint=snapshot.previous_fingerprint,
        payload_sha256=hashlib.sha256(snapshot.model_dump_json().encode()).hexdigest())))
    recovered = module.load_calendar_official_ranking_candidate(
        snapshot.model_dump_json(), expected_fingerprint=snapshot.fingerprint,
        run_id=kw['run_id'], branch_id=kw['branch_id'], week=kw['week'], run_calendar=kw['run_calendar'])
    assert recovered == snapshot


if __name__ == '__main__':
    main()
