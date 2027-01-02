exec(open('/tmp/rev4/scan.py').read())
import random
from concurrent.futures import ThreadPoolExecutor
root,path=fresh('thr'); app,tc=client(root)
with tc as c:
    get(c,info['tour'])
    urls=[f"{V}{e}&offset={k}&limit={l}"+(f"&revision_id={r}" if r else '') for e in (A,B) for k in range(6) for l in (1,8) for r in (None,info['heads'][2])]+[f"/viewer/gen2/runs/{run}/entries?edition_id={A}&limit=5",info['tour'],f"{info['tour']}/saved-revisions/{info['heads'][-1]}/sport-history?kind=matches&edition_id={A}",f"{info['tour']}/closed-history?edition_id={B}"]
    ref={u:get(c,u) for u in urls}; assert all(v[0]==200 for v in ref.values()),[(u,v[0]) for u,v in ref.items() if v[0]!=200]
    jobs=urls*8; random.Random(4).shuffle(jobs)
    with ThreadPoolExecutor(8) as p: res=list(p.map(lambda u:get(c,u)==ref[u],jobs))
    print('threads',len(res),all(res))
