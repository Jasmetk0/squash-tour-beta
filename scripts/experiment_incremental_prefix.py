"""DO NOT MERGE: synthetic prefix proof probe, not native Saved v2 or live API."""
import argparse
import hmac
import json
import os
from pathlib import Path
import resource
import sqlite3
import time

from experiment_cold_sealed_projection import canonical, digest, http_read, sha

CONTEXT = 'synthetic/run/branch/prefix-v1'


def load_proof(path, key, build):
    tag, data = path.read_bytes().split(b'\n', 1)
    if not hmac.compare_digest(tag, hmac.digest(key, data, 'sha256').hex().encode()):
        raise ValueError('proof MAC')
    value = json.loads(data)
    if value['context'] != CONTEXT or value['build'] != build:
        raise ValueError('proof context')
    return value['rows']


def save_proof(path, key, build, rows):
    data = canonical({'context': CONTEXT, 'build': build, 'rows': rows})
    tmp = path.with_suffix('.tmp')
    with tmp.open('xb') as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(hmac.digest(key, data, 'sha256').hex().encode() + b'\n' + data)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def read(path, prefix, counters):
    # Both modes share exact unique-node authentication in one SQLite snapshot.
    # Proof is trusted only for identical ordered row metadata and node digests.
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
        db.execute('BEGIN')
        rows = [list(r) for r in db.execute('SELECT * FROM revisions ORDER BY seq')]
        if not rows or len(rows) < len(prefix) or rows[:len(prefix)] != prefix:
            raise ValueError('history prefix changed or truncated')
        nodes = {}
        for i, (seq, parent, a, b, expected) in enumerate(rows):
            if seq != i or parent != (i - 1 if i else None):
                raise ValueError('lineage')
            for k in (a, b):
                if k not in nodes:
                    r = db.execute('SELECT body FROM nodes WHERE digest=?', (k,)).fetchone()
                    if r is None or sha(r[0]) != k:
                        raise ValueError('node corruption')
                    nodes[k] = r[0]
                    counters['node_bytes'] += len(r[0])
                    counters['nodes'] += 1
            # Materialize all unproven revisions and always the current head.
            if i >= len(prefix) or i == len(rows) - 1:
                raw = b'[' + nodes[a] + b',' + nodes[b] + b']'
                if sha(raw) != expected:
                    raise ValueError('logical hash')
                view = json.loads(raw)
                counters['logical_bytes'] += len(raw)
                counters['materialized'] += 1
        return canonical({'saved': True, 'head': rows[-1][0], 'data': view}), rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['baseline', 'prepare', 'incremental'])
    p.add_argument('db', type=Path)
    p.add_argument('key', type=Path)
    p.add_argument('prior', type=Path)
    p.add_argument('output', type=Path)
    p.add_argument('--build', default='synthetic-prefix-v1')
    a = p.parse_args()
    counters = dict(node_bytes=0, nodes=0, logical_bytes=0, materialized=0)
    rows = []
    started, cpu = time.perf_counter(), time.process_time()
    key = a.key.read_bytes()
    if len(key) < 32:
        raise ValueError('short proof key')
    # The source is required to be a closed standalone disposable backup.
    # The digest is an additional stability check, not the proof identity.
    before = digest(a.db)
    def operation():
        prefix = load_proof(a.prior, key, a.build) if a.mode == 'incremental' else []
        raw, validated = read(a.db.resolve(), prefix, counters)
        rows.extend(validated)
        return raw
    raw, latency = http_read(operation)
    if digest(a.db) != before:
        raise ValueError('source changed')
    if a.mode != 'baseline':
        save_proof(a.output, key, a.build, rows)
    print(json.dumps(dict(mode=a.mode, source_sha256=before, response_sha256=sha(raw),
                          wall_s=time.perf_counter()-started, http_s=latency,
                          cpu_s=time.process_time()-cpu, rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          **counters)))


if __name__ == '__main__':
    main()
