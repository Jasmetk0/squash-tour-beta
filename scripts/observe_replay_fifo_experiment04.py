"""Experiment 04: measure actual replay memo occupancy, separately from timing."""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import platform
import resource
import sys
import time


class Observer:
    def __init__(self, module):
        self.module = module
        self.codes = {getattr(module, name).__code__: bucket for name, bucket in (
            ('identity_value', 'identity'), ('identity_values', 'composite'),
            ('already_checked', 'checked'), ('remember_checked', 'checked'))}
        self.stats = {name: dict(calls=0, peak_entries=0, evictions=0)
                      for name in ('identity', 'composite', 'checked')}

    def __call__(self, frame, event, arg):
        bucket = self.codes.get(frame.f_code)
        if bucket is None or event not in ('call', 'return', 'c_return'):
            return
        memo = self.module.active_memo()
        if memo is None:
            return
        row = self.stats[bucket]
        if event == 'call':
            row['calls'] += 1
        elif event == 'return':
            row['peak_entries'] = max(row['peak_entries'], len(memo.get(bucket, ())))
        elif (getattr(arg, '__name__', None) in ('pop', 'popitem')
              and getattr(arg, '__self__', None) is memo.get(bucket)):
            row['evictions'] += 1


def self_test(m):
    """Exercise the observer on the exact module; not a sporting replay."""
    cap = m.MAX_IDENTITY_VALUES
    m.MAX_IDENTITY_VALUES = 4
    values = [object() for _ in range(10)]
    try:
        with m.replay_value_scope():
            for i, v in enumerate(values):
                assert not m.already_checked('check', (v,))
                assert m.identity_value(v, 'hash', lambda: i) == i
                assert m.identity_values('pair', (v,), lambda: i) == i
                m.remember_checked('check', (v,))
                assert m.already_checked('check', (v,))
                assert m.identity_value(v, 'hash', lambda: -1) == i
                assert m.identity_values('pair', (v,), lambda: -1) == i
        assert m.active_memo() is None
    finally:
        m.MAX_IDENTITY_VALUES = cap
    return {'items': len(values), 'test_cap': 4}


def birth_replay():
    """Existing real domain fixture; no mocked verifier or Saved/HTTP claim."""
    from beta_engine.domain.calendar.run_calendar import RunCalendar
    from beta_engine.domain.players.calendar_native_birth_replay import (
        verify_calendar_native_birth_history,
    )
    from beta_engine.domain.replay_scope import replay_value_scope
    from tests.domain.test_calendar_native_birth_replay import at, history
    from tests.domain.test_calendar_prospect_birth_event import birth_row, source

    clock = RunCalendar(52, 35, 2030, 3)
    snapshot = source(birth_row(at(clock, 52), 'born'),
                      birth_row(at(clock, 54), 'future'))
    states = history(clock, snapshot, last=53, extra_v4=(53,))
    receipts = []
    with replay_value_scope():
        for count in (53, 54, 54):
            proof = verify_calendar_native_birth_history(
                states=states[:count], source=snapshot, world_package_id='world')
            assert proof.last_week.ordinal == count - 1
            assert proof.admitted_player_ids == ('born',)
            receipts.append(proof.model_dump(mode='json'))
    assert receipts[-1] == receipts[-2]
    return {'history_states': len(states), 'replay_prefix_lengths': [53, 54, 54],
            'proofs': receipts, 'lifecycle': [s.fingerprint for s in states]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--observe', action='store_true')
    parser.add_argument('--self-test-module', type=Path)
    args = parser.parse_args()
    if args.self_test_module:
        spec = importlib.util.spec_from_file_location('measured_replay_scope', args.self_test_module)
        m = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(m)
        operation = lambda: self_test(m)
    else:
        root = Path(__file__).resolve().parents[1]
        sys.path[:0] = [str(root / 'src'), str(root)]
        from beta_engine.domain import replay_scope as m
        operation = birth_replay
    observer = Observer(m)
    wall, cpu = time.perf_counter(), time.process_time()
    if args.observe:
        sys.setprofile(observer)
    try:
        result = operation()
    finally:
        if args.observe:
            sys.setprofile(None)
    payload = json.dumps(result, sort_keys=True, separators=(',', ':')).encode()
    report = dict(scenario='observer-self-test' if args.self_test_module else 'native-birth-replay',
                  module_sha256=hashlib.sha256(Path(m.__file__).read_bytes()).hexdigest(),
                  python=platform.python_version(), cap=m.MAX_IDENTITY_VALUES,
                  observed=args.observe, wall_s=time.perf_counter()-wall,
                  cpu_s=time.process_time()-cpu,
                  peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                  result_sha256=hashlib.sha256(payload).hexdigest(),
                  counters=observer.stats if args.observe else None)
    if args.observe and args.self_test_module:
        assert observer.stats == {
            'identity': dict(calls=20, peak_entries=4, evictions=6),
            'composite': dict(calls=20, peak_entries=4, evictions=6),
            'checked': dict(calls=30, peak_entries=4, evictions=6),
        }, observer.stats
    print(json.dumps(report, sort_keys=True))


if __name__ == '__main__':
    main()
