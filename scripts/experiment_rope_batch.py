"""DO NOT MERGE. Snapshot-local multi-root prefetch; no persisted trust."""
import argparse
import json
from pathlib import Path
import resource
import shutil
import sqlite3
import statistics
import subprocess
import sys
import time

from experiment_cold_sealed_projection import http_read
from experiment_native_rope_prefix import RUN, fixture, load_store, sha


def prefetch(st, fetch, verified, roots, counters):
    pending = list(dict.fromkeys(roots))
    while pending:
        following = []
        missing = [d for d in pending if verified.get(d) is None]
        for start in range(0, len(missing), 32):
            chunk = missing[start:start + 32]
            found = fetch(RUN, chunk)
            for d in chunk:
                body = found.get(d)
                if type(body) is not str or st.sha256_hex(body) != d:
                    raise st.SavedV2IntegrityError('missing or altered prefetched node')
                parsed = st.parse_node(body)
                verified[d] = parsed
                if verified.get(d) is None:
                    counters['budget_stops'] += 1
                    return False
                following.extend(parsed[1])
        # Ordinary materialization still traverses cached nodes as needed.
        pending = list(dict.fromkeys(d for d in following if verified.get(d) is None))
    return True


def read(st, path, mode, budget, counters):
    st.SNAPSHOT_NODE_CHARS = budget
    with sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True) as db:
        db.execute('BEGIN')
        rows = db.execute('SELECT * FROM revisions ORDER BY seq').fetchall()
        if not rows:
            raise ValueError('empty lineage')
        descriptors = []
        for i, (seq, parent, envelope, expected) in enumerate(rows):
            if seq != i or parent != (i - 1 if i else None):
                raise ValueError('lineage')
            root, chars = st.parse_envelope(envelope, run_id=RUN)
            descriptors.append((root, chars, expected))
        cache = st.SnapshotCache(0)
        verified = st._RunView(cache, RUN)
        source = st.connection_fetch(db)
        def fetch(run_id, digests):
            found = source(run_id, digests)
            counters['fetch_calls'] += 1
            counters['fetched_nodes'] += len(found)
            counters['fetched_chars'] += sum(map(len, found.values()))
            return found
        can_prefetch = mode == 'batch'
        for start in range(0, len(descriptors), 64):
            window = descriptors[start:start + 64]
            if can_prefetch:
                t = time.perf_counter()
                can_prefetch = prefetch(st, fetch, verified, [r[0] for r in window], counters)
                counters['prefetch_s'] += time.perf_counter() - t
            for root, chars, expected in window:
                text = st.materialize(fetch, run_id=RUN, root=root, expected_chars=chars, verified=verified)
                if st.sha256_hex(text) != expected:
                    raise ValueError('logical digest')
                counters['materialized'] += 1
                counters['logical_chars'] += len(text)
        counters['cache_charge'] = cache.node_chars
        assert cache.node_chars <= budget
        return text.encode()


def worker(a, st):
    counters = dict(fetch_calls=0, fetched_nodes=0, fetched_chars=0, materialized=0,
                    logical_chars=0, budget_stops=0, prefetch_s=0)
    t, cpu = time.perf_counter(), time.process_time()
    raw, latency = http_read(lambda: read(st, a.db, a.mode, a.budget, counters))
    print(json.dumps(dict(mode=a.mode, budget=a.budget, http_s=latency,
                          wall_s=time.perf_counter()-t, cpu_s=time.process_time()-cpu,
                          rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                          response_sha256=sha(raw), **counters)))


def matrix(a, st):
    out = a.output.resolve(); out.mkdir(mode=0o700)
    path = out/'fixture.db'; fixture(st, path, 0, 128)
    with sqlite3.connect(path) as db:
        for run in (RUN, 'foreign'):
            db.execute('INSERT INTO saved_revision_nodes VALUES (?,?,?)', (run, '0'*64, 'bad-unreachable'))
    before = sha(path.read_bytes())
    budgets = [128*1024*1024, 2*1024*1024]
    def run(mode, db, budget, reject=False):
        args = [sys.executable, str(Path(__file__).resolve()), 'worker', '--store', str(a.store.resolve()),
                '--db', str(db), '--mode', mode, '--budget', str(budget)]
        t = time.perf_counter(); p = subprocess.run(args, capture_output=True, text=True, timeout=60)
        elapsed = time.perf_counter()-t
        if reject:
            if not p.returncode or 'HTTP Error 409' not in p.stderr:
                raise RuntimeError(p.stderr)
            return 409
        p.check_returncode(); row = json.loads(p.stdout); row['process_s'] = elapsed
        return row
    rows = []
    for budget in budgets:
        for i in range(3):
            for mode in ('baseline','batch') if i%2==0 else ('batch','baseline'):
                rows.append(run(mode, path, budget))
    assert len({r['response_sha256'] for r in rows}) == 1
    assert all(r['materialized'] == 128 for r in rows)
    assert all(r['budget_stops'] == (r['budget']==budgets[1] and r['mode']=='batch') for r in rows)
    with sqlite3.connect(path) as db:
        envelope = db.execute('SELECT envelope FROM revisions WHERE seq=1').fetchone()[0]
        root,_ = st.parse_envelope(envelope,run_id=RUN)
        def children(d):
            return st.parse_node(db.execute('SELECT body FROM saved_revision_nodes WHERE run_id=? AND digest=?',(RUN,d)).fetchone()[0])[1]
        old_leaf = children(children(root)[1])[0]
    negatives = {}
    for label,sql,params in [('altered_leaf',"UPDATE saved_revision_nodes SET body=body||' ' WHERE run_id=? AND digest=?",(RUN,old_leaf)),
                             ('missing_leaf','DELETE FROM saved_revision_nodes WHERE run_id=? AND digest=?',(RUN,old_leaf)),
                             ('foreign_leaf',"UPDATE saved_revision_nodes SET run_id='foreign' WHERE run_id=? AND digest=?",(RUN,old_leaf)),
                             ('bad_digest',"UPDATE revisions SET logical='0' WHERE seq=127",()),
                             ('bad_size',"UPDATE revisions SET envelope=json_set(envelope,'$.saved_v2.chars',1) WHERE seq=1",())]:
        bad = out/(label+'.db'); shutil.copyfile(path,bad)
        with sqlite3.connect(bad) as db:
            assert db.execute(sql,params).rowcount == 1
        for budget in budgets:
            for mode in ('baseline','batch'):
                negatives[f'{label}_{budget}_{mode}'] = run(mode,bad,budget,reject=True)
        bad.unlink()
    assert sha(path.read_bytes()) == before
    metrics = ('http_s','wall_s','cpu_s','rss_kib','process_s','fetch_calls','fetched_nodes','fetched_chars','materialized','logical_chars','cache_charge','prefetch_s','budget_stops')
    med = {str(b):{mode:{k:statistics.median(r[k] for r in rows if r['mode']==mode and r['budget']==b) for k in metrics} for mode in ('baseline','batch')} for b in budgets}
    result = dict(store_sha256=sha(a.store.read_bytes()),fixture_sha256=before,fixture_bytes=path.stat().st_size,rows=rows,medians=med,negative_checks=negatives,python=sys.version,platform=sys.platform)
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['matrix','worker'])
    p.add_argument('--store',type=Path,default=Path(__file__).resolve().parents[1]/'src/beta_engine/infrastructure/db/saved_v2_store.py')
    p.add_argument('--output',type=Path);p.add_argument('--db',type=Path)
    p.add_argument('--mode',choices=['baseline','batch']);p.add_argument('--budget',type=int,default=128*1024*1024)
    a=p.parse_args();st=load_store(a.store)
    (matrix if a.action=='matrix' else worker)(a,st)


if __name__=='__main__':
    main()
