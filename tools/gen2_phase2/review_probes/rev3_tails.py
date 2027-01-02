import sys, sqlite3, json, os, collections, time
for k in ("G2_L5","G2_INCR","G2_K27"): os.environ[k]="1"
from beta_engine.experiment_gen2 import slot_parts, history_lookup as H, l5store
path=sys.argv[1]; step=int(sys.argv[2])
db=sqlite3.connect(f"file:{path}?mode=ro&immutable=1",uri=True)
rows=[r for r, in db.execute("SELECT header FROM l5_revisions ORDER BY sequence DESC LIMIT 1")]
h=json.loads(rows[0]); run=h["run_id"]
st=os.stat(path)
print(h.get("week"), h["branch_id"], {k:v for k,v in h.items() if k in("closed",)} .keys())
store=l5store.L5Store.__new__(l5store.L5Store)
import inspect
r=l5store.L5Store.inspection_reader(path,run,sys.argv and None) if False else None
def blob(d):
    return l5store._authenticated_bytes(d, db.execute("SELECT body FROM l5_blobs WHERE digest=?",(d,)).fetchone()[0])
c=collections.Counter(); first=collections.Counter(); t=time.time()
segs=[s for s, in db.execute("SELECT DISTINCT segment FROM l5_index WHERE kind='match'")]
for s in segs[::step]:
    for d in json.loads(blob(s))["elements"]:
        x=blob(d).decode() if not isinstance(blob(d),str) else blob(d)
        if x.startswith(H._ACCEPTED):
            e=x.find(H._ACCEPTED_END)
            if not x.startswith(H._ACCEPTED+H._MATCH_START): c["nomatch"]+=1; continue
            c["slot"]+=1
            if e<0 or slot_parts._SECOND.search(x[e:]): c["refused"]+=1
        else: c["other"]+=1
    if time.time()-t>240: print("time"); break
print(path,len(segs),dict(c))
