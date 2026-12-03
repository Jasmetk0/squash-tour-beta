"""DO NOT MERGE: sealed, immutable snapshot projection experiment, not live API."""
import argparse
import base64
import hashlib
import hmac
import json
import os
from pathlib import Path
import resource
import shutil
import sqlite3
import subprocess
import sys
import tempfile
import threading
import time
from http.server import BaseHTTPRequestHandler, HTTPServer
from urllib.request import urlopen

ROUTE = '/admin/runs/run/branches/branch/calendar-tour'


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def digest(path):
    # Only for a stable, externally immutable standalone backup, NOT a live DB.
    for suffix in ('-wal', '-journal', '-shm'):
        if Path(str(path) + suffix).exists():
            raise ValueError('SQLite sidecar present')
    with path.open('rb') as f:
        before = os.fstat(f.fileno())
        value = hashlib.file_digest(f, 'sha256').hexdigest()
        after = os.fstat(f.fileno())
    def stamp(s):
        return (s.st_dev, s.st_ino, s.st_size, s.st_mtime_ns, s.st_ctime_ns)
    if stamp(before) != stamp(after) or stamp(after) != stamp(path.stat()):
        raise ValueError('source changed during scan')
    return value


def synthetic_fixture(path):
    # Deliberately synthetic: shared 1 MiB JSON value and 120 unique 128 KiB values.
    with sqlite3.connect(path) as db:
        db.executescript('CREATE TABLE nodes (digest TEXT PRIMARY KEY, body BLOB);'
                         'CREATE TABLE revisions (seq INTEGER PRIMARY KEY, parent INTEGER, a TEXT, b TEXT, logical TEXT);')
        common = canonical('x' * 1048576)
        db.execute('INSERT INTO nodes VALUES (?,?)', (sha(common), common))
        for i in range(120):
            unique = canonical(str(i) + 'y' * 131072)
            db.execute('INSERT INTO nodes VALUES (?,?)', (sha(unique), unique))
            db.execute('INSERT INTO revisions VALUES (?,?,?,?,?)',
                       (i, i-1 if i else None, sha(common), sha(unique), sha(b'[' + common + b',' + unique + b']')))


def synthetic_read(path):
    with sqlite3.connect(path.as_uri() + '?mode=ro', uri=True) as db:
        last = None
        for i, parent, a, b, expected in db.execute('SELECT * FROM revisions ORDER BY seq'):
            if i != (0 if last is None else last + 1) or parent != last:
                raise ValueError('lineage')
            values = []
            for key in (a, b):
                row = db.execute('SELECT body FROM nodes WHERE digest=?', (key,)).fetchone()
                if row is None or sha(row[0]) != key:
                    raise ValueError('node corruption')
                values.append(row[0])
            raw = b'[' + b','.join(values) + b']'
            if sha(raw) != expected:
                raise ValueError('logical hash')
            view = json.loads(raw)
            last = i
        if last is None:
            raise ValueError('empty history')
        return canonical({'saved': True, 'head': last, 'data': view})


def http_read(operation):
    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *_):
            pass
        def do_GET(self):
            try:
                if self.path != ROUTE:
                    raise ValueError('route')
                raw, status = operation(), 200
            except (ValueError, OSError, sqlite3.Error) as e:
                raw, status = canonical({'error': str(e)}), 409
            self.send_response(status)
            self.send_header('Content-Type', 'application/json')
            self.send_header('Content-Length', str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)
    with HTTPServer(('127.0.0.1', 0), Handler) as server:
        worker = threading.Thread(target=server.handle_request)
        worker.start()
        started = time.perf_counter()
        try:
            with urlopen(f'http://127.0.0.1:{server.server_port}' + ROUTE, timeout=3600) as response:
                return response.read(), time.perf_counter() - started
        finally:
            worker.join()


def baseline(path, backend):
    if backend == 'synthetic':
        return http_read(lambda: synthetic_read(path))
    root = Path(__file__).resolve().parents[1]
    sys.path[:0] = [str(root / 'src'), str(root)]
    from tests.api.test_saved_revision_history_api import ApiServer
    with tempfile.TemporaryDirectory() as tmp:
        copy = Path(tmp) / 'fixture.sqlite'
        shutil.copyfile(path, copy)
        with ApiServer(database_url=f'sqlite:///{copy}') as server:
            started = time.perf_counter()
            with urlopen(server.base_url + ROUTE, timeout=3600) as response:
                return response.read(), time.perf_counter() - started


def seal(path, sidecar, key, build, backend):
    before = digest(path)
    raw, latency = baseline(path, backend)
    if digest(path) != before:
        raise ValueError('source changed during preparation')
    data = canonical({'version': 1, 'source': before, 'route': ROUTE, 'build': build,
                      'backend': backend, 'response': base64.b64encode(raw).decode()})
    sidecar.write_bytes(hmac.digest(key, data, 'sha256').hex().encode() + b'\n' + data)
    return raw, latency


def projected(path, sidecar, key, build, backend):
    tag, data = sidecar.read_bytes().split(b'\n', 1)
    if not hmac.compare_digest(tag, hmac.digest(key, data, 'sha256').hex().encode()):
        raise ValueError('invalid projection MAC')
    obj = json.loads(data)
    if (obj['version'], obj['route'], obj['build'], obj['backend'], obj['source']) != (1, ROUTE, build, backend, digest(path)):
        raise ValueError('projection does not match snapshot/context')
    return base64.b64decode(obj['response'], validate=True)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('mode', choices=['fixture', 'baseline', 'prepare', 'projected'])
    p.add_argument('db', type=Path)
    p.add_argument('sidecar', type=Path)
    p.add_argument('key', type=Path)
    p.add_argument('--backend', choices=['synthetic', 'production'], default='synthetic')
    p.add_argument('--build', required=True)
    a = p.parse_args()
    path = a.db.resolve()
    if a.mode == 'fixture':
        synthetic_fixture(path)
        return
    if a.backend == 'production':
        root = Path(__file__).resolve().parents[1]
        actual = subprocess.check_output(['git', '-C', str(root), 'rev-parse', 'HEAD'], text=True).strip()
        if a.build != actual or subprocess.run(['git', '-C', str(root), 'diff', '--quiet', 'HEAD', '--', 'src', 'tests'], check=False).returncode:
            raise ValueError('production checkout/build mismatch')
    started, cpu = time.perf_counter(), time.process_time()
    if a.mode == 'baseline':
        raw, latency = baseline(path, a.backend)
    else:
        key = a.key.read_bytes()
        if len(key) < 32:
            raise ValueError('key must be >=32 bytes, trusted external storage')
        if a.mode == 'prepare':
            raw, latency = seal(path, a.sidecar, key, a.build, a.backend)
        else:
            raw, latency = http_read(lambda: projected(path, a.sidecar, key, a.build, a.backend))
    print(json.dumps({'mode': a.mode, 'backend': a.backend, 'build': a.build,
                      'wall_s': time.perf_counter()-started, 'http_s': latency,
                      'cpu_s': time.process_time()-cpu, 'peak_rss_kib': resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                      'response_bytes': len(raw), 'response_sha256': sha(raw)}))


if __name__ == '__main__':
    main()
