from proof4 import *
from logs import count
label,source,*runs=sys.argv[1:]
r=pair(source,runs)
r["logs"]=count(runs[-1])
print({k:v for k,v in r.items() if k not in ('legs','state_digest')})
for n,s in r['legs'].items():
 c=s['phases']['next-slot']
 print(n,*(round(x,3) for x in (s['wall_s'],s['cpu_s'],s['peak_rss_mib'],c['wall_s'],c['cpu_s'],s['runtime']['open'],s['runtime']['save'],s['runtime']['increment'])),s['read_bytes'],s['write_bytes'],s['db_bytes'])
(L/('dp_'+label+'.json')).write_text(json.dumps(r,indent=2))
