import json, copy, os, pytest, logging
from types import SimpleNamespace
from beta_engine.experiment_gen2 import archive_workers, history_lookup, slot_parts, load_readers, archive_facts, finals_ahead
from beta_engine.experiment_gen2.edition_inspection import _directory
from beta_engine.experiment_gen2.runtime_l5 import _event_model
from beta_engine.experiment_gen2.l5store import digest_text
from tests.support.gen2_short_career import archive_of, career, path
from tests.experiment_gen2.test_slot_parts import canonical, whole

def leaves(v, p=()):
    if isinstance(v, dict):
        for k in v: yield from leaves(v[k], (*p,k))
    elif isinstance(v, list):
        for i in range(min(len(v),2)): yield from leaves(v[i], (*p,i))
    elif isinstance(v,str): yield p

def test_path(career, monkeypatch):
    rt=career; monkeypatch.setattr(archive_workers,"MIN_EVENTS",1)
    monkeypatch.setattr(archive_workers,"reader_limit",lambda **_:2)
    monkeypatch.setattr(load_readers,"_children",lambda:1)
    digests=_directory(rt,"cp.events"); texts={d:rt.store.get_blob(d) for d in digests}
    slots=[d for d in digests if texts[d].startswith(history_lookup._ACCEPTED+history_lookup._MATCH_START)]
    d0=min((d for d in slots if len(json.loads(texts[d])["accepted"])>1), key=lambda d:len(texts[d]))
    slot=json.loads(texts[d0]); found=[]
    for p in leaves({k:v for k,v in slot.items() if k!="accepted"}):
        s=copy.deepcopy(slot); q=s
        for k in p[:-1]: q=q[k]
        q[p[-1]]="accepted"; t=canonical(s)
        if whole(rt,t) is not None:
            found.append(p); last=t
    print("valid slots with the text accepted:",found)
    assert found
    good=last; assert slot_parts.match_ids(rt,good,_event_model) is None
    want=json.loads(good)["accepted"][0]["match_id"]
    bads=json.loads(good); bads["accepted"][1]["run_id"]="foreign"; bad=canonical(bads)
    gd,bd=rt.store.put_blob(good),rt.store.put_blob(bad)
    assert not rt.store.db.in_transaction
    src=archive_of(rt)
    assert archive_workers.validated_row(src,gd) is None and archive_workers.validated_row(src,bd) is None
    others=[d for d in slots if d!=d0][:6]
    lastd=others[-1]; lastid=json.loads(texts[lastd])["accepted"][-1]["match_id"]
    parent=[]; orig=history_lookup._accepted
    monkeypatch.setattr(history_lookup,"_accepted",lambda *a:(parent.append(digest_text(a[1])),orig(*a))[1])
    out={}
    for mode in ("serial","1","load"):
      for facts in ("0","1","verify"):
        monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_READERS",{"serial":"0"}.get(mode,mode)); monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_FACTS",facts)
        for name,elements in (("good",[*others[:3],gd,*others[3:]]),("bad",[*others[:3],bd,*others[3:]])):
            for wanted in ((lastid,),(want,),(want,lastid)):
                rt.store.archive_facts=None; parent.clear()
                monkeypatch.setattr(type(rt),"_segment_element",lambda s,a,b,e=elements:{"start":0,"elements":e})
                started=[]; 
                def run():
                    try: return [m.match_id for m in history_lookup.grouped_matches(rt,wanted,_event_model)]
                    except Exception as e: return type(e).__name__, str(e)[:200]
                if mode=="load" and facts=="1":
                    r=load_readers._LoadReaders(src,dict.fromkeys(elements,"s"),{"s":set(wanted)},1)
                    rt.store.load_readers=r
                    import time; time.sleep(4)
                    try: res=run()
                    finally: rt.store.load_readers=None; alive=r.pool is not None; r.stop()
                    assert alive
                else: res=run()
                key=(name,wanted); out.setdefault(key,res)
                x=gd if name=="good" else bd
                print(mode,facts,name,len(wanted),res if name=="bad" else "ok" ,"parent whole",len(parent), x in parent)
                assert res==out[key],(mode,facts,key)
                f=archive_facts.archive_facts(rt)
                if f and facts=="1" and name=="bad": assert (_event_model,bd) not in f._facts
    # finals ahead: no answer, kept as unknown
    monkeypatch.setenv("SQUASH_GEN2_ARCHIVE_FACTS","1"); rt.store.archive_facts=None
    f=archive_facts.archive_facts(rt); a=finals_ahead.FinalsAhead()
    a._answers={gd:((rt.run_id,rt.branch_id),archive_workers.validated_row(src,gd))}
    a.learn(rt,f,_event_model,[gd]); assert not f._facts
