from contextlib import closing
from pathlib import Path
import os,json,hashlib,time,statistics
from beta_engine.experiment_gen2 import runtime_l5 as r, history_lookup as h, archive_facts
from beta_engine.experiment_gen2.l5store import ClosedSeq
L=Path(__file__).parent
rows=[]
for src in ('deep','limit'):
 db=L/src/'fax.sqlite'
 meta=json.loads(db.with_suffix('.meta.json').read_text())
 run=meta['run_id']
 st=db.stat()
 with closing(r.L5Store.inspection_reader(str(db),run,(st.st_dev,st.st_ino))) as store:
  rt=object.__new__(r.L5Runtime)
  rt.store,rt.counters,rt.sink=store,store.counters,r._Sink(store)
  head=store.branch_head(run,meta['branch_id'])
  header=store.read_header(run,*head)
  data=store.get_json(header['summary'])['closed']['tour.receipts']
  seq=ClosedSeq('tour.receipts',data['base'],data['pages'],data['tail'])
  seq.load(store,keys=True)
  rt.closed={seq.name:seq}
  # Last command in each of the last six closed segments
  commands=[]
  for seg in list(h._segments(rt.sink,seq))[-6:]:
   digest=store.get_json(seg)['elements'][-1]
   commands.append((store.get_json(digest)['command_id'],digest))
  print(src,len(commands),[k[:34] for k,d in commands])
  for mode in 'ABBABAAB':
   os.environ[archive_facts.FLAG]='1'
   store.archive_facts=archive_facts.ArchiveFacts()
   original=h.archive_facts
   if mode=='A': h.archive_facts=lambda rt:None
   a,c=time.perf_counter(),time.process_time()
   count=rt.counters.blob_exact_reuses
   for k,d in commands:
    digest,row=rt.history_receipt_row(k)
    assert digest==d and row.command_id==k
    assert h.reread_receipt(rt,k,d)
    assert rt.history_receipt_row(k)==(d,row)
   rows.append((src,mode,time.perf_counter()-a,time.process_time()-c,rt.counters.blob_exact_reuses-count))
   h.archive_facts=original
  print({m:[statistics.mean(row[i] for row in rows if row[:2]==(src,m)) for i in [2,3,4]] for m in 'AB'})
(L/'p2receipt.json').write_text(json.dumps(rows))
