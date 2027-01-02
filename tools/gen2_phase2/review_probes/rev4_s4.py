exec(open('/tmp/rev4/scan.py').read())
import threading,time,tracemalloc
out={}
def holders(path):
    return [(d,b) for d,b in rows(path) if zlib.decompress(b)[:13]==b'{"accepted":[' ]
# 1. damage through the career's own connection and through another one
for how in ('own','other'):
    root,path=fresh('dmg'); app,tc=client(root)
    with tc as c:
        get(c,info['tour']); good=page(c,A,3); assert good[0]==200
        hs=[h for h in holders(path)]; o=[b for _,b in hs]
        for idx,(d,b) in enumerate(hs):
            for kind in ('flip','otherbody','delete','rowid','rowid-bad','recompress','empty','text'):
                get(c,info['tour']); rt=career(app); p1=page(c,A,0); assert p1[0]==200,(how,kind,p1)
                bad=bytearray(b); bad[len(b)//2]^=1; bad=bytes(bad)
                sql={'flip':[('update l5_blobs set body=? where digest=?',(bad,d))],'otherbody':[('update l5_blobs set body=? where digest=?',(o[idx-1],d))],
                  'delete':[('delete from l5_blobs where digest=?',(d,))],'rowid':[('update l5_blobs set rowid=rowid+100000 where digest=?',(d,))],
                  'rowid-bad':[('update l5_blobs set rowid=rowid+100000, body=? where digest=?',(bad,d))],
                  'recompress':[('update l5_blobs set body=? where digest=?',(zlib.compress(zlib.decompress(b),1),d))],
                  'empty':[('update l5_blobs set body=? where digest=?',(b'',d))],'text':[('update l5_blobs set body=? where digest=?',('x',d))]}[kind]
                def write(s):
                    if how=='own':
                        db=career(app).store.db
                        for q,a in s: db.execute(q,a)
                        db.commit()
                    else:
                        with closing(sqlite3.connect(path)) as db:
                            for q,a in s: db.execute(q,a)
                            db.commit()
                c.portal.call(write,sql)
                r=page(c,A,3); r2=page(c,A,0); out[f'{how} {d[:8]} {kind}']=[r[0],r2[0]]
                assert r[0]!=200 or r==good
                c.portal.call(write,[('delete from l5_blobs where digest=?',(d,)),('insert into l5_blobs values(?,?)',(d,b))])
# 2. leak: no reference cycle keeps a left career
for how in ('normal','refused','historic'):
    root,path=fresh('leak'); app,tc=client(root)
    gc.collect(); gc.disable()
    with tc as c:
        get(c,info['tour']); rt=career(app); w=weakref.ref(rt); ws=weakref.ref(rt.store)
        for e in (A,B):
            for k in range(6): assert page(c,e,k)[0]==200
        if how=='historic':
            for rev in info['heads'][1:3]: assert page(c,A,1,1,rev)[0]==200
        if how=='refused':
            d,b=holders(path)[-1]
            def dm():
                db=career(app).store.db; db.execute('update l5_blobs set body=? where digest=?',(b'x',d)); db.commit()
            c.portal.call(dm); out['refused status']=page(c,A,3)[0]; out['ref2']=page(c,B,3)[0]
        gc.freeze(); del rt
    app=tc=c=None
    out['left career alive '+how]=[w() is not None, ws() is not None]
    gc.enable(); gc.unfreeze(); gc.collect(); out['after gc '+how]=w() is not None
# 3. growth and shared objects
root,path=fresh('grow'); app,tc=client(root)
with tc as c:
    get(c,info['tour'])
    for k in range(6): page(c,A,k); page(c,B,k); get(c,f"/viewer/gen2/runs/{run}/entries?edition_id={A}&limit=5")
    f=career(app).shown_facts; out_keys=[str(k) for k in f]; print(out_keys,len(f),file=sys.stderr)
    for k,v in f.items():
        if k[0]=='match-slots': print(k,'names',sum(map(len,v.names.values())),'chars',sum(len(x) for n in v.names.values() for x in n),'slots',len(v.names),'played',sum(map(len,v.played.values())),file=sys.stderr)
json.dump(out,open(f'/tmp/rev4/s4-{tag}.json','w'),sort_keys=True,indent=0)
