"""Read-only census of authentic Saved v2 rope value nodes; not actual Save profiling."""
import argparse, collections, functools, hashlib, json, pathlib, re, resource, sqlite3, time

HEX = re.compile(r'[0-9a-f]{64}\Z')
PREFIX = TAIL = 64
THRESHOLD = 4096

def canonical(x):
    return json.dumps(x, sort_keys=True, separators=(',', ':'))

def sha_file(path):
    with open(path, 'rb') as f:
        return hashlib.file_digest(f, 'sha256').hexdigest()

def parse(body, digest):
    if hashlib.sha256(body.encode('utf-8')).hexdigest() != digest:
        raise ValueError(f'wrong body digest: {digest}')
    h, sep, data = body.partition('\n')
    if not sep or len(h) > 64 + 4096 * 80:
        raise ValueError('bad header')
    value = json.loads(h)
    if type(value) is not dict or set(value) != {'c','k','n'} or canonical(value) != h:
        raise ValueError('noncanonical header')
    kind, children, lengths = value['k'], value['c'], value['n']
    if kind not in ('v','s') or type(children) is not list or type(lengths) is not list or len(children) > 4096 or len(lengths) != len(children)+1 or any(type(c) is not str or not HEX.fullmatch(c) for c in children) or any(type(n) is not int or n < 0 for n in lengths) or sum(lengths) != len(data):
        raise ValueError('malformed node')
    offset=0; pieces=[]
    for n in lengths:
        pieces.append(data[offset:offset+n]); offset+=n
    return kind,tuple(children),tuple(pieces)

def scan(path, run_id, branch_id):
    wall=time.perf_counter();cpu=time.process_time()
    file_sha=sha_file(path)
    db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True)
    with db:
        assert db.execute('SELECT storage_format FROM run_saved_storage_formats WHERE run_id=?',(run_id,)).fetchall()==[('saved_v2.rope.1',)]
        rows=db.execute('SELECT sequence,revision_id,parent_revision_id,payload_json FROM branch_saved_revisions WHERE run_id=? AND branch_id=? ORDER BY sequence',(run_id,branch_id)).fetchall()
        nodes={d:parse(b,d) for d,b in db.execute('SELECT digest,body FROM saved_revision_nodes WHERE run_id=?',(run_id,))}
    db.close()
    if not rows: raise ValueError('no revisions')
    # Metadata from exact interleaving: prefix/tail/size computed without building large logical strings.
    visiting=set()
    @functools.lru_cache(maxsize=None)
    def meta(d):
        if d in visiting: raise ValueError('cycle')
        visiting.add(d)
        kind,children,pieces=nodes[d]
        total=0; prefix=''; tail=''
        def append(n,p,t):
            nonlocal total,prefix,tail
            total+=n;prefix=(prefix+p)[:PREFIX];tail=(tail+t)[-TAIL:]
        for i,piece in enumerate(pieces):
            append(len(piece),piece[:PREFIX],piece[-TAIL:])
            if i<len(children): append(*meta(children[i]))
        visiting.remove(d)
        if total>(1<<31)-1: raise ValueError('oversized graph')
        return total,prefix,tail
    def reachable(root, seen):
        todo=[root]; new=[]
        while todo:
            d=todo.pop()
            if d in seen:continue
            seen.add(d);new.append(d);todo.extend(reversed(nodes[d][1]))
        return new
    seen=set(); eligible=set(); groups=collections.defaultdict(list); timeline=[]
    last_id=None
    def group(d):
        n,p,t=meta(d);return (n,p,t)
    for seq,rid,parent,env in rows:
        if parent!=last_id: raise ValueError('not linear lineage')
        last_id=rid
        val=json.loads(env)
        if canonical(val)!=env or set(val)!={'saved_v2'}:raise ValueError('bad envelope')
        e=val['saved_v2']
        if set(e)!={'chars','format','root','run_id'} or e['format']!='saved_v2.rope.1' or e['run_id']!=run_id or type(e['chars']) is not int or not HEX.fullmatch(e['root']):raise ValueError('bad envelope fields')
        root=e['root']; assert meta(root)[0]==e['chars']
        active=set(); reachable(root,active)
        current={d for d in active if nodes[d][0]=='v' and meta(d)[0]>=THRESHOLD}
        # Prior reachable union over-approximates historical hints (ignores evictions/order).
        prior_multis=[g for g,ds in groups.items() if len(ds)>1]
        same_key_targets=[d for d in current if len(groups.get(group(d),[]))>1]
        timeline.append(dict(sequence=seq,revision_id=rid,chars=e['chars'],prior_values=len(eligible),prior_collision_groups=len(prior_multis),prior_colliding_entries=sum(len(groups[g]) for g in prior_multis),prior_max_group=max((len(groups[g]) for g in prior_multis),default=1 if eligible else 0),current_values=len(current),current_values_with_prior_collision=len(same_key_targets),current_collision_max=max((len(groups[group(d)]) for d in same_key_targets),default=0),current_collision_potential_extra_chars=sum((len(groups[group(d)])-1)*meta(d)[0] for d in same_key_targets)))
        for d in reachable(root,seen):
            if nodes[d][0]=='v' and meta(d)[0]>=THRESHOLD:
                eligible.add(d);groups[group(d)].append(d)
    collisions=sorted(((len(ds),g[0],ds) for g,ds in groups.items() if len(ds)>1), reverse=True)
    return dict(file_sha256=file_sha,db_bytes=path.stat().st_size,run_id=run_id,branch_id=branch_id,revisions=len(rows),nodes_authenticated=len(nodes),reachable_nodes=len(seen),eligible_unique_value_nodes=len(eligible),groups=len(groups),colliding_groups=len(collisions),colliding_entries=sum(x[0] for x in collisions),max_group=max((x[0] for x in collisions),default=1 if eligible else 0),collision_groups_top=[{'entries':n,'chars':chars,'digests':ds} for n,chars,ds in collisions[:20]],timeline=timeline,wall_s=time.perf_counter()-wall,cpu_s=time.process_time()-cpu,peak_rss_kib=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss)

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('database',type=pathlib.Path);p.add_argument('--run',default='run');p.add_argument('--branch',default='branch');a=p.parse_args();print(json.dumps(scan(a.database,a.run,a.branch),indent=2))
if __name__=='__main__':main()
