"""Isolated real replay_scope module FIFO benchmark; not a Tour benchmark."""
import argparse
import cProfile
import hashlib
import importlib.util
import json
import platform
import resource
import time
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True, slots=True)
class Value:
    number: int


def load(path):
    spec = importlib.util.spec_from_file_location('measured_replay_scope', path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def contracts(m):
    cap = m.MAX_IDENTITY_VALUES
    m.MAX_IDENTITY_VALUES = 2
    a, b, c = Value(1), Value(2), Value(3)
    def fail():
        raise ValueError('failure must not be cached')
    try:
        assert m.active_memo() is None
        assert m.identity_value(a, 'f', lambda: 10) == 10
        with m.replay_value_scope():
            memo = m.active_memo()
            with m.replay_value_scope():
                assert m.active_memo() is memo
            for value in (a, b):
                assert m.identity_value(value, 'f', lambda: value.number) == value.number
                assert m.identity_values('f', (value,), lambda: value.number) == value.number
                m.remember_checked('f', (value,))
            assert m.identity_value(a, 'f', fail) == 1
            assert m.identity_values('f', (a,), fail) == 1
            assert m.already_checked('f', (a,))
            m.remember_checked('f', (a,))  # replacing an entry does not refresh FIFO
            m.identity_value(c, 'f', lambda: 3)
            m.identity_values('f', (c,), lambda: 3)
            m.remember_checked('f', (c,))
            assert all(len(bucket) == 2 for bucket in memo.values())
            assert not m.already_checked('f', (a,))
            assert m.already_checked('f', (b,))
            for call in (lambda: m.identity_value(a, 'f', fail),
                         lambda: m.identity_values('f', (a,), fail)):
                for _ in range(2):
                    try:
                        call()
                    except ValueError as exc:
                        assert str(exc) == 'failure must not be cached'
                    else:
                        raise AssertionError('missing failure')
            assert m.identity_value(a, 'f', lambda: 11) == 11
            assert m.identity_values('f', (a,), lambda: 12) == 12
            # Equal-valued distinct objects must never share cached identity.
            assert m.identity_value(Value(1), 'f', lambda: 99) == 99
            assert m.identity_values('f', (Value(1),), lambda: 98) == 98
        assert m.active_memo() is None
        with m.replay_value_scope():
            assert m.identity_value(a, 'f', lambda: 22) == 22
            assert not m.already_checked('f', (b,))
    finally:
        m.MAX_IDENTITY_VALUES = cap


def workload(m, n):
    misses = [0, 0]
    def single(v):
        misses[0] += 1
        return v.number * 3
    def multi(v):
        misses[1] += 1
        return v.number * 7
    total = checks = 0
    with m.replay_value_scope():
        for i in range(n):
            v = Value(i)
            assert not m.already_checked('proof', (v,))
            total += m.identity_value(v, 'hash', lambda: single(v))
            total += m.identity_values('pair', (v,), lambda: multi(v), key=(1,))
            m.remember_checked('proof', (v,))
            if i % 4 == 0:
                total += m.identity_value(v, 'hash', lambda: single(v))
                total += m.identity_values('pair', (v,), lambda: multi(v), key=(1,))
                checks += m.already_checked('proof', (v,))
        buckets = m.active_memo()
        survivors = {name: [entry[0].number if name == 'identity' else
                           entry[0][0].number if name == 'composite' else entry[0].number
                           for entry in bucket.values()] for name, bucket in buckets.items()}
        assert all(items == list(range(max(0, n-m.MAX_IDENTITY_VALUES), n))
                   for items in survivors.values())
    assert misses == [n, n] and checks == (n+3)//4
    payload = json.dumps([total, misses, checks, survivors], sort_keys=True).encode()
    return hashlib.sha256(payload).hexdigest()


def main():
    p = argparse.ArgumentParser()
    p.add_argument('module', type=Path)
    p.add_argument('--items', type=int, default=100000)
    p.add_argument('--profile', action='store_true')
    args = p.parse_args()
    m = load(args.module)
    contracts(m)
    profile = cProfile.Profile() if args.profile else None
    wall, cpu = time.perf_counter(), time.process_time()
    if profile:
        profile.enable()
    digest = workload(m, args.items)
    if profile:
        profile.disable()
    print(json.dumps({'items': args.items, 'wall_s': time.perf_counter()-wall,
                      'cpu_s': time.process_time()-cpu,
                      'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      'sha256': digest, 'python': platform.python_version()}))
    if profile:
        profile.print_stats(sort='tottime')


if __name__ == '__main__':
    main()
