from contextlib import closing
from pathlib import Path
import os,json,hashlib,time,statistics,gc,sqlite3,zlib
os.environ.update(SQUASH_GEN2_PROFILE='fast', SQUASH_GEN2_MAX_READERS='1', SQUASH_GEN2_MATCH_WORKERS='0', SQUASH_GEN2_ARCHIVE_READERS='0', SQUASH_GEN2_SLOT_WORKERS='1')
from tools import bench_fax_v03_full_season as b
b.configure_benchmark_runtime()
from beta_engine.experiment_gen2 import runtime_l5 as r, l5hash, native_encoding as ne
from beta_engine.experiment_gen2.slot_encoding import SlotEncoding,GlobalSlot
L=Path(__file__).parent
key='4e08f3fba8cf6051a05f6a022b477dedd872e639f845494ae3ea42b9af8804f6'
with closing(sqlite3.connect((L/'dpA7/fax.sqlite').as_uri()+'?mode=ro',uri=True)) as db:
 raw=zlib.decompress(db.execute('select body from l5_blobs where digest=?',(key,)).fetchone()[0])
assert hashlib.sha256(raw).hexdigest()==key and raw.isascii()
writer=ne.process_writer('on')
def snap():return time.perf_counter(),time.process_time()
with ne.active_writer(writer),closing(r.L5Store(L/'dp-stage.sqlite',create=True,compression_level=1)) as store:
 gc.disable()
 event=GlobalSlot.model_validate_json(raw)
 assert writer.model(event)==raw
 source=event.model_copy(update={'accepted':()})
 print('slot',len(event.accepted),len(raw),flush=True)
 del raw
 rt=object.__new__(r.L5Runtime)
 rt.run_id=event.run_id
 rt.branch_id=event.branch_id
 rt._native_writer=writer
 rows=[]
 for mode in 'TBBTTBBT':
  rt._digests={}
  rt._slot_encoding=SlotEncoding(rt,{},source=source)
  rt.sink=r._Sink(store)
  if mode=='T':
   rt._canonical_text=lambda obj:writer.model(obj).decode('utf-8')
  else:
   rt.__dict__.pop('_canonical_text',None)
  cp=l5hash.CheckpointHash(l5hash.Sha256State(),0,rt._event_text)
  a=snap()
  state=cp.extend([event])
  rt._verify_slot_encoding(event)
  assert rt.digest_of(event,put=True)==key
  b0=snap()
  assert type(rt.sink.pending[key]) is (bytes if mode=='B' else str)
  store.db.execute("begin")
  rt.sink.flush()
  c=snap()
  assert store.get_utf8_bytes(key).isascii() and state.hexdigest()==key
  store.db.rollback()
  rt._slot_encoding.clear()
  rows.append((mode,b0[0]-a[0],c[0]-b0[0],c[0]-a[0],c[1]-a[1]))
  print(rows[-1],flush=True)
 print({m:[statistics.mean(row[i] for row in rows if row[0]==m) for i in range(1,5)] for m in 'TB'})
 (L/'dpStage.json').write_text(json.dumps(rows))
