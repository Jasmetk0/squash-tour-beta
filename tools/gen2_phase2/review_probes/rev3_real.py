import sqlite3, json, time, collections, gc, copy
from beta_engine.experiment_gen2 import shared_field_sets as S, history_lookup as H, l5store
from beta_engine.experiment_gen2.runtime_l5 import _event_model
from beta_engine.experiment_gen2.native_module import native_module
from pydantic import BaseModel
N=native_module()
db=sqlite3.connect("file:/home/user/lab/fax/122/fax.sqlite?mode=ro&immutable=1",uri=True)
blob=lambda d:l5store._authenticated_bytes(d,db.execute("SELECT body FROM l5_blobs WHERE digest=?",(d,)).fetchone()[0])
segs=[s for s, in db.execute("SELECT DISTINCT segment FROM l5_index WHERE kind='match'")]
texts=[]
for s in segs[::3]:
    el=json.loads(blob(s))["elements"]; texts+= [bytes(blob(d)) for d in el[::12]]
print(len(texts),sum(map(len,texts))//2**20,"MiB")
def order(root):
    seen=set();p=[root]
    while p:
        v=p.pop()
        if isinstance(v,BaseModel):
            if id(v) in seen: continue
            seen.add(id(v)); yield v; p.extend(v.__dict__.values())
        elif isinstance(v,(tuple,list)): p.extend(v)
        elif isinstance(v,dict): p.extend(v.values())
fs={"n":S.FieldSets(N.share_field_sets),"p":S.FieldSets(S._share_in_python)}; T=collections.Counter(); own={"n":{},"p":{}}; G={"n":[],"p":[]}; keep=[]
gc.disable(); n=0
for t in texts:
    for k in fs:
        e=H.decode_checkpoint_event(t,_event_model); before=[set(m.__pydantic_fields_set__) for m in order(e)]
        a=time.perf_counter(); fs[k].share(e); T[k]+=time.perf_counter()-a
        ms=list(order(e)); assert [m.__pydantic_fields_set__ for m in ms]==before
        g=[own[k].setdefault(id(m.__pydantic_fields_set__),len(own[k])) for m in ms]; 
        G[k].append(hash(tuple(g))); keep.append([m.__pydantic_fields_set__ for m in ms if id(m.__pydantic_fields_set__)] and 0); n+=len(ms)
        # hold unshared sets alive to keep ids unique
        keep.append([m.__pydantic_fields_set__ for m in ms])
        assert e.model_dump_json()==H.decode_checkpoint_event(t,_event_model).model_dump_json()
tab=lambda f:[(c.__qualname__,v and (type(v).__name__,[sorted(x) for x in v])) for c,v in f._table.items()]
print("models",n,"equal groups",G["n"]==G["p"],"equal tables",tab(fs["n"])==tab(fs["p"]),"replaced",fs["n"].replaced,fs["p"].replaced,"distinct sets",len(own["n"]),len(own["p"]),dict(T))
