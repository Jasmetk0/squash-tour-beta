import sys,os,ctypes as c,time,shutil,json,threading,cProfile,pstats,hashlib
from pathlib import Path
from tools.gen2_benchmark_memory import current_rss_kib,peak_rss_kib
lab=Path(__file__).parent
name,source,target=sys.argv[1:4]
dest=lab/name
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

db=dest/'fax.sqlite'
metadata=b._resume_metadata(db)
run,branch=metadata["run_id"],metadata["branch_id"]
identity=json.loads((dest/'result.json').read_text())['integrity']
args=[run,branch,identity['final_head_id'],identity['final_head_root'],'rev-000104','rev-restore-pair']
start=snap()
cold,audit,restore=b._verify_saved_recovery(db,*args)
end=snap()
assert restore['scope']=='isolated_sqlite_backup'
result={'cold':cold,'audit':audit,'restore':restore,'wall':end[0]-start[0],'cpu':end[1]-start[1],'peak_mib':end[-1],'read':end[2]-start[2],'write':end[3]-start[3]}
print(name,result,flush=True)
(lab/(name+'-recovery.json')).write_text(json.dumps(result))
