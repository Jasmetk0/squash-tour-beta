"""Experiment 03: canonical layout offset sharing (not an engine benchmark)."""
import argparse
import cProfile
import hashlib
import importlib.util
import json
import os
import pstats
import resource
import subprocess
import sys
import time
from pathlib import Path


def load(path):
    spec = importlib.util.spec_from_file_location('canonical_under_test', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def encode(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'))


def fixture(n, steps, mode):
    rows = [{'id': i, 'event': 'match', 'points': [i % 11, (i + 1) % 11],
             'detail': 'x' * 90} for i in range(n)]
    payload = {'a': '', 'history': {'events': rows, 'metadata': {'schema': 1}}, 'z': 42}
    for i in range(steps + 1):
        payload['a'] = 'q' * ((i * 17) % 97 if mode != 'fixed' else 1)
        if mode == 'mixed' and i:
            rows[(i * 997) % n] = dict(rows[(i * 997) % n], detail='y' * 91)
        yield encode(payload)


def walk(node, text, digest):
    digest.update(f'{node.start}:{node.end}:{int(node.same)};'.encode())
    if node.keys is not None:
        for k, child in node.keys.items():
            digest.update(k.encode()); walk(child, text, digest)
    elif node.items is not None:
        for child in node.items:
            walk(child, text, digest)
    else:
        digest.update(text[node.start:node.end].encode())


def run(mod, n, steps, mode, profile=False):
    # Identical fixture generation outside time; initial proof inside time.
    texts = list(fixture(n, steps, mode))
    digest = hashlib.sha256()
    profiler = cProfile.Profile() if profile else None
    if profiler: profiler.enable()
    wall, cpu = time.perf_counter(), time.process_time()
    proof = None
    for text in texts:
        proof = mod.verify_canonical_text(text, proof)
        assert proof is not None
        root = proof.layout.keys.get('history').keys.get('events')
        for index in (0, n // 2, n - 1):
            node = root.items[index]
            digest.update(text[node.start:node.end].encode())
    wall, cpu = time.perf_counter() - wall, time.process_time() - cpu
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    if profiler:
        profiler.disable(); pstats.Stats(profiler).sort_stats('cumulative').print_stats(12)
    # Full span layout including match flags, not merely sampled outputs.
    walk(proof.layout, proof.text, digest)
    # Check failures on same predecessor; no altered bytes accepted on faith.
    for invalid in (texts[-1] + ' ', texts[-1].replace('"z":42', '"z":042'),
                    texts[-1].replace('"z":42', '"z":42,"z":42')):
        assert mod.verify_canonical_text(invalid, proof) is None
    print(json.dumps({'mode': mode, 'n': n, 'proofs': steps + 1,
                      'characters': sum(map(len, texts)), 'wall_s': wall,
                      'cpu_s': cpu, 'peak_rss_kib': rss, 'digest': digest.hexdigest()}))


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--module', required=True)
    p.add_argument('--n', type=int, default=30000)
    p.add_argument('--steps', type=int, default=12)
    p.add_argument('--mode', choices=['shift', 'mixed', 'fixed'], default='shift')
    p.add_argument('--profile', action='store_true')
    a = p.parse_args()
    run(load(a.module), a.n, a.steps, a.mode, a.profile)


if __name__ == '__main__':
    main()
