"""Private measurement of cold opens and read-only FAX acceptance."""
import ctypes as c
from contextlib import closing
import hashlib
import json
import os
from pathlib import Path
import shutil
import sys
import threading
import time

from tools.gen2_benchmark_memory import current_rss_kib, peak_rss_kib

lab=Path(__file__).parent
name,source,mode,*args=sys.argv[1:]
dest=lab/name
dest.mkdir()
db=dest/'fax.sqlite'
for suffix in ('.sqlite','.meta.json'):
    shutil.copyfile(lab/source/('fax'+suffix),dest/('fax'+suffix))
def guard():
    while True:
        m=(c.c_ulonglong*8)(64)
        c.windll.kernel32.GlobalMemoryStatusEx(m)
        if current_rss_kib()>2650*1024 or m[2]<1050*2**20:
            print("RAM guard",current_rss_kib()/1024,m[2]/2**20,flush=True)
            os._exit(9)
        time.sleep(.2)
threading.Thread(target=guard,daemon=True).start()
def snap():
    raw=(c.c_ulonglong*6)()
    assert c.windll.kernel32.GetProcessIoCounters(c.c_void_p(-1),raw)
    return time.perf_counter(),time.process_time(),raw[3],raw[4],peak_rss_kib()/1024
def diff(before,after):
    return [b-a for a,b in zip(before[:4],after[:4])]+[after[4]]
def sha():
    with db.open('rb') as f:return hashlib.file_digest(f,'sha256').hexdigest()
original=sha()
os.environ.update(SQUASH_GEN2_CPP_CANONICAL='on',SQUASH_GEN2_PROFILE='off',
    SQUASH_GEN2_COMPACT_HISTORY='1',SQUASH_GEN2_SHARED_FIELD_SETS='1',
    SQUASH_GEN2_STEP_GC_PAUSE='1',SQUASH_GEN2_NATIVE_MATCH_RNG='0',
    SQUASH_GEN2_MAX_READERS='1',SQUASH_GEN2_MATCH_WORKERS='0',
    SQUASH_GEN2_ARCHIVE_READERS='0',SQUASH_GEN2_SLOT_WORKERS='1')
from tools.rng_v3 import accept_fax
from tools import bench_fax_v03_full_season as b
accept_fax._configure_inspection()
from beta_engine.experiment_gen2 import l5store
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
from beta_engine.experiment_gen2 import l5audit
from tools.rng_v3 import fax_logs
from beta_engine.domain.run_packages import canonical_hash
timings={}

if mode == 'open':
    l5store.READ_AHEAD=int(args[0])
    accept_fax._configure_inspection()
    owners=b._resume_metadata(db)
    run,branch=owners['run_id'],owners['branch_id']
    stat=db.stat()
    start=snap()
    with closing(L5Store.inspection_reader(str(db),run,(stat.st_dev,stat.st_ino))) as store:
        with closing(L5Runtime.open(store,run,branch)) as rt:
            timings["open"]=diff(start,snap())
            report=accept_fax._inspect(rt,True,True)
            report.update(cp_hash=rt.header['checkpoint_fingerprint'],state_hash=rt.header['tour_fingerprint'])
        timings["cold"]=diff(start,snap())
        assert tuple(store.branch_head(run,branch))==(report["head"],report["root"])
        assert store.db.execute("PRAGMA integrity_check").fetchall()==[("ok",)]
elif mode == 'audit':
    def observe(module,name):
        call=getattr(module,name)
        def timed(*a,**kw):
            start=snap()
            result=call(*a,**kw)
            timings[name]=diff(start,snap())
            print(name,timings[name],flush=True)
            return result
        setattr(module,name,timed)
    for module,func in ((L5Runtime,"open"),(accept_fax,"_inspect"),(l5audit,"audit_checkpoint"),
                        (fax_logs,"inspect_logs"),(accept_fax,"_replay"),(accept_fax,"_check_unchanged")):
        observe(module,func)
    start=snap()
    report=accept_fax.accept(db,prefix=True,rollover=True,logs=True)
    timings['total']=diff(start,snap())
else:raise ValueError(mode)
assert sha()==original
report.pop('portfolio_fingerprint',None)
if 'audit' in report: report['audit'].pop('started_at',None)
out=dict(report=report,timings=timings,source_sha256=original,mode=mode,args=args)
(dest/'result.json').write_text(json.dumps(out,indent=2))
print({k:v for k,v in report.items() if k!='finals'},timings,flush=True)
