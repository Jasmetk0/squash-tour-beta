"""Round 8: common baseline versus retained calendar/ranking changes."""
import argparse
import hashlib
import json
from pathlib import Path
import resource
import time
import tracemalloc

from benchmark_ranking_ordinal_experiment02 import install_clock
from benchmark_ranking_week_memo_experiment02 import load
from benchmark_ranking_hybrid_experiment02 import expanded_fixture


def main():
    p = argparse.ArgumentParser(description=__doc__)
    source = p.add_mutually_exclusive_group()
    source.add_argument('--ref', help='load both clock and ranking from this commit')
    source.add_argument('--source', help='local exact ranking blob')
    p.add_argument('--clock-source', help='local exact clock blob (requires --source)')
    p.add_argument('--scenario', choices=('standard', 'history', 'population'), required=True)
    p.add_argument('--memory', action='store_true', help='trace whole measured calculation and hash')
    args = p.parse_args()
    if bool(args.source) != bool(args.clock_source):
        p.error('--source and --clock-source must be paired')
    from types import SimpleNamespace
    clock_blob = install_clock(SimpleNamespace(ref=args.ref, source=args.clock_source))
    module, ranking_blob = load(args)
    kw = expanded_fixture(module, 3 if args.scenario == 'population' else 1)
    if args.scenario == 'history':
        old = tuple(r for r in kw['results'] if r.first_publication_week.season_index == 0
                    and r.first_publication_week.week <= 40)
        kw['results'] += tuple(r.model_copy(update={'edition_id': f'old-{i}-{r.edition_id}'})
                               for i in range(1, 8) for r in old)
        # Extra expired history belongs to both publications.
        kw['previous'] = module.calculate_calendar_official_ranking(**(kw | {
            'week': kw['previous'].week, 'previous': None,
            'results': tuple(r for r in kw['results'] if
                (r.first_publication_week.season_index, r.first_publication_week.week) <=
                (kw['previous'].week.season_index, kw['previous'].week.week))}))
    if args.memory:
        tracemalloc.start()
    c = time.process_time()
    t = time.perf_counter()
    snapshot = module.calculate_calendar_official_ranking(**kw)
    calc_wall = time.perf_counter() - t
    calc_cpu = time.process_time() - c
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
    print(json.dumps(dict(clock_blob=clock_blob, ranking_blob=ranking_blob,
        scenario=args.scenario, memory=args.memory, players=len(kw['players']),
        results=len(kw['results']), zeros=len(kw['disciplinary_zeros']), rows=len(snapshot.rows),
        counted=sum(len(r.counted_results) for r in snapshot.rows),
        calc_wall_s=calc_wall, calc_cpu_s=calc_cpu, hash_wall_s=hash_wall, hash_cpu_s=hash_cpu,
        total_wall_s=calc_wall+hash_wall, total_cpu_s=calc_cpu+hash_cpu,
        peak_rss_kib=rss, traced_peak_bytes=peak, fingerprint=digest,
        previous_fingerprint=snapshot.previous_fingerprint, input_fingerprint=snapshot.input_fingerprint,
        payload_sha256=hashlib.sha256(snapshot.model_dump_json().encode()).hexdigest())))


if __name__ == '__main__':
    main()
