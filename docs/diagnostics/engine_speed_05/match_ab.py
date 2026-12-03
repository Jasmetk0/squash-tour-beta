"""Run the existing real-match benchmark with an isolated RNG experiment.

From a complete checkout: python docs/diagnostics/engine_speed_05/match_ab.py
    --scenario single --repeats 3 --pairs 3
No production files or shared CI are modified. Linux/cc required.
"""
from __future__ import annotations

import argparse
import ast
import ctypes
import importlib.abc
import importlib.machinery
import json
import os
from pathlib import Path
import random
import resource
import statistics
import subprocess
import sys
import time
from contextlib import nullcontext

from native_adapter import installed

HERE = Path(__file__).resolve().parent
TARGET = 'beta_engine.domain.matches.match_engine'
MODES = ('baseline', 'adaptive', 'narrow')
SCENARIOS = ('single', 'set', 'lab', 'cases', 'ko128')


class FirstDraws(ast.NodeTransformer):
    """Only immediate branch(...).random()/uniform(a,b) expressions.

    Leave stateful or escaping branches, choice, randint, kwargs, starred args
    and every other module untouched, except a single starred uniform range.
    Scope/parts evaluate before uniform args,
    just as before. Requires the source's branch receivers to be actual RNGs.
    """
    def __init__(self):
        self.sites = []

    def visit_Call(self, node):
        node = self.generic_visit(node)
        f = node.func
        if not isinstance(f, ast.Attribute) or f.attr not in ('random', 'uniform'):
            return node
        if node.keywords:
            return node
        if f.attr == 'random' and node.args:
            return node
        if f.attr == 'uniform' and not (
            (len(node.args) == 2 and not any(isinstance(a, ast.Starred) for a in node.args))
            or (len(node.args) == 1 and isinstance(node.args[0], ast.Starred))
        ):
            return node
        branch = f.value
        if not isinstance(branch, ast.Call) or not isinstance(branch.func, ast.Attribute) or branch.func.attr != 'branch' or branch.keywords or not branch.args:
            return node
        # All production uses have a regular scope and positional identity parts.
        if any(isinstance(a, ast.Starred) for a in branch.args):
            return node
        seed = ast.Call(func=ast.Attribute(value=branch.func.value, attr='derive', ctx=ast.Load()), args=branch.args, keywords=[])
        new = ast.Call(func=ast.Name(id='_experiment05_' + f.attr, ctx=ast.Load()), args=[seed, *node.args], keywords=[])
        self.sites.append((node.lineno, f.attr))
        return ast.copy_location(new, node)


def first_helpers():
    lib = ctypes.CDLL(str(HERE / 'mt_first.so'))
    lib.prepare()
    native = lib.first_random
    native.argtypes = [ctypes.c_uint64, ctypes.c_uint64]
    native.restype = ctypes.c_double
    mask = (1 << 64)-1

    def first(seed):
        s = seed.value
        if type(s) is int and 0 <= s <= (1 << 128)-1:
            return native(s & mask, s >> 64)
        return random.Random(s).random()

    def uniform(seed, a, b):
        return a + (b-a)*first(seed)

    return first, uniform


class NarrowLoader(importlib.abc.Loader):
    def __init__(self, original, first, uniform, sites):
        self.original = original
        self.first = first
        self.uniform = uniform
        self.sites = sites

    def create_module(self, spec):
        return None

    def exec_module(self, module):
        source = self.original.get_source(module.__name__)
        if source is None:
            raise RuntimeError('No auditable MatchEngine source')
        tree = ast.parse(source, filename=module.__file__)
        transformer = FirstDraws()
        tree = ast.fix_missing_locations(transformer.visit(tree))
        if not transformer.sites:
            raise RuntimeError('No one-shot call sites found')
        self.sites.extend(sorted(transformer.sites))
        module.__dict__.update(_experiment05_random=self.first, _experiment05_uniform=self.uniform)
        exec(compile(tree, module.__file__, 'exec'), module.__dict__)


class NarrowFinder(importlib.abc.MetaPathFinder):
    def __init__(self):
        self.first, self.uniform = first_helpers()
        self.sites = []

    def find_spec(self, fullname, path, target=None):
        if fullname != TARGET:
            return None
        spec = importlib.machinery.PathFinder.find_spec(fullname, path)
        if spec is None or spec.loader is None:
            raise ImportError(fullname)
        spec.loader = NarrowLoader(spec.loader, self.first, self.uniform, self.sites)
        return spec


def child(args):
    root = args.repo_root.resolve()
    sys.path[:0] = [str(root/'src'), str(root)]
    started, cpu = time.perf_counter(), time.process_time()
    finder = None
    if args.child == 'narrow':
        if TARGET in sys.modules:
            raise RuntimeError('MatchEngine imported before transform')
        finder = NarrowFinder()
        sys.meta_path.insert(0, finder)
    from beta_engine.core.rng import DeterministicRng
    from scripts import benchmark_match_engine as bench
    with installed(DeterministicRng) if args.child == 'adaptive' else nullcontext():
        report = bench.run_scenario(args.scenario, args.repeats)
    if finder is not None and not finder.sites:
        raise RuntimeError('Narrow import hook was not exercised')
    report.update(mode=args.child, total_wall_s=time.perf_counter()-started,
                  total_cpu_s=time.process_time()-cpu,
                  total_peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  transformed_sites=finder.sites if finder else [])
    print(json.dumps(report), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--repo-root', type=Path, default=HERE.parents[2])
    p.add_argument('--scenario', choices=SCENARIOS, default='single')
    p.add_argument('--repeats', type=int, default=3)
    p.add_argument('--pairs', type=int, default=3)
    p.add_argument('--child', choices=MODES)
    a = p.parse_args()
    if a.repeats < 1 or a.pairs < 1:
        p.error('Positive repeats and pairs required')
    if a.child:
        child(a); return
    if not (a.repo_root/'scripts/benchmark_match_engine.py').is_file():
        p.error('A complete source checkout is required')
    subprocess.run(['cc', '-O3', '-fPIC', '-shared', str(HERE/'mt_first.c'), '-o', str(HERE/'mt_first.so')], check=True)
    reports = []
    for i in range(a.pairs):
        for mode in MODES[i%3:] + MODES[:i%3]:
            cmd = [sys.executable, __file__, '--repo-root', str(a.repo_root.resolve()), '--scenario', a.scenario, '--repeats', str(a.repeats), '--child', mode]
            output = subprocess.check_output(cmd, cwd=a.repo_root, env={**os.environ, 'PYTHONHASHSEED': '0'}, text=True)
            row = json.loads(output.strip().splitlines()[-1]); reports.append(row)
            print(json.dumps(row), flush=True)
    if len({r['fingerprint'] for r in reports}) != 1:
        raise SystemExit('FAIL: full result fingerprint mismatch')
    summary = {}
    for mode in MODES:
        rows = [r for r in reports if r['mode']==mode]
        summary[mode] = {k: statistics.median(r[k] for r in rows) for k in ('total_wall_s', 'total_cpu_s', 'total_peak_rss_kib')}
    print(json.dumps({'scenario': a.scenario, 'fingerprint': reports[0]['fingerprint'], 'medians_including_preparation': summary}), flush=True)


if __name__ == '__main__':
    main()
