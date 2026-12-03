"""Round 6: canonical output snapshot hash, with and without existing replay memo."""
import argparse
import hashlib
import json
import resource
import time
import tracemalloc
import types
from contextlib import nullcontext

from benchmark_ranking_week_memo_experiment02 import load, fixture
from beta_engine.domain.replay_scope import replay_value_scope


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--ref')
    source.add_argument('--source')
    parser.add_argument('--scale', type=int, default=1)
    parser.add_argument('--mode', choices=('cold', 'replay'), default='cold')
    parser.add_argument('--memory', action='store_true')
    args = parser.parse_args()
    if args.scale < 1:
        parser.error('--scale must be positive')
    module, blob = load(args)
    generate = types.FunctionType(fixture.__code__, fixture.__globals__ | vars(module))
    kw = generate()
    snapshot = module.calculate_calendar_official_ranking(**kw)
    # Expand by distinct players, retaining all counted results and zeros.
    rows = tuple(row.model_copy(update={
        'rank': 1, 'player_id': f'{row.player_id}-{i}',
        'counted_results': tuple(r.model_copy(update={'player_id': f'{row.player_id}-{i}'}) for r in row.counted_results),
        'disciplinary_zeros': tuple(z.model_copy(update={'player_id': f'{row.player_id}-{i}', 'zero_id': f'{z.zero_id}-{i}'}) for z in row.disciplinary_zeros),
    }) for i in range(args.scale) for row in snapshot.rows)
    rows = tuple(row.model_copy(update={'rank': i+1}) for i, row in enumerate(sorted(rows, key=lambda row: -row.points)))
    snapshot = module.CalendarOfficialRankingSnapshot.model_validate_json(snapshot.model_copy(update={'rows': rows}).model_dump_json())
    del rows
    if args.memory:
        tracemalloc.start()
    with replay_value_scope() if args.mode == 'replay' else nullcontext():
        cpu = time.process_time()
        wall = time.perf_counter()
        digest = snapshot.fingerprint
        wall = time.perf_counter() - wall
        cpu = time.process_time() - cpu
        warm_cpu = warm_wall = None
        if args.mode == 'replay':
            t = time.perf_counter()
            c = time.process_time()
            for _ in range(1000):
                assert snapshot.fingerprint == digest
            warm_cpu = time.process_time() - c
            warm_wall = time.perf_counter() - t
    peak = tracemalloc.get_traced_memory()[1] if args.memory else None
    if args.memory:
        tracemalloc.stop()
    print(json.dumps(dict(blob=blob, scale=args.scale, mode=args.mode, rows=len(snapshot.rows),
        counted=sum(len(r.counted_results) for r in snapshot.rows), wall_s=wall, cpu_s=cpu,
        warm_wall_s=warm_wall, warm_cpu_s=warm_cpu, traced_peak_bytes=peak,
        peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss, fingerprint=digest,
        payload_sha256=hashlib.sha256(snapshot.model_dump_json().encode()).hexdigest())))
    assert digest == module._hash(snapshot.model_dump(mode='json'))
    recovered = module.load_calendar_official_ranking_candidate(snapshot.model_dump_json(),
        expected_fingerprint=digest, run_id=snapshot.run_id, branch_id=snapshot.branch_id,
        week=snapshot.week, run_calendar=kw['run_calendar'])
    assert recovered == snapshot


if __name__ == '__main__':
    main()
