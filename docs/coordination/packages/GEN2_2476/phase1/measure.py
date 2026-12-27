import sys,os,ctypes as c,time,shutil,json,threading,cProfile,pstats,hashlib
from pathlib import Path
from tools.gen2_benchmark_memory import current_rss_kib,peak_rss_kib
lab=Path(__file__).parent
name,source,target=sys.argv[1:4]
dest=lab/name
dest.mkdir()
db=dest/'fax.sqlite'
shutil.copyfile(lab/(source+'.sqlite'),db)
shutil.copyfile(lab/'fax.meta.json',db.with_suffix('.meta.json'))
def watch():
 while True:
  m=(c.c_ulonglong*8)(64)
  c.windll.kernel32.GlobalMemoryStatusEx(m)
  if m[2]<1050*2**20 or current_rss_kib()>2650*1024:
   print('stopped for ram',m[2]/2**20,current_rss_kib()/1024,flush=True)
   os._exit(9)
  time.sleep(.2)
threading.Thread(target=watch,daemon=True).start()
def snap():
 v=(c.c_ulonglong*6)()
 assert c.windll.kernel32.GetProcessIoCounters(c.c_void_p(-1),v)
 return [time.perf_counter(),time.process_time(),v[3],v[4],current_rss_kib()/1024,peak_rss_kib()/1024]
os.environ.update(SQUASH_GEN2_PROFILE=os.getenv('MODE','fast'),SQUASH_GEN2_MAX_READERS='1',SQUASH_GEN2_MATCH_WORKERS='0',SQUASH_GEN2_ARCHIVE_READERS='0',SQUASH_GEN2_SLOT_WORKERS='1')
from tools import bench_fax_v03_full_season as b
b.configure_benchmark_runtime()
from beta_engine.domain.run_packages import canonical_hash
prof='prof' in name
pr=cProfile.Profile()
orig=b._exec_and_save
rows=[]
def measured(rt,action,cmd,**kw):
 start=snap()
 if prof:pr.enable()
 res=orig(rt,action,cmd,**kw)
 if prof:pr.disable()
 end=snap()
 rows.append([rt.head_id,action,rt.head_root,canonical_hash(res),start,end])
 print(rt.head_id,action,round(end[0]-start[0],3),round(end[-1]),flush=True)
 return res
b._exec_and_save=measured
from beta_engine.experiment_gen2.compact_history import CompactHistory
f=CompactHistory.share
totals=[]
def meter(self,event):
 a=time.perf_counter()
 result=f(self,event)
 totals.append((type(event).__name__,time.perf_counter()-a))
 return result
CompactHistory.share=meter
start=snap()
report=b.run_benchmark(target_ordinal=int(target),planned_seasons=4,db_path=db,verify_reopen_restore=False)
end=snap()
if prof:pr.dump_stats(str(dest/'commands.prof'))
report.update(compact=totals,rows=rows,begin=start,end=end)
(dest/'result.json').write_text(json.dumps(report))
print(report['totals'],report['sporting_counts'],report['sqlite'],report['l5_runtime_timings'],report['serialization'],flush=True)
