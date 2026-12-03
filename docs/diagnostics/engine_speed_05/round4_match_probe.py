"""Bounded real MatchEngine diagnostic for experiment 05 only (Linux).

Run from a full checkout; benchmark children are separate processes. The
source-hash guard limits AST rewriting to the reviewed baseline module.
"""
from __future__ import annotations

import argparse
import cProfile
import ctypes
import hashlib
import json
from pathlib import Path
import pstats
import random
import resource
import sys
import time

from match_ab import NarrowFinder, TARGET

HERE = Path(__file__).resolve().parent
MATCH_BLOB = "65844bf1ae8e156a7fe0359000f6b59936afb251"
MODES = ("baseline", "scratch", "native-v2", "profile")


def first_helpers(mode):
    counter = [0]
    if mode == "scratch":
        # Private to this sequential benchmark child; not a shared production RNG.
        scratch = random.Random(0)

        def draw(seed):
            scratch.seed(seed)
            return scratch.random()
    elif mode == "native-v2":
        lib = ctypes.CDLL(str(HERE / "mt_first_v2.so"))
        lib.prepare()
        native = lib.first_random
        native.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
        native.restype = ctypes.c_double
        mask = (1 << 64) - 1

        def draw(seed):
            if type(seed) is int and 0 <= seed < 1 << 128:
                return native(seed & mask, seed >> 64)
            return random.Random(seed).random()
    else:
        raise ValueError(mode)

    def first(seed):
        counter[0] += 1
        return draw(seed.value)

    def uniform(seed, a, b):
        return a + (b - a) * first(seed)

    return first, uniform, counter


class ProbeFinder(NarrowFinder):
    def __init__(self, mode):
        self.first, self.uniform, self.counter = first_helpers(mode)
        self.sites = []


def profile_rng(profiler):
    stats = pstats.Stats(profiler)
    rows = {}
    for (filename, line, name), (cc, nc, tt, ct, _) in stats.stats.items():
        if filename.replace('\\', '/').endswith('/beta_engine/core/rng.py'):
            rows[f'{name}:{line}'] = dict(calls=nc, exclusive_s=tt, cumulative_s=ct)
    return dict(total_profiled_s=stats.total_tt, rng_python_frames=rows)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repo-root', type=Path, required=True)
    p.add_argument('--mode', choices=MODES, required=True)
    args = p.parse_args()
    root = args.repo_root.resolve()
    start, cpu = time.perf_counter(), time.process_time()
    source = (root / 'src/beta_engine/domain/matches/match_engine.py').read_bytes()
    blob = hashlib.sha1(f'blob {len(source)}\0'.encode() + source).hexdigest()
    if blob != MATCH_BLOB:
        raise RuntimeError(f'Unexpected MatchEngine source blob: {blob}')
    sys.path[:0] = [str(root / 'src'), str(root)]
    finder = None
    if args.mode in ('scratch', 'native-v2'):
        if TARGET in sys.modules:
            raise RuntimeError('MatchEngine imported before experiment hook')
        finder = ProbeFinder(args.mode)
        sys.meta_path.insert(0, finder)
    from scripts import benchmark_match_engine as bench

    def corpus():
        a = bench._player('SINGLE-A', 86, style='attacking', archetype='explosive shotmaker')
        b = bench._player('SINGLE-B', 84, style='retrieving', archetype='durable grinder')
        outputs = [bench.production_match('bench-single', a, b, 5, 918273)]
        outputs.extend(bench.production_match(*case) for case in bench.match_set()[:2])
        return dict(matches=len(outputs), rally_events=sum(len(o['rally_log']['events']) for o in outputs),
                    fingerprint=bench.digest(outputs), single_fingerprint=bench.digest(outputs[:1]))

    profile = cProfile.Profile() if args.mode == 'profile' else None
    wall0, cpu0 = time.perf_counter(), time.process_time()
    result = profile.runcall(corpus) if profile else corpus()
    work_wall, work_cpu = time.perf_counter() - wall0, time.process_time() - cpu0
    if finder is not None and (not finder.sites or not finder.counter[0]):
        raise RuntimeError('No transformed call executed')
    row = dict(mode=args.mode, source_blob=blob, **result,
               work_wall_s=work_wall, work_cpu_s=work_cpu,
               total_wall_s=time.perf_counter()-start, total_cpu_s=time.process_time()-cpu,
               peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
               transformed_sites=finder.sites if finder else [],
               transformed_draws=finder.counter[0] if finder else None)
    if profile:
        row['profile'] = profile_rng(profile)
    print(json.dumps(row), flush=True)


if __name__ == '__main__':
    main()
