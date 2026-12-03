"""DO NOT MERGE: paired confirmation of window 16 and pressure fallback."""
import argparse
import json
from pathlib import Path
import random
import resource
import statistics
import subprocess
import sys
import time

import experiment_rope_split as split
from experiment_cold_sealed_projection import http_read
from experiment_native_rope_prefix import fixture, load_store, sha


def worker(a, st):
    c = dict(body_sql=0, size_sql=0, nodes=0, chars=0, splits=0, max_batch=0,
             stops=0, materialized=0, size_seconds=0.0)
    original = split.prefetch

    class TimedSizes:
        def __init__(self, db):
            self.db = db

        def execute(self, sql, args):
            t = time.perf_counter()
            rows = self.db.execute(sql, args).fetchall()
            c['size_seconds'] += time.perf_counter() - t
            return rows

    def timed(st, db, fetch, cache, verified, roots, budget, counters):
        return original(st, TimedSizes(db), fetch, cache, verified, roots, budget, counters)

    split.prefetch = timed
    t, cpu = time.perf_counter(), time.process_time()
    raw, latency = http_read(lambda: split.read(st, a.db, a.budget, a.window, c))
    print(json.dumps(dict(window=a.window, http=latency, wall=time.perf_counter()-t,
                          cpu=time.process_time()-cpu, rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          sha=sha(raw), **c)))


def matrix(a, st):
    out = a.output.resolve(); out.mkdir(mode=0o700)
    db = out/'fixture.db'
    fixture(st, db, 0, 128) if a.layout == 'shared' else split.low_fixture(st, db)
    before = sha(db.read_bytes())
    rng = random.Random(1988)
    rows = []
    for i in range(a.pairs):
        windows = [0, 16]; rng.shuffle(windows)
        for window in windows:
            argv = [sys.executable, str(Path(__file__).resolve()), 'worker', '--store', str(a.store.resolve()),
                    '--db', str(db), '--budget', str(a.budget), '--window', str(window)]
            t = time.perf_counter(); p = subprocess.run(argv, capture_output=True, text=True, timeout=60)
            elapsed = time.perf_counter()-t
            p.check_returncode(); row = json.loads(p.stdout); row.update(pair=i, process=elapsed)
            rows.append(row)
            (out/'samples.json').write_text(json.dumps(rows, indent=2)+'\n')
    assert len({r['sha'] for r in rows}) == 1
    assert all(r['materialized']==128 and r['max_batch']<=4*split.MIB and r['charge']<=a.budget for r in rows)
    assert sha(db.read_bytes())==before
    if a.budget==16*split.MIB and a.layout=='shared':
        assert all(r['stops']==1 for r in rows if r['window']==16), 'pressure scenario did not abort'
    keys = ('http','cpu','process','rss','body_sql','size_sql','size_seconds','chars','splits','max_batch','stops','charge')
    med = {str(w):{k:statistics.median(r[k] for r in rows if r['window']==w) for k in keys} for w in (0,16)}
    pairs = [{r['window']:r for r in rows if r['pair']==i} for i in range(a.pairs)]
    effects = {k:[(p[16][k]/p[0][k]-1)*100 for p in pairs] for k in ('http','cpu','process','rss')}
    result = dict(layout=a.layout, budget=a.budget, fixture_sha=before, store_sha=sha(a.store.read_bytes()),
                  rows=rows, medians=med, paired_pct=effects,
                  paired_median_pct={k:statistics.median(v) for k,v in effects.items()},
                  wins={k:sum(x<0 for x in v) for k,v in effects.items()})
    (out/'results.json').write_text(json.dumps(result, indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='rows'}, indent=2))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('action', choices=['worker','matrix'])
    p.add_argument('--store', type=Path, default=Path(__file__).resolve().parents[1]/'src/beta_engine/infrastructure/db/saved_v2_store.py')
    p.add_argument('--output', type=Path); p.add_argument('--db', type=Path)
    p.add_argument('--budget', type=int, required=True); p.add_argument('--window', type=int)
    p.add_argument('--layout', choices=['shared','low'], default='shared'); p.add_argument('--pairs', type=int, default=7)
    a = p.parse_args(); st = load_store(a.store)
    (worker if a.action=='worker' else matrix)(a, st)


if __name__=='__main__':
    main()
