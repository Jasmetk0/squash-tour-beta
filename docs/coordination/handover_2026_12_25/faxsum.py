import json,sys,collections
for f in sys.argv[1:]:
    rows=[json.loads(l) for l in open(f)]; g=collections.defaultdict(list); wk=set(); drawn=set()
    for r in rows:
        if 'step' not in r: 
            if 'stop' in r or 'pageerror' in r: print(r)
            continue
        d=r['do'].replace('Zkontrolovat: ',''); k=d.split(':')[0].split(' · ')[0]
        s=' S1' if r['at'].startswith('S1') else ' S2'
        g[k+s].append(r.get('s') if 's' in r else r['preview']+r['execute'])
    print(f.split('/')[-1],'last',rows[-1].get('at'),'steps',sum(map(len,g.values())),'min',round(sum(map(sum,g.values()))/60,1))
    for k,v in sorted(g.items()): v.sort(); print(f"  {k:36} n={len(v):4} median={v[len(v)//2]:6.1f} p95={v[int(len(v)*.95)]:6.1f} max={v[-1]:6.1f}")
