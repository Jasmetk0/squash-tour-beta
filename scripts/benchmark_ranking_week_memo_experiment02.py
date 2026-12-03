"""Round 4 A/B: full ranking module, same clock and synthetic round 2 fixture."""
import argparse
import cProfile
import hashlib
import json
from pathlib import Path
import pstats
import resource
import subprocess
import sys
import time
import types

from benchmark_ranking_ordinal_experiment02 import fixture

ROOT = Path(__file__).resolve().parents[1]
PATH = 'src/beta_engine/domain/rankings/calendar_official.py'


def load(args):
    source = (subprocess.check_output(['git', 'show', f'{args.ref}:{PATH}'], cwd=ROOT)
              if args.ref else Path(args.source or ROOT / PATH).read_bytes())
    name = '_experiment02_ranking_module'
    module = types.ModuleType(name)
    sys.modules[name] = module
    exec(compile(source, PATH, 'exec'), module.__dict__)
    blob = hashlib.sha1(f'blob {len(source)}\0'.encode() + source).hexdigest()
    return module, blob


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    source = parser.add_mutually_exclusive_group()
    source.add_argument('--ref')
    source.add_argument('--source')
    parser.add_argument('--profile', action='store_true')
    args = parser.parse_args()
    module, blob = load(args)
    # Reuse the exact round 2 generator with DTOs and calculation from the
    # selected complete module. No cross-variant DTO mixing.
    generate = types.FunctionType(fixture.__code__, fixture.__globals__ | vars(module))
    kw = generate()
    calculate = module.calculate_calendar_official_ranking
    if args.profile:
        profiler = cProfile.Profile(timer=time.process_time)
        snapshot = profiler.runcall(calculate, **kw)
        stats = pstats.Stats(profiler)
        for (file, line, name), (_, nc, tt, ct, _) in stats.stats.items():
            if name in ('ordinal', '_ordinal', 'validate_snapshot', 'calculate_calendar_official_ranking'):
                print(file, line, name, nc, tt, ct)
        print('profile_total_s', stats.total_tt)
    else:
        cpu = time.process_time()
        wall = time.perf_counter()
        snapshot = calculate(**kw)
        wall = time.perf_counter() - wall
        cpu = time.process_time() - cpu
        print(json.dumps(dict(blob=blob, wall_s=wall, cpu_s=cpu,
            peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            rows=len(snapshot.rows), counted=sum(len(r.counted_results) for r in snapshot.rows),
            input_fingerprint=snapshot.input_fingerprint,
            previous_fingerprint=snapshot.previous_fingerprint, fingerprint=snapshot.fingerprint,
            payload_sha256=hashlib.sha256(snapshot.model_dump_json().encode()).hexdigest())))
    recovered = module.load_calendar_official_ranking_candidate(
        snapshot.model_dump_json(), expected_fingerprint=snapshot.fingerprint,
        run_id=kw['run_id'], branch_id=kw['branch_id'], week=kw['week'], run_calendar=kw['run_calendar'])
    assert recovered == snapshot


if __name__ == '__main__':
    main()
