"""DO NOT MERGE. Real Saved v2 rope primitives, generated DAG, not native Tour."""
import argparse
import hashlib
import hmac
import importlib.util
import json
import os
from pathlib import Path
import resource
import shutil
import sqlite3
import statistics
import subprocess
import sys
import time

from experiment_cold_sealed_projection import http_read

RUN = 'experiment-run'
CONTEXT = 'rope-prefix-v1'


def load_store(path):
    spec = importlib.util.spec_from_file_location('experiment_store', path)
    store = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(store)
    return store


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':')).encode()


def fixture(st, path, start, end):
    with sqlite3.connect(path) as db:
        db.executescript('CREATE TABLE IF NOT EXISTS saved_revision_nodes (run_id TEXT, digest TEXT, body TEXT, PRIMARY KEY(run_id,digest)); CREATE TABLE IF NOT EXISTS revisions (seq INTEGER PRIMARY KEY, parent INTEGER, envelope TEXT, logical TEXT);')
        def emit(parts, kind='v'):
            body = st.node_body(kind, parts)
            digest = st.sha256_hex(body)
            db.execute('INSERT OR IGNORE INTO saved_revision_nodes VALUES (?,?,?)', (RUN, digest, body))
            return digest
        values = [st.canonical(str(i)+'x'*32768) for i in range(32)]
        leaves = [emit([value]) for value in values]
        groups = [emit(['[', *sum(([',' if j else '', ('ref', leaf)] for j, leaf in enumerate(leaves[i:i+8])), []), ']']) for i in range(0,32,8)]
        shared = emit(['[', *sum(([',' if j else '', ('ref', group)] for j,group in enumerate(groups)), []), ']'])
        shared_text = '['+','.join('['+','.join(values[i:i+8])+']' for i in range(0,32,8))+']'
        for i in range(start,end):
            unique_text = st.canonical(str(i)+'y'*131072)
            unique_leaf = emit([unique_text])
            unique_parent = emit(['[', ('ref', unique_leaf), ']'])
            root = emit(['[', ('ref',shared), ',', ('ref',unique_parent), ']'])
            text = '['+shared_text+',['+unique_text+']]'
            db.execute('INSERT INTO revisions VALUES (?,?,?,?)', (i,i-1 if i else None,st.envelope_text(run_id=RUN,root=root,chars=len(text)),st.sha256_hex(text)))


def proof_read(path, key, binding):
    tag, data = path.read_bytes().split(b'\n',1)
    if not hmac.compare_digest(tag,hmac.digest(key,data,'sha256').hex().encode()):
        raise ValueError('proof MAC')
    value = json.loads(data)
    if value['binding'] != binding:
        raise ValueError('proof binding')
    return value['rows']


def proof_write(path,key,binding,rows):
    data = canonical({'binding':binding,'rows':rows})
    temp = path.with_suffix('.tmp')
    with temp.open('xb') as f:
        os.fchmod(f.fileno(),0o600)
        f.write(hmac.digest(key,data,'sha256').hex().encode()+b'\n'+data)
        f.flush(); os.fsync(f.fileno())
    os.replace(temp,path)


def read(st, path, prefix, counters):
    # The cache is bounded by the actual store's budget; it exists only inside
    # this explicit read-only SQLite snapshot. No cache survives the process.
    with sqlite3.connect(path.as_uri()+'?mode=ro', uri=True) as db:
        db.execute('BEGIN')
        rows = [list(r) for r in db.execute('SELECT * FROM revisions ORDER BY seq')]
        if not rows or len(rows)<len(prefix) or rows[:len(prefix)]!=prefix:
            raise ValueError('prefix mismatch')
        verified = st._RunView(st.SnapshotCache(0),RUN)
        source = st.connection_fetch(db)
        def fetch(run_id,digests):
            found = source(run_id,digests)
            counters['fetch_calls'] += 1
            counters['fetched_nodes'] += len(found)
            counters['fetched_chars'] += sum(map(len,found.values()))
            return found
        for i,(seq,parent,envelope,expected) in enumerate(rows):
            if seq!=i or parent!=(i-1 if i else None):
                raise ValueError('lineage')
            root,chars = st.parse_envelope(envelope,run_id=RUN)
            if i<len(prefix) and i!=len(rows)-1:
                # Identical envelope/logical digest were fully checked by the
                # trusted issuer. Reauthenticate every reachable actual node.
                st.authenticated_nodes(fetch,run_id=RUN,root=root,verified=verified)
            else:
                text=st.materialize(fetch,run_id=RUN,root=root,expected_chars=chars,verified=verified)
                if st.sha256_hex(text)!=expected:
                    raise ValueError('logical digest')
                counters['materialized'] += 1
                counters['logical_chars'] += len(text)
        return text.encode(),rows


def worker(a,st):
    key=a.key.read_bytes()
    if len(key)<32:
        raise ValueError('short key')
    binding=[CONTEXT,RUN,sha(a.store.read_bytes())]
    counters=dict(fetch_calls=0,fetched_nodes=0,fetched_chars=0,materialized=0,logical_chars=0)
    validated=[]
    started,cpu=time.perf_counter(),time.process_time()
    def operation():
        prefix=proof_read(a.prior,key,binding) if a.mode=='incremental' else []
        raw,rows=read(st,a.db.resolve(),prefix,counters)
        validated.extend(rows)
        return raw
    raw,latency=http_read(operation)
    if a.mode!='baseline':
        proof_write(a.proof,key,binding,validated)
    print(json.dumps(dict(mode=a.mode,http_s=latency,wall_s=time.perf_counter()-started,cpu_s=time.process_time()-cpu,rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,response_sha256=sha(raw),**counters)))


def matrix(a,st):
    out=a.output.resolve(); out.mkdir(mode=0o700)
    key=out/'key';key.write_bytes(os.urandom(32));key.chmod(0o600)
    base=out/'120.db';fixture(st,base,0,120)
    final=out/'128.db';shutil.copyfile(base,final);fixture(st,final,120,128)
    before=sha(final.read_bytes());prior=out/'120.proof';proof=out/'128.proof'
    def run(mode,path,old=prior,new=proof,reject=False):
        argv=[sys.executable,str(Path(__file__).resolve()),'worker','--store',str(a.store.resolve()),'--mode',mode,'--db',str(path),'--key',str(key),'--prior',str(old),'--proof',str(new)]
        t=time.perf_counter();p=subprocess.run(argv,capture_output=True,text=True,timeout=60);elapsed=time.perf_counter()-t
        if reject:
            if not p.returncode or 'HTTP Error 409' not in p.stderr:
                raise RuntimeError(p.stderr)
            return 409
        p.check_returncode();row=json.loads(p.stdout);row['process_s']=elapsed;return row
    initial_a=run('baseline',base);prepare=run('prepare',base,new=prior)
    assert initial_a['response_sha256']==prepare['response_sha256']
    rows=[]
    for i in range(3):
        for mode in ('baseline','incremental') if i%2==0 else ('incremental','baseline'):
            rows.append(run(mode,final))
    assert len({x['response_sha256'] for x in rows})==1
    assert all(x['materialized']==(128 if x['mode']=='baseline' else 8) for x in rows)
    with sqlite3.connect(final) as db:
        _,_,envelope,_=db.execute('SELECT * FROM revisions WHERE seq=1').fetchone()
        root,_=st.parse_envelope(envelope,run_id=RUN)
        def children(d):
            return st.parse_node(db.execute('SELECT body FROM saved_revision_nodes WHERE run_id=? AND digest=?',(RUN,d)).fetchone()[0])[1]
        old_leaf=children(children(root)[1])[0]
        assert db.execute('SELECT count(*) FROM revisions WHERE envelope LIKE ?',('%'+old_leaf+'%',)).fetchone()[0]==0
    negatives={}
    for label,sql,params in [('old_leaf','UPDATE saved_revision_nodes SET body=body||\' \' WHERE run_id=? AND digest=?',(RUN,old_leaf)),('missing_leaf','DELETE FROM saved_revision_nodes WHERE run_id=? AND digest=?',(RUN,old_leaf)),('wrong_run','UPDATE saved_revision_nodes SET run_id=\'foreign\' WHERE run_id=? AND digest=?',(RUN,old_leaf)),('old_descriptor',"UPDATE revisions SET logical='0' WHERE seq=1",()),('new_digest',"UPDATE revisions SET logical='0' WHERE seq=127",())]:
        damaged=out/(label+'.db');shutil.copyfile(final,damaged)
        with sqlite3.connect(damaged) as db:
            assert db.execute(sql,params).rowcount==1
        for mode in ('baseline','incremental'):
            negatives[label+'_'+mode]=run(mode,damaged,reject=True)
        damaged.unlink()
    forged=out/'bad.proof';data=prior.read_bytes();forged.write_bytes(data[:-1]+bytes([data[-1]^1]))
    negatives['bad_mac']=run('incremental',final,old=forged,reject=True)
    assert sha(final.read_bytes())==before
    metrics=('http_s','wall_s','cpu_s','rss_kib','process_s','fetch_calls','fetched_nodes','fetched_chars','materialized','logical_chars')
    med={m:{k:statistics.median(r[k] for r in rows if r['mode']==m) for k in metrics} for m in ('baseline','incremental')}
    result=dict(store_sha256=sha(a.store.read_bytes()),fixture_sha256=before,fixture_bytes=final.stat().st_size,proof_bytes=proof.stat().st_size,initial_a=initial_a,prepare=prepare,rows=rows,medians=med,negative_checks=negatives,python=sys.version,platform=list(os.uname()))
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps(result,indent=2))


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('action',choices=['matrix','worker'])
    p.add_argument('--store',type=Path,default=Path(__file__).resolve().parents[1]/'src/beta_engine/infrastructure/db/saved_v2_store.py')
    p.add_argument('--output',type=Path)
    p.add_argument('--mode',choices=['baseline','prepare','incremental'])
    for name in ('db','key','prior','proof'):p.add_argument('--'+name,type=Path)
    a=p.parse_args();st=load_store(a.store)
    (matrix if a.action=='matrix' else worker)(a,st)


if __name__=='__main__':
    main()
