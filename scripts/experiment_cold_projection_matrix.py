"""DO NOT MERGE. Fresh-process matrix for the sealed backup experiment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import shutil
import sqlite3
import statistics
import subprocess
import sys
import time

from experiment_cold_sealed_projection import canonical, digest


def damage(source, target, backend, position):
    shutil.copyfile(source, target)
    with sqlite3.connect(target) as db:
        if backend == 'synthetic':
            rows = db.execute('SELECT b FROM revisions ORDER BY seq').fetchall()
            key = rows[position(len(rows))][0]
            body = db.execute('SELECT body FROM nodes WHERE digest=?', (key,)).fetchone()[0]
            count = db.execute('UPDATE nodes SET body=? WHERE digest=?', (body + b'!', key)).rowcount
        else:
            head = db.execute("SELECT saved_head_revision_id FROM run_branches WHERE run_id='run' AND branch_id='branch'").fetchone()[0]
            rows = dict((rid, (parent, payload)) for rid, parent, payload in db.execute(
                "SELECT revision_id,parent_revision_id,payload_json FROM branch_saved_revisions WHERE run_id='run'"))
            lineage = []
            while head is not None:
                if head in lineage:
                    raise ValueError('cycle')
                lineage.append(head)
                head = rows[head][0]
            lineage.reverse()
            key = json.loads(rows[lineage[position(len(lineage))]][1])['saved_v2']['root']
            db.execute('DROP TRIGGER IF EXISTS saved_revision_nodes_no_update')
            count = db.execute("UPDATE saved_revision_nodes SET body=body || ' ' WHERE run_id='run' AND digest=?", (key,)).rowcount
        if count != 1:
            raise ValueError('damage did not change exactly one node')


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('source', type=Path)
    p.add_argument('output', type=Path, help='new private directory')
    p.add_argument('--build', required=True)
    p.add_argument('--backend', choices=['synthetic', 'production'], default='production')
    p.add_argument('--metadata', type=Path, help='retained fixture metadata with sha256 and expected_inspection')
    p.add_argument('--pairs', type=int, default=3)
    a = p.parse_args()
    if a.pairs < 2:
        p.error('at least two pairs')
    src = a.source.resolve(strict=True)
    initial = digest(src)
    expected = None
    if a.metadata:
        metadata = json.loads(a.metadata.read_text())
        if metadata['sha256'] != initial:
            raise ValueError('fixture digest mismatch')
        expected = metadata['expected_inspection']
    out = a.output.resolve()
    out.mkdir(mode=0o700, parents=False, exist_ok=False)
    snapshot, key, sidecar = (out / n for n in ('snapshot.db', 'key', 'projection'))
    t = time.perf_counter()
    shutil.copyfile(src, snapshot)
    copy_s = time.perf_counter() - t
    if digest(snapshot) != initial or digest(src) != initial:
        raise ValueError('copy mismatch')
    with key.open('xb') as f:
        os.fchmod(f.fileno(), 0o600)
        f.write(os.urandom(32))
    script = Path(__file__).with_name('experiment_cold_sealed_projection.py')
    rows, negatives = [], {}

    def run(mode, path=snapshot, build=a.build, reject=False):
        argv = [sys.executable, str(script), mode, str(path), str(sidecar), str(key), '--backend', a.backend, '--build', build]
        start = time.perf_counter()
        proc = subprocess.run(argv, capture_output=True, text=True, timeout=3600)
        wall = time.perf_counter() - start
        if reject:
            if proc.returncode == 0 or 'HTTP Error 409' not in proc.stderr:
                raise RuntimeError(f'expected HTTP 409: {mode}, {proc.stderr[-1200:]}')
            return {'http_status': 409, 'process_wall_s': wall}
        proc.check_returncode()
        row = json.loads(proc.stdout)
        row['process_wall_s'] = wall
        rows.append(row)
        return row

    run('prepare')
    for i in range(a.pairs):
        for mode in (('baseline', 'projected') if i % 2 == 0 else ('projected', 'baseline')):
            run(mode)
    if len({r['response_sha256'] for r in rows}) != 1:
        raise ValueError('full response bytes differ')
    import base64
    payload = json.loads(sidecar.read_bytes().split(b'\n', 1)[1])
    response = base64.b64decode(payload['response'], validate=True)
    if hashlib.sha256(response).hexdigest() != rows[0]['response_sha256']:
        raise ValueError('sealed response hash mismatch')
    if expected is not None and canonical(json.loads(response)) != canonical(expected):
        raise ValueError('retained expected inspection differs')
    for label, position in [('old', lambda n: 1), ('middle', lambda n: n // 2)]:
        bad = out / (label + '.db')
        damage(snapshot, bad, a.backend, position)
        for mode in ('baseline', 'projected'):
            negatives[label + '_' + mode] = run(mode, bad, reject=True)
        bad.unlink()
    original = sidecar.read_bytes()
    try:
        sidecar.write_bytes(original[:-1] + bytes([original[-1] ^ 1]))
        negatives['projection'] = run('projected', reject=True)
    finally:
        sidecar.write_bytes(original)
    # The production CLI rejects a wrong checkout before HTTP; exercise the
    # actual projection binding using the same build and a newly MACed sidecar.
    import hmac
    payload['build'] += '-wrong'
    data = canonical(payload)
    try:
        sidecar.write_bytes(hmac.digest(key.read_bytes(), data, 'sha256').hex().encode() + b'\n' + data)
        negatives['build'] = run('projected', reject=True)
    finally:
        sidecar.write_bytes(original)
    if digest(src) != initial or digest(snapshot) != initial:
        raise ValueError('source was modified')
    metrics = ('http_s', 'wall_s', 'process_wall_s', 'cpu_s', 'peak_rss_kib')
    med = {mode: {m: statistics.median(r[m] for r in rows if r['mode'] == mode) for m in metrics}
           for mode in ('baseline', 'projected', 'prepare')}
    costs = [{'opens': n, 'baseline_s': n * med['baseline']['process_wall_s'],
              'prepared_s': copy_s + med['prepare']['process_wall_s'] + n * med['projected']['process_wall_s']}
             for n in (1, 2, 3, 5, 10)]
    result = {'backend': a.backend, 'build': a.build, 'source_sha256': initial,
              'source_bytes': src.stat().st_size, 'projection_bytes': sidecar.stat().st_size,
              'copy_s': copy_s, 'expected_metadata_checked': expected is not None,
              'python': sys.version, 'platform': list(os.uname()), 'rows': rows,
              'medians': med, 'costs': costs, 'negative_checks': negatives}
    (out / 'results.json').write_text(json.dumps(result, indent=2) + '\n')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
