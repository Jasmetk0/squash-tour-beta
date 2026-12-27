from pathlib import Path
import json,sqlite3,hashlib,zlib,ctypes as c,collections
from pydantic_core import from_json
from contextlib import closing
L=Path(__file__).parent
def count(n):
 data=json.loads((L/n/'result.json').read_text())
 counts=collections.Counter()
 chain=hashlib.sha256()
 ids=set()
 def blob(d):
  raw=zlib.decompress(db.execute('select body from l5_blobs where digest=?',(d,)).fetchone()[0])
  assert hashlib.sha256(raw).hexdigest()==d
  return from_json(raw)
 with closing(sqlite3.connect((L/n/'fax.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
  for rid,k,root,*_ in data['rows']:
   if k!='next-slot':continue
   m=(c.c_ulonglong*8)(64)
   c.windll.kernel32.GlobalMemoryStatusEx(m)
   assert m[2]>1500*2**20
   head=db.execute("select header from l5_revisions where revision_id=? and root=?",(rid,root)).fetchone()[0]
   cp=blob(json.loads(head)['components']['calendar_player_sporting_checkpoint'])
   key=cp['seqs']['cp.events']['window'][-1]
   chain.update(bytes.fromhex(key))
   for match in blob(key)['accepted']:
    result=match['result']
    assert match['match_id'] not in ids
    ids.add(match['match_id'])
    for log,field in [('rally_log','events'),('timeline_log','events'),('stamina_log','transitions')]:
     entries=result[log][field]
     assert len(entries)>0
     counts[log]+=len(entries)
 assert len(ids)==data['sporting_counts']['session_ordinary_matches_played']
 return dict(matches=len(ids),entries=counts,slot_chain_sha256=chain.hexdigest())
