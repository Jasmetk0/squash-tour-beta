"""Experiment 01 only: isolated actual Saved v2 index A/B, not whole Save.

Run from repository root in fresh processes, e.g.
  for v in base candidate candidate base; do
    python scripts/benchmark_saved_v2_index_collisions.py "$v"
  done
No imports of unrelated database/application services; AST loads the exact class
and its three constants from the specified source. --source supports offline
copies. Fixtures are synthetic, fixed, and intentionally collision-heavy.
"""
import argparse
import ast
import cProfile
import hashlib
import json
import pathlib
import pstats
import resource
import subprocess
import time
import threading
from collections import OrderedDict

BASE = 'be945627247998984b065050d9f473dd9bd172cd'
PATH = 'src/beta_engine/infrastructure/db/saved_v2_store.py'


def load_class(source):
    tree = ast.parse(source)
    selected = [
        n for n in tree.body
        if isinstance(n, ast.ClassDef) and n.name == 'KnownValueIndex'
        or isinstance(n, ast.Assign) and any(
            isinstance(t, ast.Name) and t.id in {'THRESHOLD', 'INDEX_PREFIX', 'INDEX_TAIL'}
            for t in n.targets
        )
    ]
    namespace = dict(hashlib=hashlib, threading=threading, OrderedDict=OrderedDict)
    exec(compile(ast.Module(body=selected, type_ignores=[]), PATH, 'exec'), namespace)
    return namespace['KnownValueIndex']


def value(i, size=131072):
    prefix = '{"history":"' + 'a' * 80 + f'{i:08d}'
    return prefix + 'b' * (size - len(prefix) - 2) + '"}'


def main():
    p = argparse.ArgumentParser()
    p.add_argument('variant', choices=['base', 'candidate'])
    p.add_argument('--source')
    p.add_argument('--count', type=int, default=400)
    p.add_argument('--size', type=int, default=131072)
    p.add_argument('--repeats', type=int, default=12)
    p.add_argument('--profile', action='store_true')
    a = p.parse_args()
    if a.count < 1 or a.size < 4096 or a.repeats < 1:
        p.error('positive count/repeats and size >= 4096 required')
    source = pathlib.Path(a.source).read_text() if a.source else (
        subprocess.check_output(['git', 'show', f'{BASE}:{PATH}'], text=True)
        if a.variant == 'base' else pathlib.Path(PATH).read_text()
    )
    cls = load_class(source)
    start = time.perf_counter()
    cpu = time.process_time()
    index = cls()
    for i in range(a.count):
        index.add('run', f'{i:064x}', value(i, a.size), 0, a.size)
    setup_wall = time.perf_counter() - start
    setup_cpu = time.process_time() - cpu
    cases = [
        ('first', value(0, a.size), (a.size, f'{0:064x}')),
        ('last', value(a.count - 1, a.size), (a.size, f'{a.count - 1:064x}')),
        ('changed', value(a.count, a.size), False),
        ('other_prefix', '["' + 'x' * a.size + '"]', None),
        ('wrong_run', value(0, a.size), None),
        ('embedded', '[' + value(a.count - 1, a.size) + ']',
         (a.size + 1, f'{a.count - 1:064x}')),
        ('bad_boundary', value(a.count - 1, a.size) + 'x', False),
    ]
    outputs = []
    timings = {}
    for name, text, expected in cases:
        t = time.perf_counter()
        c = time.process_time()
        for _ in range(a.repeats):
            got = index.match('other' if name == 'wrong_run' else 'run',
                              text, 1 if name == 'embedded' else 0)
            assert got == expected, (name, got, expected)
            outputs.append((name, got))
        timings[name] = {'wall': time.perf_counter() - t, 'cpu': time.process_time() - c}
    # Distinct lengths, eviction, stable duplicate-content tie, UTF-8 text.
    extra = cls(max_entries=3)
    s = value(0, 8192)
    long = value(1, 16384)
    uni = s.replace('b', 'ž')
    for k, v in [('a', s), ('b', long), ('c', uni)]:
        extra.add('r', k, v, 0, len(v))
    assert extra.match('r', s, 0) == (len(s), 'a')
    assert extra.match('r', long, 0) == (len(long), 'b')
    assert extra.match('r', uni, 0) == (len(uni), 'c')
    extra.add('r', 'd', s, 0, len(s))
    assert extra.match('r', s, 0) == (len(s), 'd')
    extra.add('r', 'e', s, 0, len(s))
    assert extra.match('r', s, 0) == (len(s), 'd')
    extra.clear()
    assert extra.match('r', s, 0) is None
    print(json.dumps({
        'variant': a.variant, 'count': a.count, 'size': a.size, 'repeats': a.repeats,
        'setup_wall': setup_wall, 'setup_cpu': setup_cpu, 'cases': timings,
        'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        'digest': hashlib.sha256(json.dumps(outputs, separators=(',', ':')).encode()).hexdigest(),
    }))
    if a.profile:
        prof = cProfile.Profile()
        prof.enable()
        index.match('run', value(a.count, a.size), 0)
        prof.disable()
        pstats.Stats(prof).sort_stats('cumulative').print_stats(12)


if __name__ == '__main__':
    main()
