import json,os,sys,shutil,subprocess,time,glob
exec(open('/tmp/rev4/scan.py').read().split("def client")[0])
from tests.support.gen2_managed import serve_managed,call,LoopbackClient
from tests.api.test_gen2_managed_auto_runner import SCRIPT
from tests.api.test_saved_revision_history_api import _free_port
from tools.gen2_managed_auto_runner import command_for
T="X-Gen2-Managed-Snapshot"
root,path=fresh('http'); info_run=info['run']; tour=info['tour']; heads=info['heads']
port=_free_port()
env={k:v for k,v in os.environ.items() if not k.startswith('SQUASH_GEN2')}; env['PYTHONPATH']='/home/user/lab/n1x/src:/home/user/lab/n1x'
orc=subprocess.Popen([sys.executable,'-m','beta_engine.experiment_gen2.internal','serve-managed',str(root),'--port',str(port),'--api-only'],env=env,cwd='/home/user/lab/n1x',stdout=subprocess.DEVNULL,stderr=subprocess.DEVNULL)
o=LoopbackClient(f'http://127.0.0.1:{port}')
for _ in range(200):
    try: o.get('/health'); break
    except OSError: time.sleep(.1)
n=0; kinds={}
def G(c,u):
    r=c.request('GET',u,headers={'Accept':'application/json'}); return r.status_code,(r.json() if r.status_code==200 else r.text)
try:
  with serve_managed(root) as (c,base,_):
    def chk(label,revs=(None,),again=True):
        global n
        urls=[]
        for rev in revs:
            x=f"&revision_id={rev}" if rev else ''
            for e in (A,B):
                urls+=[f"/viewer/gen2/runs/{run}/edition-scores?edition_id={e}&offset={k}&limit=3{x}" for k in (0,3)]
                urls+=[f"/viewer/gen2/runs/{run}/entries?edition_id={e}&limit=5{x}"]
        mine=[G(c,u) for u in urls]+([G(c,u) for u in urls] if again else [])
        ref=[G(o,u) for u in urls]; n+=len(mine)
        for i,(m) in enumerate(mine):
            if m!=ref[i%len(urls)]: print('DIFF',label,urls[i%len(urls)],str(m)[:200],str(ref[i%len(urls)])[:200])
        s=[ (r[0], r[1].get('confirmed'), [ (w['winner_player_id'],w['games_a'],w['games_b']) for w in r[1]['rows']] ) for r in ref if r[0]==200 and 'confirmed' in r[1]]
        print(label,[(a,b,len(w)) for a,b,w in s]); return s
    def execu(choice,seed=231):
        v=call(c,'GET',tour,200); cmd=command_for(v.json(),choice,seed,0)
        p=call(c,'POST',tour+'/preview',200,data=cmd,snapshot=v.headers[T]).json()
        return call(c,'POST',tour+'/execute',201,snapshot=v.headers[T],data={'command':cmd,'expected_preview_fingerprint':p['preview_fingerprint'],'explicit_confirmation':True})
    def save():
        v=call(c,'GET',tour,200); d=v.json()
        return call(c,'POST',tour+'/save',201,snapshot=v.headers[T],data={'expected_draft_version':d['draft_version'],'expected_calendar_tour_fingerprint':d['tour_fingerprint']}).json()['saved_revision']['revision_id']
    def restore(rev):
        v=call(c,'GET',tour,200); r=call(c,'GET',f'{tour}/saved-revisions/{rev}/restore-preflight',200).json()['review']
        return call(c,'POST',f'{tour}/saved-revisions/{rev}/restore',201,snapshot=v.headers[T],data={**r,'explicit_confirmation':True}).json()['saved_revision']['revision_id']
    call(c,'GET',tour,200)
    first=chk('open',(None,*heads))
    execu(('transition',None,{},'rev4-'+str(time.time_ns()))); chk('draft'); h=save(); chk('saved',(None,heads[-1]))
    pre=info['heads'][0]
    h=restore(pre); chk('restored before results')
    # replay the same matches with another seed
    for i in range(20):
        r=subprocess.run([sys.executable,str(SCRIPT),base,run,info_run['branch_id'],'--target-ordinal','12','--max-steps','1','--expected-head',h,'--seed','999','--execute-reviewed','--confirm-results'],capture_output=True,text=True)
        j=json.loads(r.stdout); h=j['saved_head']; last=chk(f"seed999 {[s['action'] for s in j['steps']]}")
        if j['reason']=='target_reached': break
    print('other results than before:',last!=first[:len(last)])
    # Draft over other results
    execu(('transition',None,{},'rev4-'+str(time.time_ns()))); chk('draft2',(None,h))
    fk={'command_id':'rev4fork','display_name':'F','target_revision_id':h}
    h=save(); chk('saved2')
    v=call(c,'GET',tour,200); fk['target_revision_id']=h
    p=call(c,'POST',tour+'/fork/preview',200,data=fk,snapshot=v.headers[T]).json()
    f=call(c,'POST',tour+'/fork/execute',201,data={'command':fk,'expected_preview_fingerprint':p['preview_fingerprint'],'explicit_confirmation':True},snapshot=v.headers[T]).json()
    chk('forked'); nb=[b for b in re_b] if False else call(c,'GET',f'/admin/gen2/runs/{run}/branches',200).json()
    ids=[b['branch_id'] for b in nb['branches']]; other=[b for b in ids if b!=info_run['branch_id']][0]
    main=tour; tour=f'/admin/gen2/runs/{run}/branches/{other}/calendar-tour'
    call(c,'GET',tour,200); chk('fork open'); execu(('transition',None,{},'rev4-'+str(time.time_ns()))); chk('fork draft'); save(); chk('fork saved')
    tour=main; call(c,'GET',tour,200); chk('back'); h=restore(pre); chk('restored again'); 
    print('compared',n)
finally: orc.terminate(); orc.wait()
