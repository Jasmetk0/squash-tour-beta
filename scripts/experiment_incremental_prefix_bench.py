"""Run in a new private directory with the round-one fixture and scripts."""
import json
import os
from pathlib import Path
import shutil
import sqlite3
import statistics
import subprocess
import sys
import time

from experiment_cold_sealed_projection import canonical, sha


def append(path, end):
    with sqlite3.connect(path) as db:
        start = db.execute('SELECT max(seq)+1 FROM revisions').fetchone()[0]
        a = db.execute('SELECT a FROM revisions LIMIT 1').fetchone()[0]
        common = db.execute('SELECT body FROM nodes WHERE digest=?', (a,)).fetchone()[0]
        for i in range(start, end):
            unique = canonical(str(i) + 'y' * 131072)
            b = sha(unique)
            db.execute('INSERT INTO nodes VALUES (?,?)', (b, unique))
            db.execute('INSERT INTO revisions VALUES (?,?,?,?,?)', (i, i-1, a, b, sha(b'['+common+b','+unique+b']')))


def main():
    source = Path(sys.argv[1]).resolve(strict=True)
    out = Path(sys.argv[2]).resolve()
    out.mkdir(mode=0o700)
    key = out/'key'
    key.write_bytes(os.urandom(32)); key.chmod(0o600)
    script = Path(__file__).with_name('experiment_incremental_prefix.py')
    original = sha(source.read_bytes())
    rows, negatives = [], {}
    def run(mode, path, prior, dest, reject=False):
        t = time.perf_counter()
        r = subprocess.run([sys.executable, str(script), mode, str(path), str(key), str(prior), str(dest)], capture_output=True, text=True, timeout=60)
        elapsed = time.perf_counter()-t
        if reject:
            assert r.returncode and 'HTTP Error 409' in r.stderr, r.stderr
            return 409
        r.check_returncode()
        x = json.loads(r.stdout); x['process_s'] = elapsed
        return x
    initial = out/'120.db'; shutil.copyfile(source, initial)
    prior = out/'120.proof'
    prep = run('prepare', initial, prior, prior)
    assert prep['materialized'] == 120
    for n in (121, 125, 133):
        path = out/f'{n}.db'; shutil.copyfile(initial, path); append(path,n)
        dest = out/f'{n}.proof'
        group = []
        for i in range(3):
            for mode in ('baseline','incremental') if i%2==0 else ('incremental','baseline'):
                x = run(mode,path,prior,dest); x['revisions']=n; group.append(x)
        assert len({x['response_sha256'] for x in group}) == 1
        assert all(x['nodes'] == n+1 for x in group)
        assert all(x['materialized'] == n for x in group if x['mode']=='baseline')
        assert all(x['materialized'] == n-int(prior.stem) for x in group if x['mode']=='incremental')
        rows.extend(group); prior=dest
    final=out/'133.db'
    for label, sql in [('old_node', "UPDATE nodes SET body=zeroblob(length(body)) WHERE digest=(SELECT b FROM revisions WHERE seq=1)"), ('missing_node', "DELETE FROM nodes WHERE digest=(SELECT b FROM revisions WHERE seq=60)"), ('rewritten_row', "UPDATE revisions SET logical='0' WHERE seq=1"), ('truncated', "DELETE FROM revisions WHERE seq>=125"), ('new_invalid', "UPDATE revisions SET logical='0' WHERE seq=132")]:
        bad=out/f'{label}.db'; shutil.copyfile(final,bad)
        with sqlite3.connect(bad) as db: db.execute(sql)
        # For new_invalid the prior must end at 125, not cover the new row.
        proof=out/'125.proof' if label=='new_invalid' else prior
        negatives[label]=run('incremental',bad,proof,out/'bad.proof',True)
        bad.unlink()
    badproof=out/'bad.proof'; data=prior.read_bytes(); badproof.write_bytes(data[:-1]+bytes([data[-1]^1]))
    negatives['bad_mac']=run('incremental',final,badproof,out/'unused.proof',True)
    assert sha(source.read_bytes())==original
    metrics=('http_s','wall_s','process_s','cpu_s','rss_kib','materialized','node_bytes','logical_bytes')
    med={str(n):{mode:{m:statistics.median(x[m] for x in rows if x['revisions']==n and x['mode']==mode) for m in metrics} for mode in ('baseline','incremental')} for n in (121,125,133)}
    result=dict(source_sha256=original,prepare=prep,rows=rows,medians=med,negative_checks=negatives,proof_bytes=prior.stat().st_size)
    (out/'results.json').write_text(json.dumps(result,indent=2)+'\n')
    print(json.dumps({k:v for k,v in result.items() if k!='rows'},indent=2))


if __name__=='__main__':
    main()
