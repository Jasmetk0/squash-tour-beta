"""Read-only hash scheduling stress diagnostic, not engine benchmark."""
import argparse, concurrent.futures as cf, hashlib, json, os, pathlib, resource, sqlite3, time
BLOCK = 1024 * 1024


def fixture(path, seq, *, all_marks=False):
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True) as db:
        raw = db.execute(
            'SELECT payload_json FROM branch_saved_revisions WHERE run_id=? AND branch_id=? AND sequence=?',
            ('run','branch',seq)).fetchone()[0]
        e = json.loads(raw)['saved_v2']
        assert e['format']=='saved_v2.rope.1' and e['run_id']=='run'
        nodes = {}
        todo = [e['root']]
        while todo:
            ds = list(dict.fromkeys(d for d in todo if d not in nodes))
            todo = []
            for i in range(0,len(ds),500):
                chunk = ds[i:i+500]
                found = dict(db.execute(
                    'SELECT digest,body FROM saved_revision_nodes WHERE run_id=? AND digest IN (SELECT value FROM json_each(?))',
                    ('run',json.dumps(chunk))))
                for d in chunk:
                    body = found[d]
                    assert hashlib.sha256(body.encode()).hexdigest()==d
                    header, sep, payload = body.partition('\n')
                    assert sep
                    h = json.loads(header)
                    assert json.dumps(h,sort_keys=True,separators=(',',':'))==header
                    children,lengths,kind = h['c'],h['n'],h['k']
                    assert kind in ('v','s') and len(lengths)==len(children)+1 and sum(lengths)==len(payload)
                    assert all(type(n) is int and n>=0 for n in lengths)
                    pos = 0
                    pieces = []
                    for n in lengths:
                        pieces.append(payload[pos:pos+n])
                        pos += n
                    nodes[d] = (kind,children,pieces)
                    todo.extend(children)
    parts, marks, pos, active = [], [], 0, set()

    def walk(d,depth):
        nonlocal pos
        assert depth<=256 and d not in active
        active.add(d)
        kind,children,pieces = nodes[d]
        start, slot = pos,len(marks)
        if kind=='v':
            marks.append(None)
        for i,piece in enumerate(pieces):
            parts.append(piece)
            pos += len(piece)
            if i<len(children):
                walk(children[i],depth+1)
        if kind=='v':
            marks[slot] = (d,start,pos)
        active.remove(d)
        assert pos<=e['chars']

    walk(e['root'],0)
    assert pos==e['chars']
    text = ''.join(parts)
    if all_marks:
        return text, marks, e['root'], len(nodes)
    tasks = {}
    for d,s,t in marks:
        if t-s>BLOCK:
            tasks.setdefault(d,(d,s,t))
    return text,list(tasks.values()),e['root'],len(nodes)


def run(text,tasks,workers,batches):
    def one(task):
        d,s,e = task
        h = hashlib.sha256()
        for p in range(s,e,BLOCK):
            h.update(text[p:min(p+BLOCK,e)].encode())
        return d,h.hexdigest()

    def batch():
        if not workers:
            return list(map(one,tasks))
        with cf.ThreadPoolExecutor(max_workers=workers) as pool:
            return list(pool.map(one,tasks))

    w,c = time.perf_counter(),time.process_time()
    if batches==1:
        results = [batch()]
    else:
        with cf.ThreadPoolExecutor(max_workers=batches) as outer:
            results = list(outer.map(lambda _:batch(),range(batches)))
    wall,cpu = time.perf_counter()-w,time.process_time()-c
    assert all(r==results[0] for r in results)
    return dict(wall=wall,cpu=cpu,peak_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                sha=hashlib.sha256(json.dumps(results[0],separators=(',',':')).encode()).hexdigest())


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('db',type=pathlib.Path)
    p.add_argument('--seq',type=int,default=94)
    p.add_argument('--workers',type=int,choices=(0,2,4),required=True)
    p.add_argument('--batches',type=int,choices=(1,2),default=1)
    p.add_argument('--small',action='store_true')
    p.add_argument('--warm',action='store_true')
    p.add_argument('--repeat',type=int,default=1)
    a = p.parse_args()
    w = time.perf_counter()
    text,tasks,root,nodes = fixture(a.db,a.seq)
    if a.small:
        tasks = sorted(tasks,key=lambda x:x[2]-x[1])[:2]
    if a.warm:
        tasks = []
    setup = time.perf_counter()-w
    samples = [run(text,tasks,a.workers,a.batches) for _ in range(a.repeat)]
    assert len({r["sha"] for r in samples})==1
    r = dict(samples[-1],wall=sum(x["wall"] for x in samples)/a.repeat,
             cpu=sum(x["cpu"] for x in samples)/a.repeat)
    print(json.dumps(dict(**r,affinity=sorted(os.sched_getaffinity(0)),workers=a.workers,
          batches=a.batches,small=a.small,warm=a.warm,repeat=a.repeat,seq=a.seq,root=root,
          nodes=nodes,tasks=len(tasks),chars=sum(e-s for _,s,e in tasks),setup=setup),
          sort_keys=True),flush=True)


if __name__=='__main__':
    main()
