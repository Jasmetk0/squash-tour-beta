from proof4 import L, get, pair
from logs import count
import json
for label,src,runs in [
 ('W13','deep','p2A13r p2Bhist13 p2A13 p2Af13 p2B13 p2B13r p2Bonly13 p2Bbatch13 p2Bcache13 p2Barena13 p2prof13'),
 ('W18','limit','p2A18x p2Bhist18 p2A18 p2Af18 p2B18 p2B18r p2A18r p2Bonly18 p2Bonly18r')]:
 names=runs.split()
 r=pair(src+'/fax',names)
 ref=get(names[0])
 for n in names:
  cur=get(n)
  for key in ('config','combined_digest','saved_state_digest','integrity','sporting_counts','serialization'):
   assert key in ref and ref[key]==cur[key], (n,key)
  r['legs'][n]['entry_s']=cur['phase_timers']['action:resolve-live-entry_s']
 r['logs']=count(names[1])
 r.update({k:ref[k] for k in ('config','combined_digest','integrity','sporting_counts')})
 (L/('p2'+label+'.json')).write_text(json.dumps(r,indent=2))
 print(label,r['logs'],r['source_sha256'],r['command_trace_sha256'])
 for n,row in r['legs'].items():
  print(n,*(round(x,3) for x in (row['wall_s'],row['cpu_s'],row['peak_rss_mib'],row['runtime']['open'],row['entry_s'],row['phases']['next-slot']['wall_s'],row['runtime']['save'],row['read_bytes']/2**20,row['write_bytes']/2**20)))
