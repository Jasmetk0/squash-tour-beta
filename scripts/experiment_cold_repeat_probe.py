"""DO NOT MERGE: identify repeated canonical proof work on a real cold read.

This diagnostic perturbs timing; compare production wall separately using
measure_cold_tour_read.py. No validation result is reused or altered here.
"""
import argparse
from collections import Counter
from contextlib import ExitStack
from contextvars import ContextVar
from functools import wraps
import hashlib
import json
from pathlib import Path
import sys
import time
from unittest.mock import patch

PHASE = ContextVar('cold_repeat_phase', default='ordinary')


class Probe:
    def __init__(self, limit=8192):
        self.limit = limit
        self.seen = {}
        self.rows = {}
        self.digest_seconds = 0.0

    def phase(self, fn, label):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            token = PHASE.set(label)
            try:
                return fn(*args, **kwargs)
            finally:
                PHASE.reset(token)
        return wrapped

    def wrap(self, fn, kind, key_fn=None, successful=lambda result: True):
        @wraps(fn)
        def wrapped(*args, **kwargs):
            phase = PHASE.get()
            key = None
            if key_fn is not None:
                start = time.perf_counter()
                key = key_fn(args, kwargs)
                self.digest_seconds += time.perf_counter() - start
            t = time.perf_counter()
            result = fn(*args, **kwargs)
            elapsed = time.perf_counter() - t
            row = self.rows.setdefault((kind, phase), Counter())
            row['calls'] += 1
            row['inclusive_seconds'] += elapsed
            if not successful(result):
                row['unsuccessful'] += 1
                return result
            if key is not None:
                digest, chars = key
                row['chars'] += chars
                index = (kind, digest, chars)
                previous = self.seen.get(index)
                if previous is not None:
                    row['repeat_calls'] += 1
                    row['repeat_chars'] += chars
                    row['repeat_seconds'] += elapsed
                    row['repeat_from_'+previous] += 1
                elif len(self.seen) < self.limit:
                    self.seen[index] = phase
                    row['first_tracked'] += 1
                else:
                    row['untracked'] += 1
            return result
        return wrapped

    def report(self):
        return dict(tracked_keys=len(self.seen), tracking_limit=self.limit,
                    key_seconds=self.digest_seconds,
                    rows=[dict(kind=k, phase=p, **v) for (k,p),v in sorted(self.rows.items())])


def text_key(args, kwargs):
    text = args[0] if args else kwargs.get('text')
    if type(text) is str:
        return hashlib.sha256(text.encode('utf-8')).hexdigest(), len(text)
    return None


def root_key(args, kwargs):
    return (kwargs['run_id'], kwargs['root']), kwargs['expected_chars']


def install(stack, probe, canonical, store, repository, runtime):
    # Count cache-miss verifier work separately from all proof requests.
    stack.enter_context(patch.object(canonical, 'verify_canonical_text',
        probe.wrap(canonical.verify_canonical_text, 'canonical_verify', text_key, lambda r:r is not None)))
    stack.enter_context(patch.object(canonical.PROOFS, 'prove',
        probe.wrap(canonical.PROOFS.prove, 'canonical_request', successful=lambda r:r is not None)))
    stack.enter_context(patch.object(store, 'materialize',
        probe.wrap(store.materialize, 'materialize', root_key)))
    stack.enter_context(patch.object(store, 'authenticated_nodes',
        probe.wrap(store.authenticated_nodes, 'authenticate')))
    stack.enter_context(patch.object(runtime, 'release_snapshot_saved_text',
        probe.wrap(runtime.release_snapshot_saved_text, 'release')))
    for name,label in (('_prevalidate_cold_global_lineage','cold_prepass'),
                       ('_prevalidate_unproven_oldest_first','cold_ancestor_validation')):
        original = getattr(repository, name)
        stack.enter_context(patch.object(repository,name,probe.phase(original,label)))


def selftest():
    probe = Probe(limit=1)
    def verifier(text):
        return text != 'bad'
    fn=probe.wrap(verifier,'canonical_verify',text_key,bool)
    probe.phase(fn,'cold_prepass')('hello')
    probe.phase(fn,'cold_ancestor_validation')('hello')
    fn('world');fn('bad')
    rows={(r['kind'],r['phase']):r for r in probe.report()['rows']}
    assert rows['canonical_verify','cold_ancestor_validation']['repeat_from_cold_prepass']==1
    assert rows['canonical_verify','cold_ancestor_validation']['repeat_chars']==5
    assert rows['canonical_verify','ordinary']['untracked']==1
    assert rows['canonical_verify','ordinary']['unsuccessful']==1
    assert PHASE.get()=='ordinary' and len(probe.seen)==1
    # Wrapper must preserve exception behavior and reset the phase on failure.
    def fail():
        raise ValueError('sentinel')
    try:
        probe.phase(fail,'failure')()
    except ValueError as exc:
        assert str(exc)=='sentinel'
    else:
        raise AssertionError('exception swallowed')
    assert PHASE.get()=='ordinary'
    print(json.dumps(probe.report(), indent=2))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--selftest',action='store_true')
    p.add_argument('--fixture',type=Path);p.add_argument('--metadata',type=Path)
    p.add_argument('--output',type=Path,help='new directory for measurement and counters')
    a=p.parse_args()
    if a.selftest:
        selftest();return 0
    if not all((a.fixture,a.metadata,a.output)):
        p.error('fixture, metadata and output required')
    # Import the existing production fixture runner first; it installs checkout
    # paths, copies the DB, checks SHA and compares the full HTTP DTO.
    import measure_cold_tour_read as measure
    from beta_engine.infrastructure.db import canonical_text, saved_v2_store, native_fork_runtime_state
    from beta_engine.infrastructure.db.repositories import SimulationPersistenceRepository
    a.output.mkdir(mode=0o700,parents=False,exist_ok=False)
    probe=Probe()
    try:
        with ExitStack() as stack:
            install(stack,probe,canonical_text,saved_v2_store,SimulationPersistenceRepository,native_fork_runtime_state)
            return measure.main([str(a.fixture),str(a.metadata),str(a.output/'measurement.json')])
    finally:
        (a.output/'repeat-probe.json').write_text(json.dumps(probe.report(),indent=2)+'\n')


if __name__=='__main__':
    raise SystemExit(main())
