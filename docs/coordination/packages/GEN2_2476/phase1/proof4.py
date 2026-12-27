from pathlib import Path
import json,hashlib,sqlite3,sys,zlib,statistics,contextlib
L=Path(__file__).parent
def sha(f):
 with open(f,'rb') as s:return hashlib.file_digest(s,'sha256').hexdigest()
def get(name):
 return json.loads((L/name/'result.json').read_text())
def stats(r):
 a,b=r['begin'],r['end']
 rows=r['rows']
 action={}
 for rid,k,root,val,start,end in rows:
  d=action.setdefault(k,dict(calls=0,wall_s=0,cpu_s=0))
  d['calls']+=1
  d['wall_s']=round(d['wall_s']+end[0]-start[0],6)
  d['cpu_s']=round(d['cpu_s']+end[1]-start[1],6)
 return dict(wall_s=round(b[0]-a[0],5),cpu_s=b[1]-a[1],peak_rss_mib=b[5],read_bytes=b[2]-a[2],write_bytes=b[3]-a[3],commands=len(rows),command_wall_s=round(sum(x['wall_s'] for x in action.values()),5),phases=action,runtime={k:round(v,5) for k,v in r.get('l5_runtime_timings',r.get('l5')).items()},db_bytes=r.get('sqlite',{}).get('db_bytes_after_checkpoint',r.get('disk')),wal_before_checkpoint=r.get('sqlite',{}).get('wal_bytes_before_checkpoint'),serialization=r.get('serialization'),sqlite_counts=r.get('counters'))
def pair(src, names):
 data={n:get(n) for n in names}
 r=data[names[0]]
 identity=[[row[:4] for row in rr['rows']] for rr in data.values()]
 assert all(x==identity[0] for x in identity)
 for k in ('saved_state_digest','integrity','sporting_counts','head'):
  assert all(rr.get(k)==r.get(k) for rr in data.values()),k
 dbs=[L/n/'fax.sqlite' for n in names]
 print(src,names,flush=True)
 with contextlib.ExitStack() as stack:
  conns=[stack.enter_context(contextlib.closing(sqlite3.connect(f.as_uri()+'?mode=ro',uri=True))) for f in dbs]
  counts={}
  for table in ['l5_meta','l5_blobs','l5_revisions','l5_branches','l5_drafts','l5_index']:
   q=f'SELECT * FROM {table} ORDER BY 1'+(',2,3' if table=='l5_index' else '')
   i=0
   for rows in zip(*(c.execute(q) for c in conns),strict=True):
    assert all(v==rows[0] for v in rows),(table,i)
    i+=1
   counts[table]=i
  print(counts)
 return dict(source_sha256=sha(L/(src+'.sqlite')),equal_rows=counts,command_trace_sha256=hashlib.sha256(json.dumps(identity[0],separators=(',',':')).encode()).hexdigest(),final_root=r.get('integrity',{}).get('final_head_root',r.get('head')),state_digest=r.get('saved_state_digest'),session_matches=r.get('sporting_counts',{}).get('session_ordinary_matches_played'),legs={n:stats(rr) for n,rr in data.items()})
