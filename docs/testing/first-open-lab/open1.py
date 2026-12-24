"""open1.py db [restore] : cold open timing on the db itself (read only use) """
import sys,time,json,resource
from contextlib import closing
from pathlib import Path
from tools import bench_fax_v03_full_season as bench
bench.configure_benchmark_runtime()
from beta_engine.experiment_gen2.l5store import L5Store
from beta_engine.experiment_gen2.runtime_l5 import L5Runtime
def main():
    src=Path(sys.argv[1]); meta=json.loads(src.with_suffix(".meta.json").read_text())
    with closing(L5Store(src,run_id=meta["run_id"])) as s:
        t=time.perf_counter(); c=time.process_time()
        rt=L5Runtime.open(s,meta["run_id"],meta["branch_id"])
        ch=resource.getrusage(resource.RUSAGE_CHILDREN)
        print("open",round(time.perf_counter()-t,2),"cpu",round(time.process_time()-c,2),"rss",resource.getrusage(resource.RUSAGE_SELF).ru_maxrss//1024, rt.head_root[:12], rt.cp_fp[:12], flush=True)
if __name__=='__main__': main()
