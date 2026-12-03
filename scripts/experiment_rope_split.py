"""DO NOT MERGE: split oversized batches, measure alternate layouts and windows."""
import argparse
import json
from pathlib import Path
import resource
import sqlite3
import statistics
import subprocess
import sys
import time

from experiment_cold_sealed_projection import http_read
from experiment_native_rope_prefix import RUN, fixture, load_store, sha

MIB = 1024 * 1024


def prefetch(st, db, fetch, cache, verified, roots, budget, c):
    pending = list(dict.fromkeys(roots))
    while pending:
        following = set()
        missing = [d for d in pending if verified.get(d) is None]
        for start in range(0, len(missing), 32):
            chunk = missing[start:start + 32]
            c['size_sql'] += 1
            sizes = dict(db.execute('SELECT digest,length(CAST(body AS BLOB)) FROM saved_revision_nodes WHERE run_id=? AND digest IN (SELECT value FROM json_each(?))', (RUN, json.dumps(chunk))))
            if set(sizes) != set(chunk) or any(type(n) is not int for n in sizes.values()):
                raise st.SavedV2IntegrityError('missing node')
            while chunk:
                cap = min(4*MIB, (budget*3//4-cache.node_chars)//3)
                n, total = 0, 0
                for d in chunk:
                    if total + sizes[d] > cap:
                        break
                    total += sizes[d]; n += 1
                if not n:
                    return False
                if n < len(chunk):
                    c['splits'] += 1
                part, chunk = chunk[:n], chunk[n:]
                found = fetch(RUN, part)
                c['max_batch'] = max(c['max_batch'], total)
                for d in part:
                    body = found.get(d)
                    if type(body) is not str:
                        raise st.SavedV2IntegrityError('missing body')
                    parsed = st.BODIES.parsed_if_identical(RUN, d, body)
                    if parsed is None:
                        if st.sha256_hex(body) != d:
                            raise st.SavedV2IntegrityError('altered body')
                        parsed = st.parse_node(body)
                        st.BODIES.remember(RUN, d, body, parsed)
                    verified[d] = parsed
                    if verified.get(d) is None:
                        return False
                    for child in parsed[1]:
                        following.add(child)
                        if len(following) > 4096:
                            return False
                del found
        pending = sorted(d for d in following if verified.get(d) is None)
    return True


def read(st, path, budget, window, c):
    st.SNAPSHOT_NODE_CHARS = budget
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True) as db:
        db.execute('BEGIN')
        rows = db.execute('SELECT * FROM revisions ORDER BY seq').fetchall()
        descriptors = []
        for i,(seq,parent,env,expected) in enumerate(rows):
            if seq != i or parent != (i-1 if i else None):
                raise ValueError('lineage')
            root, chars = st.parse_envelope(env, run_id=RUN)
            descriptors.append((root,chars,expected))
        if not descriptors:
            raise ValueError('empty lineage')
        cache = st.SnapshotCache(0); verified = st._RunView(cache,RUN)
        source = st.connection_fetch(db)
        def fetch(run_id,digests):
            found=source(run_id,digests)
            c['body_sql']+=1; c['nodes']+=len(found); c['chars']+=sum(map(len,found.values()))
            return found
        active = window > 0 and budget >= 16*MIB
        c['bypass'] = int(window>0 and not active)
        step = window or 64
        for i in range(0,len(descriptors),step):
            batch=descriptors[i:i+step]
            if active:
                active=prefetch(st,db,fetch,cache,verified,[r[0] for r in batch],budget,c)
                c['stops']+=int(not active)
            for root,chars,expected in batch:
                text=st.materialize(fetch,run_id=RUN,root=root,expected_chars=chars,verified=verified)
                if st.sha256_hex(text)!=expected:
                    raise ValueError('logical digest')
                c['materialized']+=1
        c['charge']=cache.node_chars
        assert c['charge']<=budget
        return text.encode()


def low_fixture(st,path):
    with sqlite3.connect(path) as db:
        db.executescript('CREATE TABLE saved_revision_nodes(run_id TEXT,digest TEXT,body TEXT,PRIMARY KEY(run_id,digest)); CREATE TABLE revisions(seq INTEGER PRIMARY KEY,parent INTEGER,envelope TEXT,logical TEXT);')
        def emit(parts):
            body=st.node_body('v',parts); d=st.sha256_hex(body)
            db.execute('INSERT OR IGNORE INTO saved_revision_nodes VALUES (?,?,?)',(RUN,d,body)); return d
        for i in range(128):
            values=[st.canonical(str(i)+':'+str(j)+'x'*16384) for j in range(8)]
            children=[emit([v]) for v in values]
            root=emit(['[',*sum(([',' if j else '',('ref',d)] for j,d in enumerate(children)),[]),']'])
            text='['+','.join(values)+']'
            db.execute('INSERT INTO revisions VALUES (?,?,?,?)',(i,i-1 if i else None,st.envelope_text(run_id=RUN,root=root,chars=len(text)),st.sha256_hex(text)))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['worker','matrix']);p.add_argument('--store',type=Path,default=Path(__file__).resolve().parents[1]/'src/beta_engine/infrastructure/db/saved_v2_store.py')
    p.add_argument('--output',type=Path);p.add_argument('--db',type=Path);p.add_argument('--budget',type=int);p.add_argument('--window',type=int);p.add_argument('--layout',choices=['shared','low']);a=p.parse_args();st=load_store(a.store)
    if a.action=='worker':
        c=dict(body_sql=0,size_sql=0,nodes=0,chars=0,splits=0,max_batch=0,stops=0,materialized=0)
        t,cpu=time.perf_counter(),time.process_time();raw,http=http_read(lambda:read(st,a.db,a.budget,a.window,c))
        print(json.dumps(dict(window=a.window,http=http,wall=time.perf_counter()-t,cpu=time.process_time()-cpu,rss=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,sha=sha(raw),**c)));return
    out=a.output.resolve();out.mkdir(mode=0o700);path=out/'fixture.db'
    (low_fixture(st,path) if a.layout=='low' else fixture(st,path,0,128))
    before=sha(path.read_bytes());rows=[];negative={}
    def run(db,budget,window,reject=False):
        t=time.perf_counter();r=subprocess.run([sys.executable,str(Path(__file__).resolve()),'worker','--store',str(a.store.resolve()),'--db',str(db),'--budget',str(budget),'--window',str(window)],capture_output=True,text=True,timeout=60)
        elapsed=time.perf_counter()-t
        if reject:
            assert r.returncode and 'HTTP Error 409' in r.stderr,r.stderr
            return 409
        r.check_returncode();x=json.loads(r.stdout);x.update(budget=budget,process=elapsed);return x
    for budget in (128*MIB,32*MIB,8*MIB):
        for windows in ((0,16,32,64),(64,32,16,0)):
            for window in windows:
                rows.append(run(path,budget,window))
                (out/'samples.json').write_text(json.dumps(rows,indent=2))
    assert len({r['sha'] for r in rows})==1
    assert all(r['materialized']==128 and r['max_batch']<=4*MIB for r in rows)
    assert len({(r['body_sql'],r['chars'],r['size_sql']) for r in rows if r['budget']==8*MIB})==1
    import shutil
    with sqlite3.connect(path) as db:
        root,_=st.parse_envelope(db.execute('SELECT envelope FROM revisions WHERE seq=1').fetchone()[0],run_id=RUN)
        def children(d):return st.parse_node(db.execute('SELECT body FROM saved_revision_nodes WHERE run_id=? AND digest=?',(RUN,d)).fetchone()[0])[1]
        leaf=children(root)[0] if a.layout=='low' else children(children(root)[1])[0]
    for kind,sql in [('altered',"UPDATE saved_revision_nodes SET body=body||' ' WHERE run_id=? AND digest=?"),('missing','DELETE FROM saved_revision_nodes WHERE run_id=? AND digest=?')]:
        bad=out/(kind+'.db');shutil.copyfile(path,bad)
        with sqlite3.connect(bad) as db:assert db.execute(sql,(RUN,leaf)).rowcount==1
        for budget in (128*MIB,8*MIB):
            for window in (0,64):negative[f'{kind}_{budget}_{window}']=run(bad,budget,window,True)
        bad.unlink()
    assert sha(path.read_bytes())==before
    metrics=('http','cpu','process','rss','body_sql','size_sql','chars','splits','max_batch','stops','charge')
    med={str(b//MIB):{str(w):{k:statistics.median(r[k] for r in rows if r['budget']==b and r['window']==w) for k in metrics} for w in (0,16,32,64)} for b in (128*MIB,32*MIB,8*MIB)}
    result=dict(layout=a.layout,fixture_sha=before,store_sha=sha(a.store.read_bytes()),rows=rows,medians=med,negative=negative)
    (out/'results.json').write_text(json.dumps(result,indent=2));print(json.dumps(med,indent=2))


if __name__=='__main__':
    main()
