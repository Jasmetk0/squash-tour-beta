# Differential: _actual_slots of parent (own module copy) against the new one on damaged slots with correct digests.
exec(open('/tmp/rev4/scan.py').read())
import importlib.util, copy
from beta_engine.experiment_gen2 import history_lookup as hl, closed_seasons, saved_reader, archive_facts
from beta_engine.experiment_gen2.l5store import L5Store, digest_text, packed_digest
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from beta_engine.experiment_gen2.ledger import G2IntegrityError
from beta_engine.api import gen2_managed_viewer_results as new, gen2_managed_history as mh
spec=importlib.util.spec_from_file_location('oldviewer','/home/user/lab/n1x/src/beta_engine/api/gen2_managed_viewer_results.py')
old=importlib.util.module_from_spec(spec); spec.loader.exec_module(old)
root,path=fresh('fn')
with closing(sqlite3.connect(path)) as q:
    R,Br=q.execute("select value from l5_meta where key='run_id'").fetchone()[0],q.execute('select branch_id from l5_branches').fetchone()[0]
def canon(o): return json.dumps(o,sort_keys=True,separators=(',',':'),ensure_ascii=False)
with closing(L5Store(path,run_id=R)) as store, closing(L5Runtime.open(store,R,Br)) as probe:
    probe.shown_facts={}
    exp=[]
    for E in (A,B):
        ms=mh._read_played(probe,E)['matches']
        exp.append((E,{m['match_id']:m for m in ms}))
    def go(mod,E,page,slots=None):
        try: return ('ok',mod._actual_slots(probe,E,page,*([slots] if mod is new else [])))
        except Exception as e: return (type(e).__name__,str(e)[:90])
    orig=type(probe)._segment_element
    OC={}; n=bad=refus=stricter=0; seenmsg={}
    for E,expected in exp[:1]:
        mids=list(expected); pages=[{m:expected[m]} for m in (mids[0],mids[-1])]+[expected]
        # same page with changed expectation
        for m in mids[:1]:
            s=expected[m]; oth=({s['player_a_id'],s['player_b_id']}-{s['winner_player_id']}).pop()
            for ch in ({'winner_player_id':oth},{'player_a_id':s['player_b_id'],'player_b_id':s['player_a_id']},{'player_a_id':'x'}):
                pages.append({m:{**s,**ch}})
        pages+=[{**expected,E+':zz:1':expected[mids[0]]},{'other:1':expected[mids[0]]}]
        segs={m:orig(probe,'cp.events','match:'+m) for m in mids}
        base=next(iter(segs.values()))['elements']
        texts={d:store.get_blob(d) for s in segs.values() for d in s['elements']}
        holders=[d for d,t in texts.items() if t.startswith('{"accepted":[{') and any(json.dumps(m) in t for m in mids) and any(x['match_id'] in mids for x in json.loads(t)['accepted'])]
        def put(text):
            d=digest_text(text); store.db.execute('insert or replace into l5_blobs values(?,?)',(d,zlib.compress(text.encode()))); store.db.commit(); return d
        muts=[('none',None,None)]
        for h in (holders[0],holders[-1]):
            j=json.loads(texts[h])
            def m(name,f):
                x=copy.deepcopy(j); f(x); muts.append((name,h,canon(x)))
            a0=lambda x: next(a for a in x['accepted'] if a['match_id'] in mids)
            def swapw(x):
                r=a0(x)['result']; r['winner_player_id'],r['loser_player_id']=r['loser_player_id'],r['winner_player_id']
            m('winner',swapw)
            m('evrun',lambda x:x.update(run_id='zz')); m('mrun',lambda x:a0(x).update(run_id='zz')); m('mbranch',lambda x:a0(x).update(branch_id='zz'))
            m('allrun',lambda x:(x.update(run_id='zz'),[a.update(run_id='zz') for a in x['accepted']]))
            m('drop',lambda x:x['accepted'].remove(a0(x))); m('dropall',lambda x:x['accepted'].clear())
            m('dup',lambda x:x['accepted'].append(copy.deepcopy(a0(x))))
            m('number',lambda x:x.update(number=x['number']+7))
            m('setswon',lambda x:a0(x)['result'].update(sets_won={}))
            m('sets3',lambda x:a0(x)['result']['sets_won'].update({a0(x)['result']['winner_player_id']:5}))
            m('mweek',lambda x:a0(x)['week'].update(week=a0(x)['week']['week']+1))
            m('ret',lambda x:a0(x)['result'].update(termination_reason='RETIREMENT'))
            m('nosched',lambda x:x['scheduled'].clear()); m('schema',lambda x:x.pop('schema_version')); m('extra',lambda x:x.update(zzz=1))
            m('esc',lambda x:None); muts[-1]=('esc',h,canon(j).replace(mids[0],'\\u0073'+mids[0][1:]))
            muts.append(('space',h,json.dumps(j,sort_keys=True))); muts.append(('trunc',h,texts[h][:-5])); muts.append(('twin-after',h,canon({**j,'number':j['number']+1}))); muts.append(('gone',h,''))
        for name,h,text in muts:
            nd=None if h is None or name=='gone' else put(text)
            def fake(self,seq,key,_h=h,_nd=nd,_name=name):
                s=orig(self,seq,key)
                if seq!='cp.events' or s is None or _h is None: return s
                els=[]
                for d in s['elements']:
                    if d==_h:
                        if _name=='twin-after': els+=[d,_nd]
                        elif _name=='gone': pass
                        else: els.append(_nd)
                    else: els.append(d)
                return {**s,'elements':els}
            warm=new._EditionSlots(E)
            type(probe)._segment_element=orig
            assert go(new,E,expected,warm)[0]=='ok'
            type(probe)._segment_element=fake
            watch=new._EditionSlots(E)
            werr=None
            try:
                with closed_seasons.watched_slots(watch.learn):
                    sl=closed_seasons._Slots(probe,{E:''},fake(probe,'cp.events','match:'+mids[0])['elements'])
                    for it in sl: sl.load(probe,it,None)
            except Exception as e: werr=(type(e).__name__,str(e)[:60])
            for variant,slots in (('fresh',None),('warm',warm),('watch',watch),('kept',new._EditionSlots(E))):
                for i,pg in enumerate(pages*(2 if variant=='kept' else 1)):
                    o=OC.setdefault((name,h,i%len(pages)),None) or OC.__setitem__((name,h,i%len(pages)),go(old,E,pg)) or OC[(name,h,i%len(pages))]; nw=go(new,E,pg,slots if slots is not None else new._EditionSlots(E)); n+=1
                    refus+=o[0]!='ok'
                    if o!=nw:
                        k=(name,variant,o[0],o[1] if o[0]!='ok' else '',nw[0],nw[1] if nw[0]!='ok' else '')
                        seenmsg[k]=seenmsg.get(k,0)+1
                        if nw[0]=='ok' : bad+=1
        type(probe)._segment_element=orig
    print('compared',n,'old refusals',refus,'NEW ACCEPTS OR DIFFERENT ROWS',bad,'differing kinds',len(seenmsg))
    for k,v in sorted(seenmsg.items()): print(v,k)
