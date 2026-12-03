"""Isolated RunCalendar ordinal experiment; no Run or storage mutations."""
import argparse
import cProfile
import hashlib
import importlib.util
import json
import platform
import random
import resource
import struct
import sys
import time
from pathlib import Path


def load(path):
    sys.path.insert(0, str(Path.cwd() / 'src'))
    spec = importlib.util.spec_from_file_location('measured_calendar', path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = mod
    spec.loader.exec_module(mod)
    return mod.RunCalendar


def workload(cls, n, seed):
    rng = random.Random(seed)
    calendars = [cls(52, 1, 2000, 50), cls(61, 37, 2000, 50), cls(6, 4, 0, 2)]
    trace = []
    for _ in range(n):
        c = calendars[rng.randrange(len(calendars))]
        trace.append((c, rng.randrange(c.season_count), rng.randrange(1, c.weeks_per_year + 1)))
    return trace


def run(trace, mode):
    if mode == 'ordinal':
        return [c.ordinal(s, w) for c, s, w in trace]
    return [(p.season_index, p.season_week, p.calendar_year, p.year_week)
            for c, s, w in trace for p in (c.season_to_calendar(s, w),)]


def outcome(c, method, s, w):
    try:
        result = getattr(c, method)(s, w)
        if method == 'season_to_calendar':
            result = (result.season_index, result.season_week, result.calendar_year, result.year_week)
        return ('ok', result)
    except Exception as exc:
        return (type(exc).__name__, str(exc))


def equivalence(cls):
    h = hashlib.sha256()
    count = 0
    for c in [cls(52, 1, 2000, 50), cls(61, 37, 2000, 50), cls(6, 4, 0, 2),
              cls(61, 37, 2000, 50, 'legacy_fax_calendar.v0'), cls(1, 1, 0, 1)]:
        invalid = [-1, 0, c.season_count, True, 1.0, '1', None]
        invalid_weeks = [-1, 0, c.weeks_per_year + 1, True, 1.0, '1', None]
        pairs = [(s, w) for s in range(c.season_count) for w in range(1, c.weeks_per_year+1)]
        pairs += [(s, w) for s in invalid for w in invalid_weeks + [1]]
        pairs += [(0, w) for w in invalid_weeks]
        for s, w in pairs:
            for method in ('ordinal', 'season_to_calendar'):
                h.update(repr(outcome(c, method, s, w)).encode() + b'\n')
                count += 1
    return {'checks': count, 'digest': h.hexdigest()}


def main():
    p = argparse.ArgumentParser()
    p.add_argument('source')
    p.add_argument('--mode', choices=['ordinal', 'position'], default='ordinal')
    p.add_argument('--n', type=int, default=600000)
    p.add_argument('--seed', type=int, default=1986)
    p.add_argument('--profile', action='store_true')
    p.add_argument('--verify', action='store_true')
    a = p.parse_args()
    start, cpu = time.perf_counter(), time.process_time()
    cls = load(a.source)
    if a.verify:
        print(json.dumps(equivalence(cls)))
        return
    trace = workload(cls, a.n, a.seed)
    prep_wall, prep_cpu = time.perf_counter()-start, time.process_time()-cpu
    start, cpu = time.perf_counter(), time.process_time()
    if a.profile:
        prof = cProfile.Profile()
        result = prof.runcall(run, trace, a.mode)
        prof.print_stats(sort='cumulative')
    else:
        result = run(trace, a.mode)
    wall, cpu = time.perf_counter()-start, time.process_time()-cpu
    h = hashlib.sha256()
    for v in result:
        h.update(struct.pack('<q', v) if a.mode == 'ordinal' else struct.pack('<4q', *v))
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / (1024**2 if sys.platform == 'darwin' else 1024)
    print(json.dumps({'mode': a.mode, 'n': a.n, 'seed': a.seed, 'wall_s': wall,
                      'cpu_s': cpu, 'prep_wall_s': prep_wall, 'prep_cpu_s': prep_cpu,
                      'peak_rss_mib': peak, 'digest': h.hexdigest(), 'python': platform.python_version()}))


if __name__ == '__main__':
    main()
