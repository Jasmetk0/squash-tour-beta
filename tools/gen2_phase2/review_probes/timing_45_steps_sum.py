import json,sys
ref=None
for l in sys.argv[1:]:
    R=[json.loads(x) for x in open(f'/tmp/n4/{l}.jsonl')]; S=[r for r in R if r['kind']=='step']
    t=[sum(r['t'][i] for r in S) for i in range(5)]; roots=[r['root'] for r in S]; ref=ref or roots
    print(l,len(S),'total',round(sum(t),1),'parts',[round(x,1) for x in t],'open',[round(r['s'],1) for r in R if r['kind']!='step' and 's' in r],'equal',roots==ref)
