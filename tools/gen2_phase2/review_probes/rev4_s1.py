exec(open('/tmp/rev4/scan.py').read())
out={}
# equality, cold and open, current and historical
root,path=fresh('eq'); app,tc=client(root)
with tc as c:
    def sweep(few=0):
        res=[]
        for rev in ((None,info['heads'][0]) if few else (None,*info['heads'],info['first'])):
            for e in (A,B):
                for l in ((2,8) if few else (1,2,5,8)):
                    for o in range(0,7,1): res.append(page(c,e,o,l,rev))
        return res
    out['cold']=sweep(1)
    assert get(c,info['tour'])[0]==200
    assert sweep(1)==out['cold']; out['open']=sweep(); out['open2']=sweep()
    assert out['open']==out['open2']
# raw damage of every blob between two pages
root,path=fresh('raw'); app,tc=client(root)
with tc as c:
    assert get(c,info['tour'])[0]==200
    good=page(c,A,3); assert good[0]==200,good
    data=path.read_bytes(); hit={}; skipped=0
    for d,b in rows(path):
        key=d.encode()+b[:16] if data.count(d.encode()+b[:16])==1 else None
        if key is None: skipped+=1; continue
        pos=data.index(key)+len(d)+min(len(b)-1,12)
        rt=career(app)
        rt.shown_facts=rt.shown_at=None
        assert page(c,A,0)[0]==200
        assert career(app) is rt
        with open(path,'r+b',buffering=0) as f: f.seek(pos); f.write(bytes([data[pos]^0xff]))
        c.portal.call(rt.store.db.execute,'PRAGMA shrink_memory')
        r=page(c,A,3); hit[d]=r[0]; assert r[0]!=200 or r==good
        with open(path,'r+b',buffering=0) as f: f.seek(pos); f.write(bytes([data[pos]]))
        c.portal.call(career(app).store.db.execute,'PRAGMA shrink_memory')
        if page(c,A,3)!=good:
            hit[d]=str(hit[d])+' sticky'; get(c,info['tour']); assert page(c,A,3)==good
    out['raw']=hit; print('skipped',skipped,'refused',sum(v!=200 for v in hit.values()),'of',len(hit),file=sys.stderr)
json.dump(out,open(f'/tmp/rev4/s1-{tag}.json','w'),sort_keys=True)
